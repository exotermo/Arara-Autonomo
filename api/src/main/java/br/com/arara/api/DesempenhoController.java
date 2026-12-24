package br.com.arara.api;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import java.time.LocalDate;
import java.time.ZoneId;
import java.util.*;

/**
 * Desempenho dos vídeos do usuário (frente A das métricas): os números do coletor diário já limpos, por rede, por vídeo
 * e por dia, junto com as vendas de afiliado do período. As métricas das redes são acumuladas (o total até o dia da coleta),
 * então o "novo no dia" é a diferença entre duas coletas seguidas, e a primeira coleta de cada vídeo não entra na série.
 */
@RestController
class DesempenhoController {
    private static final ZoneId SP = ZoneId.of("America/Sao_Paulo");
    private final JdbcTemplate db;

    DesempenhoController(JdbcTemplate db) { this.db = db; }

    static double engajamento(long views, long likes, long comentarios, long compartilhamentos) {
        return views <= 0 ? 0 : Math.round((likes + comentarios + compartilhamentos) * 1000.0 / views) / 10.0;
    }

    private static long n(Object o) { return o == null ? 0 : ((Number) o).longValue(); }

    /** PDF do mesmo desempenho: para o cliente final ou para o operador. */
    @GetMapping(value = "/api/v1/dashboard/desempenho/relatorio.pdf", produces = "application/pdf")
    org.springframework.http.ResponseEntity<byte[]> relatorio(@RequestParam(defaultValue = "30") int dias, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws java.io.IOException {
        var dados = desempenho(dias, who);
        String nome = db.queryForList("SELECT nome FROM app_user WHERE id=?", String.class, who.exigirUsuario()).stream().findFirst().orElse("");
        byte[] pdf = RelatorioPdf.gerar(nome == null ? "" : nome, dados);
        return org.springframework.http.ResponseEntity.ok()
            .header("Content-Disposition", "attachment; filename=\"relatorio-arara-" + LocalDate.now(SP) + ".pdf\"")
            .header("Cache-Control", "no-store").body(pdf);
    }

    @GetMapping("/api/v1/dashboard/desempenho")
    Map<String, Object> desempenho(@RequestParam(defaultValue = "30") int dias, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        return calcular(who.exigirUsuario(), dias);
    }

    Map<String, Object> calcular(UUID usuario, int dias) {
        if (dias < 1 || dias > 365) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "dias de 1 a 365");
        LocalDate fim = LocalDate.now(SP), inicio = fim.minusDays(dias - 1L);

        var pubs = db.queryForList("""
            SELECT x.id,x.project_id,x.destination,x.remote_url,x.published_at,p.topic
            FROM publication x JOIN content_project p ON p.id=x.project_id
            WHERE p.owner_id=? AND x.state='PUBLISHED' AND x.mode='LIVE' AND x.published_at>=?::date
            ORDER BY x.published_at DESC""", usuario, inicio);
        var ids = new ArrayList<UUID>();
        for (var p : pubs) ids.add((UUID) p.get("id"));

        // coletas de cada publicação, da mais antiga para a mais nova
        var coletas = new LinkedHashMap<UUID, List<Map<String, Object>>>();
        if (!ids.isEmpty()) {
            var in = String.join(",", Collections.nCopies(ids.size(), "?"));
            for (var m : db.queryForList("SELECT publication_id,dia,provedor,views,likes,comentarios,compartilhamentos,retencao_media FROM metrica_video WHERE publication_id IN (" + in
                + ") ORDER BY publication_id,dia", ids.toArray()))
                coletas.computeIfAbsent((UUID) m.get("publication_id"), k -> new ArrayList<>()).add(m);
        }

        var porVideo = new ArrayList<Map<String, Object>>();
        var porRede = new LinkedHashMap<String, long[]>();   // videos, views, likes, comentarios, compartilhamentos
        var serie = new TreeMap<LocalDate, long[]>();          // views, likes, comentarios, compartilhamentos novos no dia
        long tv = 0, tl = 0, tc = 0, ts = 0;
        int semMetrica = 0;
        for (var p : pubs) {
            var lista = coletas.getOrDefault((UUID) p.get("id"), List.of());
            var v = new LinkedHashMap<String, Object>();
            v.put("publicacaoId", p.get("id")); v.put("projetoId", p.get("project_id")); v.put("titulo", p.get("topic"));
            v.put("rede", p.get("destination")); v.put("url", p.get("remote_url")); v.put("publicadoEm", p.get("published_at"));
            if (lista.isEmpty()) {
                semMetrica++;
                v.put("views", null); v.put("likes", null); v.put("comentarios", null); v.put("compartilhamentos", null); v.put("engajamento", null);
                porVideo.add(v); continue;
            }
            var ult = lista.getLast();
            long vi = n(ult.get("views")), li = n(ult.get("likes")), co = n(ult.get("comentarios")), sh = n(ult.get("compartilhamentos"));
            v.put("views", vi); v.put("likes", li); v.put("comentarios", co); v.put("compartilhamentos", sh);
            v.put("engajamento", engajamento(vi, li, co, sh));
            if (ult.get("retencao_media") != null) v.put("retencao", ((Number) ult.get("retencao_media")).doubleValue());
            v.put("coletadoEm", ult.get("dia").toString());
            // novo desde a coleta anterior (se houver)
            if (lista.size() > 1) {
                var ant = lista.get(lista.size() - 2);
                v.put("novasViews", Math.max(0, vi - n(ant.get("views"))));
            }
            for (int i = 1; i < lista.size(); i++) {
                var a = lista.get(i - 1); var b = lista.get(i);
                var d = serie.computeIfAbsent(((java.sql.Date) b.get("dia")).toLocalDate(), k -> new long[4]);
                d[0] += Math.max(0, n(b.get("views")) - n(a.get("views"))); d[1] += Math.max(0, n(b.get("likes")) - n(a.get("likes")));
                d[2] += Math.max(0, n(b.get("comentarios")) - n(a.get("comentarios"))); d[3] += Math.max(0, n(b.get("compartilhamentos")) - n(a.get("compartilhamentos")));
            }
            var r = porRede.computeIfAbsent((String) p.get("destination"), k -> new long[5]);
            r[0]++; r[1] += vi; r[2] += li; r[3] += co; r[4] += sh;
            tv += vi; tl += li; tc += co; ts += sh;
            porVideo.add(v);
        }
        porVideo.sort(Comparator.comparingLong((Map<String, Object> m) -> m.get("views") == null ? -1 : n(m.get("views"))).reversed());

        var redes = new ArrayList<Map<String, Object>>();
        for (var e : porRede.entrySet()) {
            long[] r = e.getValue();
            redes.add(Map.of("rede", e.getKey(), "nome", PublicationController.NAMES.getOrDefault(e.getKey(), e.getKey()), "videos", r[0], "views", r[1], "likes", r[2],
                "comentarios", r[3], "compartilhamentos", r[4], "engajamento", engajamento(r[1], r[2], r[3], r[4])));
        }
        var dias_ = new ArrayList<Map<String, Object>>();
        for (var d = inicio; !d.isAfter(fim); d = d.plusDays(1)) {
            long[] x = serie.getOrDefault(d, new long[4]);
            dias_.add(Map.of("dia", d.toString(), "views", x[0], "likes", x[1], "comentarios", x[2], "compartilhamentos", x[3]));
        }

        var vendas = new LinkedHashMap<String, Object>();
        var vt = db.queryForMap("SELECT count(*) AS pedidos,coalesce(sum(valor),0) AS valor,coalesce(sum(comissao),0) AS comissao FROM venda_afiliado WHERE user_id=? AND dia>=?",
            usuario, java.sql.Date.valueOf(inicio));
        vendas.put("pedidos", n(vt.get("pedidos"))); vendas.put("valor", vt.get("valor")); vendas.put("comissao", vt.get("comissao"));
        vendas.put("porLoja", db.queryForList("SELECT provedor AS loja,count(*) AS pedidos,coalesce(sum(comissao),0) AS comissao FROM venda_afiliado WHERE user_id=? AND dia>=? GROUP BY provedor ORDER BY 3 DESC",
            usuario, java.sql.Date.valueOf(inicio)));

        // o que impede de medir: conexão com o provedor sem a permissão de métricas
        var avisos = new ArrayList<String>();
        for (var c : db.queryForList("SELECT provider,escopos FROM social_connection WHERE user_id=? AND status='ATIVA'", usuario)) {
            String esc = (String) c.get("escopos"), prov = (String) c.get("provider");
            if ("META".equals(prov) && !esc.contains("instagram_manage_insights")) avisos.add("Instagram: falta a permissão de métricas. Reconecte em Integrações depois de liberá-la no app da Meta.");
            if ("GOOGLE".equals(prov) && !esc.contains("yt-analytics.readonly")) avisos.add("YouTube: falta a permissão do YouTube Analytics. Reconecte em Integrações.");
            if ("TIKTOK".equals(prov) && !esc.contains("video.list")) avisos.add("TikTok: falta a permissão de ler os vídeos. Reconecte em Integrações.");
        }
        if (semMetrica > 0) avisos.add(semMetrica + (semMetrica == 1 ? " vídeo ainda não tem" : " vídeos ainda não têm") + " métrica: a coleta roda uma vez por dia, depois das 6h.");

        var out = new LinkedHashMap<String, Object>();
        out.put("periodo", Map.of("inicio", inicio.toString(), "fim", fim.toString(), "dias", dias));
        out.put("totais", Map.of("videos", pubs.size(), "views", tv, "likes", tl, "comentarios", tc, "compartilhamentos", ts, "engajamento", engajamento(tv, tl, tc, ts)));
        out.put("porRede", redes);
        out.put("porVideo", porVideo);
        out.put("serie", dias_);
        out.put("vendas", vendas);
        out.put("avisos", avisos);
        out.put("observacao", "Views, curtidas e comentários são o total acumulado até a última coleta; a série mostra o que foi acrescentado entre coletas seguidas.");
        return out;
    }

