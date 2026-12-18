package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import java.util.regex.Pattern;

/**
 * Desempenho real dos vídeos (marco 110): uma vez por dia, depois das 6h, lê as métricas das publicações dos últimos 30 dias
 * com o token da conta do dono (YouTube Analytics, TikTok video.list, Instagram insights) e as vendas dos programas de
 * afiliado com API (Shopee, Hotmart, Kiwify). O Radar usa a média por nicho na nota (GET /api/v1/radar/desempenho).
 * Falha de um provedor não derruba os outros; nada aqui publica ou altera conteúdo.
 */
@Component
@RestController
class MetricasWorker {
    private static final Logger log = LoggerFactory.getLogger(MetricasWorker.class);
    private static final ZoneId SP = ZoneId.of("America/Sao_Paulo");
    private static final Pattern TIKTOK_ID = Pattern.compile("/video/(\\d{6,25})");
    private final JdbcTemplate db;
    private final Conexoes conexoes;
    private final Afiliados afiliados;
    private final String ytAnalytics, tiktok, graph;
    private final ObjectMapper json = new ObjectMapper();

    MetricasWorker(JdbcTemplate db, Conexoes conexoes, Afiliados afiliados,
                   @Value("${ARARA_YT_ANALYTICS_URL:https://youtubeanalytics.googleapis.com/v2}") String ytAnalytics,
                   @Value("${ARARA_TIKTOK_API_URL:https://open.tiktokapis.com}") String tiktok,
                   @Value("${ARARA_META_GRAPH_URL:https://graph.facebook.com/v23.0}") String graph) {
        this.db = db; this.conexoes = conexoes; this.afiliados = afiliados;
        this.ytAnalytics = ytAnalytics.replaceAll("/+$", ""); this.tiktok = tiktok.replaceAll("/+$", ""); this.graph = graph.replaceAll("/+$", "");
        ClienteHttp.exigirHttps(this.ytAnalytics, this.tiktok, this.graph);
    }

    @Scheduled(fixedDelayString = "${ARARA_METRICAS_POLL_MS:900000}", initialDelay = 90_000)
    void ciclo() {
        if (LocalTime.now(SP).getHour() < 6) return;
        coletarVideos(LocalDate.now(SP), 40);
        coletarVendas(LocalDate.now(SP));
    }

    /** Publicações reais dos últimos 30 dias ainda sem métrica de hoje (no máximo `limite` por ciclo). */
    int coletarVideos(LocalDate hoje, int limite) {
        var fila = db.queryForList("""
            SELECT x.id,x.destination,x.remote_id,x.remote_url,p.owner_id FROM publication x JOIN content_project p ON p.id=x.project_id
            WHERE x.state='PUBLISHED' AND x.mode='LIVE' AND p.owner_id IS NOT NULL AND x.published_at>now()-interval '30 days'
              AND NOT EXISTS (SELECT 1 FROM metrica_video m WHERE m.publication_id=x.id AND m.dia=?)
            ORDER BY x.published_at DESC LIMIT ?""", hoje, limite);
        int n = 0;
        for (var r : fila) {
            try {
                var m = medir((String) r.get("destination"), (String) r.get("remote_id"), (String) r.get("remote_url"), (UUID) r.get("owner_id"), hoje);
                if (m == null) continue;
                db.update("""
                    INSERT INTO metrica_video(publication_id,dia,provedor,views,likes,comentarios,compartilhamentos,minutos_assistidos,retencao_media,inscritos,extra)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?::jsonb) ON CONFLICT (publication_id,dia) DO UPDATE SET views=EXCLUDED.views,likes=EXCLUDED.likes,
                      comentarios=EXCLUDED.comentarios,compartilhamentos=EXCLUDED.compartilhamentos,minutos_assistidos=EXCLUDED.minutos_assistidos,
                      retencao_media=EXCLUDED.retencao_media,inscritos=EXCLUDED.inscritos,extra=EXCLUDED.extra,coletado_em=now()""",
                    r.get("id"), hoje, m.get("provedor"), m.get("views"), m.get("likes"), m.get("comentarios"), m.get("compartilhamentos"),
                    m.get("minutos"), m.get("retencao"), m.get("inscritos"), json.writeValueAsString(m.getOrDefault("extra", Map.of())));
                n++;
            } catch (ResponseStatusException e) {
                // sem conexão (404) ou revogada (409): o painel já mostra; não insiste hoje
                if (e.getStatusCode() != HttpStatus.NOT_FOUND && e.getStatusCode() != HttpStatus.CONFLICT)
                    log.warn("métricas de {} falharam ({})", r.get("id"), e.getStatusCode());
            } catch (RuntimeException | com.fasterxml.jackson.core.JsonProcessingException e) {
                log.warn("métricas de {} falharam ({})", r.get("id"), e.getClass().getSimpleName());
            }
        }
        return n;
    }

