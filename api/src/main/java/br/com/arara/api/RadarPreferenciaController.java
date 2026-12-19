package br.com.arara.api;

import java.math.BigDecimal;
import java.util.*;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

/** Preferências do Radar por cliente (marco 112). A coleta é uma só (agenda do admin); cada dono de plano escolhe
 *  o que vê no painel e recebe no WhatsApp e no resumo: lojas, nichos, faixa de preço, comissão mínima e achados por dia. */
@RestController
class RadarPreferenciaController {
    static final List<String> LOJAS = List.of("SHOPEE", "AMAZON", "MERCADO_LIVRE");
    private final JdbcTemplate db; private final Acesso acesso;

    RadarPreferenciaController(JdbcTemplate db, Acesso acesso) { this.db = db; this.acesso = acesso; }

    /** Trecho SQL para o WHERE: p = radar_product, n = radar_niche do produto. Um parâmetro: o user_id.
     *  Sem preferência gravada, não filtra. Com comissão mínima, produto sem comissão conhecida fica de fora. */
    static final String FILTRO = """
         AND NOT EXISTS (SELECT 1 FROM radar_preferencia pr WHERE pr.user_id=? AND NOT (
              p.marketplace = ANY(pr.lojas)
              AND (cardinality(pr.nichos)=0 OR n.slug = ANY(pr.nichos))
              AND (pr.preco_min IS NULL OR p.preco >= pr.preco_min)
              AND (pr.preco_max IS NULL OR p.preco <= pr.preco_max)
              AND (pr.comissao_min_pct IS NULL OR p.comissao_pct >= pr.comissao_min_pct)))""";

    record Preferencia(List<String> lojas, List<String> nichos, BigDecimal precoMin, BigDecimal precoMax, BigDecimal comissaoMinPct, Integer achadosPorDia) {}

    @GetMapping("/api/v1/dashboard/radar/preferencias")
    Map<String, Object> ler(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        acesso.exigirFrente(who, "RADAR");
        return ler(who.exigirUsuario());
    }

    Map<String, Object> ler(UUID user) {
        var r = db.queryForList("""
            SELECT array_to_string(lojas,',') AS lojas,array_to_string(nichos,',') AS nichos,preco_min AS "precoMin",preco_max AS "precoMax",
                   comissao_min_pct AS "comissaoMinPct",achados_por_dia AS "achadosPorDia",atualizado_em AS "atualizadoEm"
            FROM radar_preferencia WHERE user_id=?""", user);
        var m = new LinkedHashMap<String, Object>();
        if (r.isEmpty()) {
            m.put("lojas", LOJAS); m.put("nichos", List.of()); m.put("precoMin", null); m.put("precoMax", null);
            m.put("comissaoMinPct", null); m.put("achadosPorDia", 3); m.put("atualizadoEm", null);
        } else {
            m.putAll(r.getFirst());
            m.put("lojas", lista((String) m.get("lojas"))); m.put("nichos", lista((String) m.get("nichos")));
        }
        m.put("lojasDisponiveis", LOJAS);
        return m;
    }

    private static List<String> lista(String s) { return s == null || s.isEmpty() ? List.of() : List.of(s.split(",")); }

    @PutMapping("/api/v1/dashboard/radar/preferencias")
    Map<String, Object> salvar(@RequestBody Preferencia in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        acesso.exigirFrente(who, "RADAR");
        UUID user = who.exigirUsuario();
        var lojas = in.lojas() == null ? LOJAS : in.lojas().stream().distinct().toList();
        if (lojas.isEmpty() || !LOJAS.containsAll(lojas)) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Escolha ao menos uma loja: Shopee, Amazon ou Mercado Livre");
        var nichos = in.nichos() == null ? List.<String>of() : in.nichos().stream().distinct().toList();
        if (nichos.size() > 30) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "No máximo 30 nichos");
        if (!nichos.isEmpty()) {
            Integer ok = db.queryForObject("SELECT count(*) FROM radar_niche WHERE slug = ANY(?::text[])", Integer.class, "{" + String.join(",", nichos.stream().map(x -> x.replaceAll("[^a-z0-9-]", "")).toList()) + "}");
            if (ok == null || ok != nichos.size()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Nicho desconhecido");
        }
        if (in.precoMin() != null && in.precoMin().signum() < 0) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Preço mínimo inválido");
        if (in.precoMax() != null && in.precoMax().signum() <= 0) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Preço máximo inválido");
        if (in.precoMin() != null && in.precoMax() != null && in.precoMin().compareTo(in.precoMax()) > 0)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "O preço mínimo passa do máximo");
        if (in.comissaoMinPct() != null && (in.comissaoMinPct().signum() < 0 || in.comissaoMinPct().compareTo(BigDecimal.valueOf(100)) > 0))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Comissão mínima entre 0 e 100%");
        int achados = in.achadosPorDia() == null ? 3 : in.achadosPorDia();
        if (achados < 0 || achados > 10) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Achados por dia entre 0 e 10");
        db.update("""
            INSERT INTO radar_preferencia(user_id,lojas,nichos,preco_min,preco_max,comissao_min_pct,achados_por_dia) VALUES(?,?::text[],?::text[],?,?,?,?)
            ON CONFLICT (user_id) DO UPDATE SET lojas=excluded.lojas,nichos=excluded.nichos,preco_min=excluded.preco_min,preco_max=excluded.preco_max,
              comissao_min_pct=excluded.comissao_min_pct,achados_por_dia=excluded.achados_por_dia,atualizado_em=now()""",
            user, "{" + String.join(",", lojas) + "}", "{" + String.join(",", nichos) + "}", in.precoMin(), in.precoMax(), in.comissaoMinPct(), achados);
        return ler(user);
    }

    int achadosPorDia(UUID user) {
        var r = db.queryForList("SELECT achados_por_dia FROM radar_preferencia WHERE user_id=?", Integer.class, user);
        return r.isEmpty() ? 3 : r.getFirst();
    }
}