    private static String redeCurta(Object rede) {
        return PublicationController.NAMES.getOrDefault((String) rede, (String) rede).replaceAll(" \\(.*\\)", "");
    }

    /** Texto de WhatsApp/e-mail com o desempenho dos últimos `dias` dias (a partir do que {@link #calcular} devolve). */
    @SuppressWarnings("unchecked")
    static String resumoTexto(Map<String, Object> d, int dias) {
        var t = (Map<String, Object>) d.get("totais");
        var out = new StringBuilder("📊 *Desempenho dos últimos " + dias + " dias*\n");
        long views = n(t.get("views"));
        var br = java.util.Locale.forLanguageTag("pt-BR");
        if (n(t.get("videos")) == 0) return out.append("Nenhum vídeo publicado no período.").toString();
        if (views == 0 && ((List<Map<String, Object>>) d.get("porRede")).isEmpty())
            return out.append("Seus vídeos já saíram, mas as métricas ainda não foram coletadas (a coleta roda uma vez por dia, depois das 6h).").toString();
        out.append(String.format(br, "👀 %,d views em %d vídeos · ❤️ %,d · 💬 %,d · engajamento %s%%\n", views, n(t.get("videos")), n(t.get("likes")), n(t.get("comentarios")),
            String.format(br, "%.1f", ((Number) t.get("engajamento")).doubleValue())));
        long novas = 0;
        for (var s : (List<Map<String, Object>>) d.get("serie")) novas += n(s.get("views"));
        if (novas > 0) out.append(String.format(br, "📈 +%,d views novas no período\n", novas));
        for (var r : (List<Map<String, Object>>) d.get("porRede"))
            out.append(String.format(br, "  • %s: %,d views (%s%%)\n", r.get("nome").toString().replaceAll(" \\(.*\\)", ""), n(r.get("views")),
                String.format(br, "%.1f", ((Number) r.get("engajamento")).doubleValue())));
        for (var v : (List<Map<String, Object>>) d.get("porVideo")) {
            if (v.get("views") == null || n(v.get("views")) == 0) continue;
            String titulo = String.valueOf(v.get("titulo"));
            out.append(String.format(br, "🏆 Melhor: %s (%s), %,d views\n", titulo.length() > 60 ? titulo.substring(0, 59) + "…" : titulo, redeCurta(v.get("rede")), n(v.get("views"))));
            break;
        }
        var vendas = (Map<String, Object>) d.get("vendas");
        if (n(vendas.get("pedidos")) > 0)
            out.append(String.format(br, "💰 %d pedidos, R$ %.2f de comissão\n", n(vendas.get("pedidos")), ((Number) vendas.get("comissao")).doubleValue()));
        return out.toString().strip();
    }
}
