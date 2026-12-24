package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;

/**
 * Resumo do dia (marco 110): na hora escolhida pelo cliente (padrão 20h, fuso de São Paulo), uma mensagem curta por
 * WhatsApp e por e-mail com o que ficou pronto, o que espera por ele, o que foi publicado, desempenho e comissões.
 * Dia sem nada: não manda. Uma vez por cliente e dia (resumo_enviado). Sai pela fila de mensagens ao cliente
 * (email_outbox → EmailWorker), e vira o evento de webhook daily.summary.
 */
@Component
class ResumoDiarioWorker {
    private static final ZoneId SP = ZoneId.of("America/Sao_Paulo");
    private static final DateTimeFormatter DIA = DateTimeFormatter.ofPattern("dd/MM", new Locale("pt", "BR"));
    private final JdbcTemplate db;
    private final String painel;
    private final boolean ativo;
    private final ObjectMapper json = new ObjectMapper();
    private final DesempenhoController desempenho;
    private final String telefoneOperador;

    /** ARARA_RESUMO_ATIVO liga o envio automático (mensagens reais a clientes reais): desligado até o administrador decidir. */
    ResumoDiarioWorker(JdbcTemplate db, @Value("${ARARA_PUBLIC_URL:}") String painel, @Value("${ARARA_RESUMO_ATIVO:false}") boolean ativo, DesempenhoController desempenho,
                       @Value("${POMBO_OPERATOR_PHONE:}") String telefoneOperador) {
        this.telefoneOperador = telefoneOperador == null ? "" : telefoneOperador.strip(); this.desempenho = desempenho; this.db = db; this.painel = painel.replaceAll("/+$", ""); this.ativo = ativo;
    }

    @Scheduled(fixedDelayString = "${ARARA_RESUMO_POLL_MS:300000}", initialDelay = 60_000)
    void ciclo() { if (ativo) rodar(LocalDate.now(SP), LocalTime.now(SP).getHour()); }

    /** Clientes cuja hora já chegou e que ainda não receberam o de hoje. Devolve quantos resumos saíram. */
    int rodar(LocalDate hoje, int horaAgora) {
        var clientes = db.queryForList("""
            SELECT u.id,u.email,u.nome,coalesce(a.resumo_whatsapp,true) AS wpp,coalesce(a.resumo_email,true) AS mail
            FROM app_user u LEFT JOIN preferencia_aviso a ON a.user_id=u.id
            WHERE u.disabled_at IS NULL AND coalesce(a.hora,20)<=? AND (coalesce(a.resumo_whatsapp,true) OR coalesce(a.resumo_email,true))
              AND NOT EXISTS (SELECT 1 FROM resumo_enviado r WHERE r.user_id=u.id AND r.dia=?)
            LIMIT 50""", horaAgora, hoje);
        int n = 0;
        for (var c : clientes) if (enviar((UUID) c.get("id"), (String) c.get("email"), (String) c.get("nome"),
            Boolean.TRUE.equals(c.get("wpp")), Boolean.TRUE.equals(c.get("mail")), hoje)) n++;
        return n;
    }

    boolean enviar(UUID usuario, String email, String nome, boolean wpp, boolean mail, LocalDate hoje) {
        if (db.update("INSERT INTO resumo_enviado(user_id,dia,canais) VALUES(?,?,'') ON CONFLICT DO NOTHING", usuario, hoje) != 1) return false;
        var d = dados(usuario, hoje);
        if (!(boolean) d.get("temNovidade")) return false;
        String texto = texto(nome, d, hoje);
        String assunto = "Arara: seu resumo de " + DIA.format(hoje);
        var canais = entregar(email, wpp, mail, assunto, texto);
        db.update("UPDATE resumo_enviado SET canais=? WHERE user_id=? AND dia=?", String.join(",", canais), usuario, hoje);
        try {
            db.queryForList("SELECT arara_emitir(?,'daily.summary',NULL,?::jsonb)", usuario, json.writeValueAsString(d));
        } catch (com.fasterxml.jackson.core.JsonProcessingException e) { /* o resumo já saiu; o evento é extra */ }
        return true;
    }