    Map<String, Object> medir(String destino, String remoteId, String url, UUID dono, LocalDate hoje) {
        var m = new LinkedHashMap<String, Object>();
        switch (destino) {
            case "YOUTUBE_SHORTS", "YOUTUBE" -> {
                if (remoteId == null) return null;
                var a = conexoes.acesso(dono, "GOOGLE");
                if (!a.escopos().contains(GoogleOAuth.ESCOPO_ANALYTICS)) return null;
                var r = ClienteHttp.get(ClienteHttp.comQuery(ytAnalytics + "/reports", Map.of("ids", "channel==MINE", "startDate", "2020-01-01",
                    "endDate", hoje.toString(), "metrics", "views,estimatedMinutesWatched,averageViewPercentage,likes,comments,shares,subscribersGained",
                    "filters", "video==" + remoteId)), ClienteHttp.bearer(a.token()), "o YouTube Analytics");
                if (!r.ok()) { log.warn("YouTube Analytics respondeu {}", r.status()); return null; }
                JsonNode linha = r.corpo().path("rows").path(0);
                m.put("provedor", "YOUTUBE");
                m.put("views", num(linha, 0)); m.put("minutos", dec(linha, 1)); m.put("retencao", dec(linha, 2)); m.put("likes", num(linha, 3));
                m.put("comentarios", num(linha, 4)); m.put("compartilhamentos", num(linha, 5)); m.put("inscritos", num(linha, 6));
            }
            case "TIKTOK" -> {
                String id = remoteId != null && remoteId.matches("\\d{6,25}") ? remoteId : null;
                if (id == null && url != null) { var mt = TIKTOK_ID.matcher(url); if (mt.find()) id = mt.group(1); }
                if (id == null) return null;   // rascunho ainda não confirmado
                var a = conexoes.acesso(dono, "TIKTOK");
                if (!a.escopos().contains("video.list")) return null;
                var r = ClienteHttp.postJson(tiktok + "/v2/video/query/?fields=id,view_count,like_count,comment_count,share_count",
                    "{\"filters\":{\"video_ids\":[\"" + id + "\"]}}", ClienteHttp.bearer(a.token()), "o TikTok");
                if (!r.ok()) { log.warn("TikTok video.query respondeu {}", r.status()); return null; }
                JsonNode v = r.corpo().path("data").path("videos").path(0);
                if (v.isMissingNode()) return null;
                m.put("provedor", "TIKTOK");
                m.put("views", v.path("view_count").asLong()); m.put("likes", v.path("like_count").asLong());
                m.put("comentarios", v.path("comment_count").asLong()); m.put("compartilhamentos", v.path("share_count").asLong());
            }
            case "IG_REELS" -> {
                if (remoteId == null) return null;
                var a = conexoes.acesso(dono, "META");
                if (!a.escopos().contains("instagram_manage_insights")) return null;
                var r = ClienteHttp.get(graph + "/" + remoteId + "/insights?metric=views,likes,comments,shares,saved,reach", ClienteHttp.bearer(a.token()), "a Meta");
                if (!r.ok()) { log.warn("Instagram insights respondeu {}", r.status()); return null; }
                var val = new LinkedHashMap<String, Long>();
                for (JsonNode d : r.corpo().path("data")) val.put(d.path("name").asText(), d.path("values").path(0).path("value").asLong());
                m.put("provedor", "INSTAGRAM");
                m.put("views", val.get("views")); m.put("likes", val.get("likes")); m.put("comentarios", val.get("comments"));
                m.put("compartilhamentos", val.get("shares"));
                m.put("extra", Map.of("salvamentos", val.getOrDefault("saved", 0L), "alcance", val.getOrDefault("reach", 0L)));
            }
            default -> { return null; }
        }
        return m;
    }

