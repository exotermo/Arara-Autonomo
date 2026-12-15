package br.com.arara.api;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSenderImpl;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;
import java.util.Properties;

/**
 * Envia a fila de e-mails (convite e aviso de pagamento) por SMTP. Sem ARARA_SMTP_HOST a fila fica parada e o administrador vê o
 * convite pendente na aba de pedidos. Depois de enviado, o texto e o link são apagados do banco.
 */
@Component
class EmailWorker {
    private static final Logger log = LoggerFactory.getLogger(EmailWorker.class);
    private final JdbcTemplate db;
    private final JavaMailSenderImpl envio;
    private final String de;

    EmailWorker(JdbcTemplate db, @Value("${ARARA_SMTP_HOST:}") String host, @Value("${ARARA_SMTP_PORT:587}") int porta,
                @Value("${ARARA_SMTP_USER:}") String usuario, @Value("${ARARA_SMTP_PASSWORD:}") String senha,
                @Value("${ARARA_SMTP_FROM:}") String de, @Value("${ARARA_SMTP_TLS:true}") boolean tls) {
        this.db = db; this.de = de;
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

    boolean ativo() { return envio != null; }

    @Scheduled(fixedDelayString = "${ARARA_EMAIL_POLL_MS:15000}")
    @Transactional
    public void enviarFila() {
        if (envio == null) return;
        var fila = db.queryForList("SELECT id,para,assunto,corpo,tentativas FROM email_outbox WHERE status='PENDENTE' AND proximo_envio<=now() ORDER BY id LIMIT 10 FOR UPDATE SKIP LOCKED");
        for (var m : fila) {
            long id = ((Number) m.get("id")).longValue();
            try {
                var msg = new SimpleMessage((String) m.get("para"), (String) m.get("assunto"), (String) m.get("corpo")).montar(de);
                envio.send(msg);
                db.update("UPDATE email_outbox SET status='ENVIADO',enviado_em=now(),corpo='[enviado]',link=NULL,erro=NULL WHERE id=?", id);
            } catch (Exception e) {
                int t = ((Number) m.get("tentativas")).intValue() + 1;
                log.warn("Falha ao enviar e-mail {} (tentativa {}): {}", id, t, e.getClass().getSimpleName());   // sem destinatário nem texto no log
                db.update("UPDATE email_outbox SET tentativas=?,erro=?,status=?,proximo_envio=now()+(?||' minutes')::interval WHERE id=?",
                    t, e.getClass().getSimpleName(), t >= 8 ? "FALHOU" : "PENDENTE", String.valueOf(Math.min(60, 2 << t)), id);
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