    /** Põe o texto na fila de e-mail e/ou de WhatsApp do cliente (só com telefone e aceite do WhatsApp). Devolve os canais usados. */
    List<String> entregar(String email, boolean wpp, boolean mail, String assunto, String texto) {
        var canais = new ArrayList<String>();
        if (mail && email != null && email.contains("@")) {
            db.update("INSERT INTO email_outbox(canal,para,assunto,corpo) VALUES('EMAIL',?,?,?)", email, assunto, texto);
            canais.add("EMAIL");
        }
        if (wpp) {
            // administrador: recebe no WhatsApp do operador (o número do Pombo), sem depender de uma compra com telefone
            boolean admin = !telefoneOperador.isBlank() && Boolean.TRUE.equals(db.queryForObject(
                "SELECT coalesce((SELECT role='ADMIN' FROM app_user WHERE lower(email)=lower(?)),false)", Boolean.class, email));
            var tel = admin ? List.of(telefoneOperador) : db.queryForList("""
                SELECT telefone FROM purchase_order WHERE lower(email)=lower(?) AND telefone IS NOT NULL AND aceite_whatsapp_em IS NOT NULL
                ORDER BY created_at DESC LIMIT 1""", String.class, email);
            if (!tel.isEmpty()) {
                db.update("INSERT INTO email_outbox(canal,para,assunto,corpo) VALUES('WHATSAPP',?,?,?)", tel.getFirst(), assunto, texto);
                canais.add("WHATSAPP");
            }
        }
        return canais;
    }