    /** Vendas e comissões dos últimos 7 dias de quem ligou Shopee, Hotmart ou Kiwify; uma vez por dia por programa. */
    void coletarVendas(LocalDate hoje) {
        var fila = db.queryForList("""
            SELECT c.user_id,c.provedor FROM credencial_cliente c WHERE c.provedor IN ('SHOPEE','HOTMART','KIWIFY')
              AND NOT EXISTS (SELECT 1 FROM venda_afiliado v WHERE v.user_id=c.user_id AND v.provedor=c.provedor AND v.coletado_em::date=?)
            LIMIT 20""", hoje);
        for (var r : fila) {
            UUID u = (UUID) r.get("user_id"); String p = (String) r.get("provedor");
            var campos = afiliados.campos(u, p);
            if (campos == null) continue;
            try {
                for (var v : afiliados.vendas(p, campos, hoje.minusDays(7), hoje))
                    db.update("""
                        INSERT INTO venda_afiliado(user_id,provedor,pedido_ref,produto,produto_ref,dia,valor,comissao,status) VALUES(?,?,?,?,?,?,?,?,?)
                        ON CONFLICT (user_id,provedor,pedido_ref) DO UPDATE SET comissao=EXCLUDED.comissao,status=EXCLUDED.status,valor=EXCLUDED.valor,coletado_em=now()""",
                        u, p, cortar(v.pedidoRef(), 200), cortar(v.produto(), 300), cortar(v.produtoRef(), 100), v.dia(), v.valor(), v.comissao(), cortar(v.status(), 40));
                db.update("UPDATE credencial_cliente SET ultimo_erro=NULL WHERE user_id=? AND provedor=?", u, p);
            } catch (ResponseStatusException e) {
                db.update("UPDATE credencial_cliente SET ultimo_erro=? WHERE user_id=? AND provedor=?",
                    e.getStatusCode() == HttpStatus.BAD_REQUEST ? "As credenciais pararam de funcionar: cole de novo" : "Não consegui ler as vendas hoje", u, p);
            } catch (RuntimeException e) {
                log.warn("vendas de {} falharam ({})", p, e.getClass().getSimpleName());
            }
        }
    }

    /**
     * Para o Radar (token de serviço): desempenho dos vídeos publicados por nicho, últimos 60 dias. nota de 0 a 1 combina
     * views (escala log, 100 mil = 1) e retenção média; o Radar soma ou tira até 5 pontos em torno do neutro (0,5).
     */
    @GetMapping("/api/v1/radar/desempenho")
    Map<String, Object> desempenho(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        var nichos = new LinkedHashMap<String, Object>();
        for (var r : db.queryForList("""
            WITH ultima AS (SELECT DISTINCT ON (publication_id) publication_id,views,retencao_media FROM metrica_video ORDER BY publication_id,dia DESC)
            SELECT n.slug,count(*) AS videos,avg(u.views) AS views_media,avg(u.retencao_media) AS retencao_media
            FROM ultima u JOIN publication x ON x.id=u.publication_id JOIN radar_decision d ON d.projeto_id=x.project_id
            JOIN radar_product rp ON rp.id=d.product_id JOIN radar_niche n ON n.id=rp.nicho_id
            WHERE x.published_at>now()-interval '60 days' GROUP BY n.slug""")) {
            double views = r.get("views_media") == null ? 0 : ((Number) r.get("views_media")).doubleValue();
            Double ret = r.get("retencao_media") == null ? null : ((Number) r.get("retencao_media")).doubleValue();
            double nv = Math.min(1.0, Math.log10(views + 1) / 5.0);
            double nota = ret == null ? nv : 0.7 * nv + 0.3 * Math.min(1.0, ret / 100.0);
            var m = new LinkedHashMap<String, Object>();
            m.put("videos", ((Number) r.get("videos")).intValue()); m.put("viewsMedia", Math.round(views));
            if (ret != null) m.put("retencaoMedia", Math.round(ret * 10) / 10.0);
            m.put("nota", Math.round(nota * 1000) / 1000.0);
            nichos.put((String) r.get("slug"), m);
        }
        return Map.of("nichos", nichos);
    }

    private static Long num(JsonNode linha, int i) { return linha.path(i).isMissingNode() ? null : linha.path(i).asLong(); }
    private static BigDecimal dec(JsonNode linha, int i) { return linha.path(i).isMissingNode() ? null : new BigDecimal(linha.path(i).asText()); }
    private static String cortar(String s, int n) { return s == null ? null : s.length() <= n ? s : s.substring(0, n); }
}
