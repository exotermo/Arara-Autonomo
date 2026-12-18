package br.com.arara.api;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSenderImpl;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;
import java.util.Properties;

/**
 * Envia a fila de mensagens ao cliente (convite, comprovante, aviso de pagamento) por e-mail ou WhatsApp.
 * E-mail: SMTP quando ARARA_SMTP_HOST existe; senão pelo canal EMAIL do Pombo (POMBO_EMAIL_CHANNEL_ID).
 * WhatsApp: pelo canal do Pombo (POMBO_CHANNEL_ID), cadastrando e liberando o número antes (escopo contacts:notify).
 * Sem transporte para o canal a mensagem fica parada e o administrador vê o convite pendente na aba de pedidos.
 * Depois de enviado, o texto e o link são apagados do banco.
 */
@Component
class EmailWorker {
    private static final Logger log = LoggerFactory.getLogger(EmailWorker.class);
    private final JdbcTemplate db;
    private final JavaMailSenderImpl envio;
    private final String de;
    private final PomboCliente pombo;
    private final String canalEmail, canalWhatsapp;

    EmailWorker(JdbcTemplate db, @Value("${ARARA_SMTP_HOST:}") String host, @Value("${ARARA_SMTP_PORT:587}") int porta,
                @Value("${ARARA_SMTP_USER:}") String usuario, @Value("${ARARA_SMTP_PASSWORD:}") String senha,
                @Value("${ARARA_SMTP_FROM:}") String de, @Value("${ARARA_SMTP_TLS:true}") boolean tls,
                ObjectProvider<PomboCliente> pombo, @Value("${POMBO_EMAIL_CHANNEL_ID:}") String canalEmail,
                @Value("${POMBO_CHANNEL_ID:}") String canalWhatsapp) {
        this.db = db; this.de = de; this.pombo = pombo.getIfAvailable();
        this.canalEmail = this.pombo == null ? "" : canalEmail.trim(); this.canalWhatsapp = this.pombo == null ? "" : canalWhatsapp.trim();
        if (host.isBlank()) { envio = null; return; }
        if (de.isBlank()) throw new IllegalArgumentException("Defina ARARA_SMTP_FROM");
        if (!usuario.isBlank() && !tls) throw new IllegalArgumentException("Senha de SMTP só trafega com TLS (ARARA_SMTP_TLS=true)");
        envio = new JavaMailSenderImpl();
        envio.setHost(host); envio.setPort(porta);
        if (!usuario.isBlank()) { envio.setUsername(usuario); envio.setPassword(senha); }
        Properties p = envio.getJavaMailProperties();
        p.put("mail.smtp.auth", String.valueOf(!usuario.isBlank()));
        p.put("mail.smtp.starttls.enable", String.valueOf(tls)); p.put("mail.smtp.starttls.required", String.valueOf(tls));
        p.put("mail.smtp.connectiontimeout", "8000"); p.put("mail.smtp.timeout", "15000"); p.put("mail.smtp.writetimeout", "15000");
    }

    /** Há como mandar e-mail ao cliente (SMTP ou o canal de e-mail do Pombo). */
    boolean ativo() { return envio != null || !canalEmail.isEmpty(); }
    /** Há como mandar WhatsApp ao cliente (Pombo ligado com o canal do operador). */
    boolean whatsappAtivo() { return !canalWhatsapp.isEmpty(); }

    @Scheduled(fixedDelayString = "${ARARA_EMAIL_POLL_MS:15000}")
    @Transactional
    public void enviarFila() {
        if (!ativo() && !whatsappAtivo()) return;
        var fila = db.queryForList("""
            SELECT id,canal,para,assunto,corpo,tentativas FROM email_outbox WHERE status='PENDENTE' AND proximo_envio<=now()
              AND canal = ANY(?::text[]) ORDER BY id LIMIT 10 FOR UPDATE SKIP LOCKED""",
            "{" + (ativo() ? "EMAIL" : "") + (ativo() && whatsappAtivo() ? "," : "") + (whatsappAtivo() ? "WHATSAPP" : "") + "}");
        for (var m : fila) {
            long id = ((Number) m.get("id")).longValue();
            String canal = (String) m.get("canal"), para = (String) m.get("para"), assunto = (String) m.get("assunto"), corpo = (String) m.get("corpo");
            try {
                if ("WHATSAPP".equals(canal)) {
                    pombo.liberarContato("WHATSAPP", para);
                    pombo.enviar(canalWhatsapp, para, "*" + assunto + "*\n\n" + corpo, null, "arara-cliente-" + id, null);
                } else if (envio != null) {
                    envio.send(new SimpleMessage(para, assunto, corpo).montar(de));
                } else {
                    pombo.liberarContato("EMAIL", para);
                    pombo.enviar(canalEmail, para, corpo, assunto, "arara-cliente-" + id, null);
                }
                db.update("UPDATE email_outbox SET status='ENVIADO',enviado_em=now(),corpo='[enviado]',link=NULL,erro=NULL WHERE id=?", id);
            } catch (Exception e) {
                int t = ((Number) m.get("tentativas")).intValue() + 1;
                String motivo = e.getClass().getSimpleName() + (e.getMessage() != null && e.getMessage().startsWith("Pombo") ? ": " + e.getMessage() : "");
                log.warn("Falha ao enviar mensagem {} ao cliente por {} (tentativa {}): {}", id, canal, t, motivo);   // sem destinatário nem texto no log
                db.update("UPDATE email_outbox SET tentativas=?,erro=?,status=?,proximo_envio=now()+(?||' minutes')::interval WHERE id=?",
                    t, motivo.length() > 200 ? motivo.substring(0, 200) : motivo, t >= 8 ? "FALHOU" : "PENDENTE", String.valueOf(Math.min(60, 2 << t)), id);
            }
        }
    }

    private record SimpleMessage(String para, String assunto, String corpo) {
        SimpleMailMessage montar(String de) {
            var m = new SimpleMailMessage();
            m.setFrom(de); m.setTo(para); m.setSubject(assunto); m.setText(corpo);
            return m;
        }
    }
}