    Map<String, Object> dados(UUID u, LocalDate hoje) {
        var d = new LinkedHashMap<String, Object>();
        d.put("dia", hoje.toString());
        List<String> prontos = db.queryForList("""
            SELECT p.topic FROM user_file f JOIN content_project p ON p.id=f.project_id
            WHERE f.user_id=? AND f.excluido_em IS NULL AND (f.criado_em AT TIME ZONE 'America/Sao_Paulo')::date=? ORDER BY f.criado_em""", String.class, u, hoje);
        d.put("videosProntos", prontos);
        d.put("aprovacoesPendentes", db.queryForObject("""
            SELECT count(*) FROM approval_request a JOIN content_project p ON p.id=a.project_id
            WHERE p.owner_id=? AND a.status='PENDING' AND a.expires_at>now()""", Integer.class, u));
        d.put("publicados", db.queryForList("""
            SELECT x.destination AS destino,x.remote_url AS url FROM publication x JOIN content_project p ON p.id=x.project_id
            WHERE p.owner_id=? AND x.state='PUBLISHED' AND (x.published_at AT TIME ZONE 'America/Sao_Paulo')::date=?""", u, hoje));
        d.put("esperandoVoce", db.queryForObject("""
            SELECT count(*) FROM publication x JOIN content_project p ON p.id=x.project_id WHERE p.owner_id=? AND x.state='ASSISTED'""", Integer.class, u));
        d.put("falhas", db.queryForObject("""
            SELECT (SELECT count(*) FROM publication x JOIN content_project p ON p.id=x.project_id
                    WHERE p.owner_id=? AND x.state IN ('FAILED','NEEDS_HUMAN','UNKNOWN') AND (x.updated_at AT TIME ZONE 'America/Sao_Paulo')::date=?)
                 + (SELECT count(*) FROM entrega_drive e WHERE e.user_id=? AND e.status='FALHOU' AND (e.updated_at AT TIME ZONE 'America/Sao_Paulo')::date=?)""",
            Integer.class, u, hoje, u, hoje));
        d.put("viewsTotais", db.queryForObject("""
            WITH ultima AS (SELECT DISTINCT ON (m.publication_id) m.views FROM metrica_video m JOIN publication x ON x.id=m.publication_id
                            JOIN content_project p ON p.id=x.project_id WHERE p.owner_id=? ORDER BY m.publication_id,m.dia DESC)
            SELECT coalesce(sum(views),0) FROM ultima""", Long.class, u));
        // novidade de hoje: views acrescentadas pela coleta de hoje (série do dia) e o melhor vídeo da semana
        var sem = desempenho.calcular(u, 7);
        @SuppressWarnings("unchecked") var serie = (List<Map<String, Object>>) sem.get("serie");
        d.put("viewsHoje", serie.isEmpty() ? 0L : ((Number) serie.getLast().get("views")).longValue());
        @SuppressWarnings("unchecked") var videosSem = (List<Map<String, Object>>) sem.get("porVideo");
        d.put("melhorVideo", videosSem.isEmpty() || videosSem.getFirst().get("views") == null || ((Number) videosSem.getFirst().get("views")).longValue() == 0 ? null : Map.of("titulo", String.valueOf(videosSem.getFirst().get("titulo")),
            "rede", String.valueOf(videosSem.getFirst().get("rede")), "views", videosSem.getFirst().get("views")));
        var vendas = db.queryForMap("""
            SELECT count(*) AS n,coalesce(sum(comissao),0) AS comissao FROM venda_afiliado WHERE user_id=? AND dia=?""", u, hoje);
        d.put("vendasHoje", ((Number) vendas.get("n")).intValue());
        d.put("comissaoHoje", vendas.get("comissao"));
        d.put("creditos", db.queryForObject("""
            SELECT coalesce(sum(e.creditos_restantes),0) FROM entitlement e JOIN app_user x ON lower(x.email)=lower(e.email)
            WHERE x.id=? AND e.expira_em>now()""", Integer.class, u));
        // Radar (marco 112): 3 achados novos (vistos pela 1ª vez nos últimos 2 dias), para quem tem a frente RADAR
        boolean temRadar = Boolean.TRUE.equals(db.queryForObject("""
            SELECT u.role='ADMIN' OR 'RADAR'=ANY(u.frentes) OR EXISTS (SELECT 1 FROM entitlement e WHERE lower(e.email)=lower(u.email)
              AND e.expira_em>now() AND 'RADAR'=ANY(e.frentes)) FROM app_user u WHERE u.id=?""", Boolean.class, u));
        // Quantos e quais: preferências do cliente (Radar → Minhas preferências); 0 achados = não manda a seção.
        var pref = db.queryForList("SELECT achados_por_dia FROM radar_preferencia WHERE user_id=?", Integer.class, u);
        int quantos = pref.isEmpty() ? 3 : pref.getFirst();
        List<Map<String, Object>> achados = !temRadar || quantos == 0 ? List.of() : db.queryForList("""
            SELECT p.nome,p.marketplace,p.url,p.preco,p.comissao_pct,p.comissao_origem FROM radar_product p LEFT JOIN radar_niche n ON n.id=p.nicho_id
            WHERE p.primeiro_visto>now()-interval '2 days' AND p.score>0
              AND NOT EXISTS (SELECT 1 FROM radar_decision d WHERE d.user_id=? AND d.product_id=p.id)
              AND NOT EXISTS (SELECT 1 FROM alerta_radar_produto al WHERE al.user_id=? AND al.product_id=p.id)""" + RadarPreferenciaController.FILTRO + """
            ORDER BY p.score DESC,p.id LIMIT ?""", u, u, u, quantos);
        d.put("achadosRadar", achados);
        boolean novidade = !achados.isEmpty() || !prontos.isEmpty() || (int) d.get("aprovacoesPendentes") > 0 || !((List<?>) d.get("publicados")).isEmpty()
            || (long) d.get("viewsHoje") > 0 || (int) d.get("esperandoVoce") > 0 || (int) d.get("falhas") > 0 || (int) d.get("vendasHoje") > 0;
        d.put("temNovidade", novidade);
        return d;
    }

