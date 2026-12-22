package br.com.arara.api;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;

/**
 * Alerta diário do Radar (marco 114). Depois da busca da madrugada, cada cliente com a frente RADAR recebe no WhatsApp os melhores
 * achados novos (as preferências dele valem), com comissão e link. Uma vez por cliente e dia; sem achado novo, não manda.
 * O operador (administrador) já recebe o aviso com os comandos, então fica de fora. Desligado até ARARA_ALERTA_RADAR_ATIVO=true.
 * Cada cliente pode desligar em preferencia_aviso.alerta_radar.
 */
@Component
class AlertaRadar {
    private static final ZoneId SP = ZoneId.of("America/Sao_Paulo");
    private final JdbcTemplate db;
    private final String painel;
    private final boolean ativo;

    AlertaRadar(JdbcTemplate db, @Value("${ARARA_PUBLIC_URL:}") String painel, @Value("${ARARA_ALERTA_RADAR_ATIVO:false}") boolean ativo) {
        this.db = db; this.painel = painel.replaceAll("/+$", ""); this.ativo = ativo;
    }

    @Scheduled(fixedDelayString = "${ARARA_ALERTA_RADAR_POLL_MS:300000}", initialDelayString = "${ARARA_ALERTA_RADAR_ATRASO_MS:75000}")
    void ciclo() { if (ativo) rodar(LocalDate.now(SP), LocalTime.now(SP).getHour()); }

    /** Devolve quantos clientes receberam o alerta. */
    int rodar(LocalDate hoje, int hora) {
        var clientes = db.queryForList("""
            SELECT u.id,u.email,u.nome FROM app_user u LEFT JOIN preferencia_aviso a ON a.user_id=u.id
            WHERE u.disabled_at IS NULL AND u.role<>'ADMIN' AND coalesce(a.alerta_radar,true) AND coalesce(a.alerta_radar_hora,8)<=?
              AND NOT EXISTS (SELECT 1 FROM alerta_radar_enviado e WHERE e.user_id=u.id AND e.dia=?)
              AND (('RADAR'=ANY(u.frentes) OR EXISTS (SELECT 1 FROM entitlement x WHERE lower(x.email)=lower(u.email)
                   AND x.expira_em>now() AND 'RADAR'=ANY(x.frentes))))
            LIMIT 50""", hora, hoje);
        int n = 0;
        for (var c : clientes) if (alertar((UUID) c.get("id"), (String) c.get("email"), (String) c.get("nome"), hoje)) n++;
        return n;
    }

    boolean alertar(UUID user, String email, String nome, LocalDate hoje) {
        var tel = db.queryForList("""
            SELECT telefone FROM purchase_order WHERE lower(email)=lower(?) AND telefone IS NOT NULL AND aceite_whatsapp_em IS NOT NULL
            ORDER BY created_at DESC LIMIT 1""", String.class, email);
        if (tel.isEmpty()) return false;   // sem WhatsApp autorizado não há o que mandar; tenta de novo amanhã
        if (db.update("INSERT INTO alerta_radar_enviado(user_id,dia,achados) VALUES(?,?,0) ON CONFLICT DO NOTHING", user, hoje) != 1) return false;
        var pref = db.queryForList("SELECT achados_por_dia FROM radar_preferencia WHERE user_id=?", Integer.class, user);
        int quantos = pref.isEmpty() ? 3 : pref.getFirst();
        if (quantos == 0) return false;
        var achados = db.queryForList("""
            SELECT p.id,p.nome,p.marketplace,p.url,p.preco,p.avaliacao,p.comissao_pct,p.comissao_origem,p.ideia
            FROM radar_product p LEFT JOIN radar_niche n ON n.id=p.nicho_id
            WHERE p.primeiro_visto>now()-interval '30 hours' AND p.score>0
              AND NOT EXISTS (SELECT 1 FROM radar_decision d WHERE d.user_id=? AND d.product_id=p.id)
              AND NOT EXISTS (SELECT 1 FROM alerta_radar_produto a WHERE a.user_id=? AND a.product_id=p.id)""" + RadarPreferenciaController.FILTRO + """
            ORDER BY p.score DESC,p.id LIMIT ?""", user, user, user, quantos);
        if (achados.isEmpty()) return false;
        for (var a : achados) db.update("INSERT INTO alerta_radar_produto(user_id,product_id,dia) VALUES(?,?,?) ON CONFLICT DO NOTHING", user, a.get("id"), hoje);
        db.update("UPDATE alerta_radar_enviado SET achados=? WHERE user_id=? AND dia=?", achados.size(), user, hoje);
        db.update("INSERT INTO email_outbox(canal,para,assunto,corpo) VALUES('WHATSAPP',?,?,?)", tel.getFirst(), "Arara: achados do Radar de hoje", texto(nome, achados));
        return true;
    }

    String texto(String nome, List<Map<String, Object>> achados) {
        String primeiro = nome == null || nome.isBlank() ? "" : " " + nome.strip().split("\\s+")[0];
        var t = new StringBuilder("*🔎 Radar de hoje*\n\nOi" + primeiro + "! Achei " + achados.size() + (achados.size() == 1 ? " produto" : " produtos") + " com potencial de venda:\n");
        int n = 1;
        for (var a : achados) {
            String nomeP = (String) a.get("nome");
            t.append("\n*").append(n++).append(". ").append(nomeP.length() > 70 ? nomeP.substring(0, 69) + "…" : nomeP).append("*\n");
            var linha = new java.util.StringJoiner(" · ");
            if (a.get("marketplace") != null) linha.add(String.valueOf(a.get("marketplace")));
            if (a.get("preco") != null) linha.add("R$ " + String.format(Locale.forLanguageTag("pt-BR"), "%.2f", ((Number) a.get("preco")).doubleValue()));
            if (a.get("avaliacao") != null) linha.add("⭐ " + a.get("avaliacao"));
            t.append(linha).append('\n');
            String c = PomboComandos.comissao(a);
            if (c != null) t.append(c).append('\n');
            if (a.get("ideia") != null) t.append("💡 ").append(a.get("ideia")).append('\n');
            t.append(a.get("url")).append('\n');
        }
        t.append("\n🔗 Para gerar o seu link de afiliado, abra o Radar no painel");
        if (!painel.isEmpty()) t.append(":\n").append(painel).append("/#/radar");
        t.append("\n\n🔕 Para parar este aviso: Integrações → Avisos.");
        return t.toString();
    }
}
