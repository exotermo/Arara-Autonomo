package br.com.arara.api;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.HexFormat;
import java.util.Map;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/**
 * Painel único no WhatsApp: em vez de uma mensagem por aviso, cada destinatário tem uma mensagem viva que é EDITADA
 * enquanto a janela de edição do WhatsApp (15 min) está aberta; depois disso o aviso vai numa mensagem nova e a antiga
 * é apagada para todos. Mensagem com anexo ou muito longa (roteiro, vídeo) continua separada. Desligado por padrão
 * (ARARA_PAINEL_WHATSAPP=true liga). Falha ao editar nunca perde o aviso: cai para mensagem nova.
 */
@Component
@ConditionalOnProperty(name = "arara.pombo.outbound-enabled", havingValue = "true")
class PainelWhatsapp {
    private static final Logger log = LoggerFactory.getLogger(PainelWhatsapp.class);
    static final Duration JANELA = Duration.ofMinutes(13);   // a do Pombo é de 15 min; a folga cobre o tempo na fila
    static final int LIMITE_CONTEUDO = 3400;
    private static final ZoneId SP = ZoneId.of("America/Sao_Paulo");
    private final JdbcTemplate db;
    private final PomboCliente pombo;
    private final boolean ligado;

    PainelWhatsapp(JdbcTemplate db, PomboCliente pombo, @Value("${ARARA_PAINEL_WHATSAPP:false}") boolean ligado) {
        this.db = db; this.pombo = pombo; this.ligado = ligado;
    }

    /** Envia (ou atualiza) o painel do destinatário com o aviso da vez. Devolve o id da mensagem viva. Lança para o job tentar de novo. */
    synchronized UUID publicar(String canal, String para, String conteudo, String chave, Map<String, Object> anexo) throws Exception {
        if (!ligado || anexo != null || conteudo.length() > LIMITE_CONTEUDO) return pombo.enviar(canal, para, conteudo, null, chave, anexo);
        int pend = pendentes();
        String texto = moldura(conteudo, pend, ZonedDateTime.now(SP), false);
        String hash = sha(conteudo.strip() + "|" + pend);   // a hora do cabeçalho não conta como mudança
        var atual = db.queryForList("SELECT mensagem_id,texto_hash,enviada_em>now()-make_interval(secs=>?) AS aberta FROM painel_whatsapp WHERE destino=?", (double) JANELA.toSeconds(), para);
        if (!atual.isEmpty() && (Boolean) atual.getFirst().get("aberta")) {
            UUID id = (UUID) atual.getFirst().get("mensagem_id");
            if (hash.equals(atual.getFirst().get("texto_hash"))) return id;   // nada mudou
            int st = -1;
            try { st = pombo.editar(id, texto); } catch (Exception e) { log.warn("Painel: falha ao editar ({}), manda mensagem nova", e.getClass().getSimpleName()); }
            if (st == 200 || st == 202 || st == 204) {
                db.update("UPDATE painel_whatsapp SET texto_hash=?,atualizada_em=now() WHERE destino=?", hash, para);
                return id;
            }
            if (st == 409 && "not_sent_yet".equals(pombo.lastEditCode)) throw new IllegalStateException("Painel: mensagem anterior ainda na fila do Pombo, tenta de novo");
            log.info("Painel: edição recusada (HTTP {}), manda mensagem nova", st);
        }
        // Mensagem nova: introdução só aqui; a antiga some depois que a nova foi aceita.
        UUID novo = pombo.enviar(canal, para, moldura(conteudo, pend, ZonedDateTime.now(SP), true), null, chave, null);
        UUID velho = atual.isEmpty() ? null : (UUID) atual.getFirst().get("mensagem_id");
        db.update("""
            INSERT INTO painel_whatsapp(destino,mensagem_id,texto_hash) VALUES(?,?,?)
            ON CONFLICT (destino) DO UPDATE SET mensagem_id=EXCLUDED.mensagem_id,texto_hash=EXCLUDED.texto_hash,enviada_em=now(),atualizada_em=now()""", para, novo, hash);
        if (velho != null && !velho.equals(novo)) {
            try { pombo.apagar(velho); } catch (Exception e) { log.warn("Painel: não consegui apagar a mensagem antiga ({})", e.getClass().getSimpleName()); }
        }
        return novo;
    }

    /** Mensagem própria, que nunca é editada nem apagada pelo painel: aprovação, publicação, falha e resposta com dados. */
    UUID separada(String canal, String para, String conteudo, String chave, Map<String, Object> anexo) throws Exception {
        return pombo.enviar(canal, para, conteudo, null, chave, anexo);
    }

    /** Quantas decisões esperam o operador agora (para o cabeçalho e o menu). */
    int pendentes() {
        Integer n = db.queryForObject("SELECT count(*) FROM approval_request WHERE status='PENDING' AND expires_at>clock_timestamp()", Integer.class);
        return n == null ? 0 : n;
    }

    /** Texto do painel: cabeçalho, o aviso da vez e o menu de contexto. A introdução aparece só na mensagem nova. */
    static String moldura(String conteudo, int pendentes, ZonedDateTime agora, boolean intro) {
        var sb = new StringBuilder("*🕊️ Arara · painel*  _" + DateTimeFormatter.ofPattern("dd/MM HH:mm").format(agora) + "_\n");
        if (intro) sb.append("_Esta mensagem se atualiza sozinha; uma nova só chega depois de 15 minutos._\n");
        sb.append("\n").append(conteudo.strip()).append("\n\n──────────\n");
        sb.append(pendentes > 0 ? "📌 *Esperando você:* " + pendentes + (pendentes == 1 ? " decisão" : " decisões") + "\n" : "📌 Nada esperando você.\n");
        sb.append("*Comandos:* STATUS (andamento) · RADAR (achados) · AJUDA (todos)");
        return sb.toString();
    }

    private static String sha(String s) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(s.getBytes(StandardCharsets.UTF_8))); }
        catch (Exception e) { throw new IllegalStateException(e); }
    }
}