    String texto(String nome, Map<String, Object> d, LocalDate hoje) {
        var t = new StringBuilder();
        String primeiro = nome == null || nome.isBlank() ? "" : " " + nome.strip().split("\\s+")[0];
        t.append("Oi").append(primeiro).append("! Seu dia no Arara (").append(DIA.format(hoje)).append("):\n\n");
        @SuppressWarnings("unchecked") var prontos = (List<String>) d.get("videosProntos");
        if (!prontos.isEmpty()) t.append("🎬 ").append(prontos.size()).append(prontos.size() == 1 ? " vídeo ficou pronto: " : " vídeos ficaram prontos: ")
            .append(String.join(", ", prontos.stream().limit(3).map(s -> s.length() > 50 ? s.substring(0, 50) + "…" : s).toList()))
            .append(prontos.size() > 3 ? " e mais " + (prontos.size() - 3) : "").append("\n");
        @SuppressWarnings("unchecked") var pub = (List<Map<String, Object>>) d.get("publicados");
        if (!pub.isEmpty()) {
            t.append("📣 Publicados hoje:\n");
            for (var p : pub.stream().limit(5).toList())
                t.append("  • ").append(PublicationController.NAMES.getOrDefault((String) p.get("destino"), (String) p.get("destino")))
                    .append(p.get("url") == null ? "" : ": " + p.get("url")).append("\n");
        }
        int pend = (int) d.get("aprovacoesPendentes");
        if (pend > 0) t.append("✋ ").append(pend).append(pend == 1 ? " aprovação espera" : " aprovações esperam").append(" por você\n");
        int esp = (int) d.get("esperandoVoce");
        if (esp > 0) t.append("📲 ").append(esp).append(esp == 1 ? " postagem espera" : " postagens esperam").append(" você publicar no app e colar o link (Kwai/TikTok)\n");
        int falhas = (int) d.get("falhas");
        if (falhas > 0) t.append("⚠️ ").append(falhas).append(falhas == 1 ? " envio deu problema" : " envios deram problema").append(" hoje: veja no painel\n");
        long views = ((Number) d.get("viewsTotais")).longValue();
        if (views > 0) t.append("👀 ").append(String.format(Locale.forLanguageTag("pt-BR"), "%,d", views)).append(" views somadas nos vídeos do último mês\n");
        long hojeViews = (long) d.get("viewsHoje");
        if (hojeViews > 0) t.append("📈 +").append(String.format(Locale.forLanguageTag("pt-BR"), "%,d", hojeViews)).append(" views novas hoje\n");
        @SuppressWarnings("unchecked") var melhor = (Map<String, Object>) d.get("melhorVideo");
        if (melhor != null) {
            String titulo = (String) melhor.get("titulo");
            t.append("🏆 Melhor da semana: ").append(titulo.length() > 50 ? titulo.substring(0, 49) + "…" : titulo).append(" (")
                .append(PublicationController.NAMES.getOrDefault((String) melhor.get("rede"), (String) melhor.get("rede")).replaceAll(" \\(.*\\)", ""))
                .append("), ").append(String.format(Locale.forLanguageTag("pt-BR"), "%,d", ((Number) melhor.get("views")).longValue())).append(" views\n");
        }
        int vendas = (int) d.get("vendasHoje");
        if (vendas > 0) t.append("💰 ").append(vendas).append(vendas == 1 ? " venda" : " vendas").append(" hoje, R$ ")
            .append(String.format(Locale.forLanguageTag("pt-BR"), "%.2f", ((BigDecimal) d.get("comissaoHoje")).doubleValue())).append(" de comissão\n");
        @SuppressWarnings("unchecked") var achados = (List<Map<String, Object>>) d.getOrDefault("achadosRadar", List.of());
        if (!achados.isEmpty()) {
            t.append("🔎 Achados do Radar:\n");
            for (var a : achados) {
                String n = (String) a.get("nome");
                t.append("  • ").append(n.length() > 60 ? n.substring(0, 59) + "…" : n);
                if (a.get("preco") != null) t.append(" · R$ ").append(String.format(Locale.forLanguageTag("pt-BR"), "%.2f", ((Number) a.get("preco")).doubleValue()));
                String c = PomboComandos.comissao(a);
                if (c != null) t.append(" · ").append(c);
                t.append("\n    ").append(a.get("url")).append("\n");
            }
            t.append("  Gere o seu link de afiliado em Radar, no painel.\n");
        }
        t.append("🎟️ Créditos: ").append(d.get("creditos")).append("\n");
        if (!painel.isEmpty()) t.append("\nPainel: ").append(painel).append("\n");
        t.append("\nPara mudar a hora ou desligar este resumo: Integrações → Avisos.");
        return t.toString();
    }
}
