package br.com.arara.api;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

import java.util.*;

/**
 * Sugestões para o próximo vídeo a partir do desempenho (v1, regras simples e transparentes; o algoritmo vai ser afinado
 * com dados reais). Fica travada até haver vídeos medidos suficientes (ARARA_SUGESTOES_MINIMO, padrão 10): com pouco dado
 * qualquer "padrão" seria palpite. Um vídeo conta uma vez, mesmo postado em várias redes.
 */
@RestController
class SugestoesController {
    static final int VERSAO = 1;
    private final JdbcTemplate db;
    private final int minimo;

    SugestoesController(JdbcTemplate db, @Value("${ARARA_SUGESTOES_MINIMO:10}") int minimo) {
        this.db = db; this.minimo = Math.max(1, minimo);
    }

    @GetMapping("/api/v1/dashboard/desempenho/sugestoes")
    Map<String, Object> sugestoes(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        return calcular(who.exigirUsuario());
    }

    private record Linha(UUID projeto, String rede, String nicho, long views, double engajamento) {}

    Map<String, Object> calcular(UUID usuario) {
        var linhas = new ArrayList<Linha>();
        for (var r : db.queryForList("""
            SELECT x.project_id,x.destination,n.nome AS nicho,u.views,u.likes,u.comentarios,u.compartilhamentos
            FROM publication x JOIN content_project p ON p.id=x.project_id
            JOIN LATERAL (SELECT views,likes,comentarios,compartilhamentos FROM metrica_video m WHERE m.publication_id=x.id ORDER BY dia DESC LIMIT 1) u ON true
            LEFT JOIN radar_decision d ON d.projeto_id=x.project_id LEFT JOIN radar_product rp ON rp.id=d.product_id LEFT JOIN radar_niche n ON n.id=rp.nicho_id
            WHERE p.owner_id=? AND x.state='PUBLISHED' AND x.mode='LIVE' AND u.views IS NOT NULL""", usuario)) {
            long views = ((Number) r.get("views")).longValue();
            long inter = n(r.get("likes")) + n(r.get("comentarios")) + n(r.get("compartilhamentos"));
            linhas.add(new Linha((UUID) r.get("project_id"), (String) r.get("destination"), (String) r.get("nicho"), views,
                views <= 0 ? 0 : Math.round(inter * 1000.0 / views) / 10.0));
        }
        int medidos = (int) linhas.stream().map(Linha::projeto).distinct().count();
        var out = new LinkedHashMap<String, Object>();
        out.put("versaoAlgoritmo", VERSAO);
        out.put("minimo", minimo);
        out.put("medidos", medidos);
        boolean pronto = medidos >= minimo;
        out.put("pronto", pronto);
        if (!pronto) {
            out.put("mensagem", "Ainda tem pouco dado para sugerir roteiros: o Arara precisa de pelo menos " + minimo + " vídeos com métrica e você tem " + medidos
                + ". Continue publicando, que as sugestões aparecem aqui.");
            out.put("padroes", Map.of("porNicho", List.of(), "porRede", List.of()));
            out.put("sugestoes", List.of());
            return out;
        }
        double geral = linhas.stream().mapToLong(Linha::views).average().orElse(0);
        var porNicho = agrupar(linhas, true, geral);
        var porRede = agrupar(linhas, false, geral);
        out.put("mensagem", "Sugestões a partir de " + medidos + " vídeos medidos. É uma primeira versão: confira com o seu olho antes de seguir.");
        out.put("padroes", Map.of("porNicho", porNicho, "porRede", porRede, "viewsMediaGeral", Math.round(geral)));
        out.put("sugestoes", regras(porNicho, porRede));
        return out;
    }

    private static long n(Object o) { return o == null ? 0 : ((Number) o).longValue(); }

    private static List<Map<String, Object>> agrupar(List<Linha> linhas, boolean nicho, double geral) {
        var grupos = new LinkedHashMap<String, List<Linha>>();
        for (var l : linhas) {
            String k = nicho ? l.nicho() : l.rede();
            if (k == null) continue;
            grupos.computeIfAbsent(k, x -> new ArrayList<>()).add(l);
        }
        var res = new ArrayList<Map<String, Object>>();
        for (var e : grupos.entrySet()) {
            var g = e.getValue();
            double vm = g.stream().mapToLong(Linha::views).average().orElse(0), em = g.stream().mapToDouble(Linha::engajamento).average().orElse(0);
            var m = new LinkedHashMap<String, Object>();
            m.put(nicho ? "nicho" : "rede", nicho ? e.getKey() : PublicationController.NAMES.getOrDefault(e.getKey(), e.getKey()).replaceAll(" \\(.*\\)", ""));
            m.put("videos", g.stream().map(Linha::projeto).distinct().count());
            m.put("viewsMedia", Math.round(vm)); m.put("engajamentoMedio", Math.round(em * 10) / 10.0);
            m.put("vsGeral", geral <= 0 ? null : Math.round(vm / geral * 100) / 100.0);
            res.add(m);
        }
        res.sort((a, b) -> Long.compare((long) b.get("viewsMedia"), (long) a.get("viewsMedia")));
        return res;
    }

    /** Regras da v1: repetir o que rende bem (≥2 vídeos e ≥1,3× a média), rever o que rende mal (≤0,5×), priorizar a melhor rede (≥3 vídeos). */
    private static List<Map<String, Object>> regras(List<Map<String, Object>> nichos, List<Map<String, Object>> redes) {
        var s = new ArrayList<Map<String, Object>>();
        for (var m : nichos) {
            double vs = m.get("vsGeral") == null ? 0 : ((Number) m.get("vsGeral")).doubleValue();
            if (((Number) m.get("videos")).longValue() >= 2 && vs >= 1.3 && s.size() < 2)
                s.add(Map.of("tipo", "REPETIR_NICHO", "titulo", "Mais um vídeo de " + m.get("nicho"),
                    "motivo", "Seus vídeos de " + m.get("nicho") + " têm em média " + m.get("viewsMedia") + " views, " + vs + "× a média geral."));
        }
        for (var m : nichos) {
            double vs = m.get("vsGeral") == null ? 0 : ((Number) m.get("vsGeral")).doubleValue();
            if (((Number) m.get("videos")).longValue() >= 2 && vs > 0 && vs <= 0.5 && s.size() < 3)
                s.add(Map.of("tipo", "REVER_NICHO", "titulo", "Rever o nicho " + m.get("nicho"),
                    "motivo", "Os vídeos de " + m.get("nicho") + " têm só " + m.get("viewsMedia") + " views em média, " + vs + "× a média geral. Teste outro gancho ou outro tom antes de insistir."));
        }
        if (!redes.isEmpty() && ((Number) redes.getFirst().get("videos")).longValue() >= 3 && redes.size() > 1 && s.size() < 3)
            s.add(Map.of("tipo", "PRIORIZAR_REDE", "titulo", "Capriche em " + redes.getFirst().get("rede"),
                "motivo", redes.getFirst().get("rede") + " é a rede com mais views por vídeo (" + redes.getFirst().get("viewsMedia") + " em média)."));
        return s;
    }
}
