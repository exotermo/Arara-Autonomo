package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.math.BigDecimal;
import java.time.YearMonth;
import java.util.*;

/**
 * Uso e custos (marco 068). O gateway e o worker registram eventos por pacote (token de serviço); a conta lê o próprio uso.
 * O custo do Claude pelo CLI é o "equivalente em API" informado pelo próprio CLI, não uma cobrança.
 */
@RestController
class UsoController {
    private final JdbcTemplate db;
    private final ObjectMapper json;
    private final BigDecimal usdBrl;
    UsoController(JdbcTemplate db, ObjectMapper json, @Value("${ARARA_USD_BRL:5.50}") BigDecimal usdBrl) { this.db = db; this.json = json; this.usdBrl = usdBrl; }

    record Evento(@NotBlank @Pattern(regexp = "[a-z0-9_-]{2,40}") String fonte, @NotBlank @Size(max = 120) String chave,
                  @NotBlank @Pattern(regexp = "CLAUDE|GPU|API_CHAMADA") String kind,
                  @NotNull @DecimalMin("0") BigDecimal quantidade, @NotBlank @Pattern(regexp = "[a-z_]{1,20}") String unidade,
                  @NotNull @DecimalMin("0") @DecimalMax("1000") BigDecimal custoUsd, JsonNode meta) {}

    /** O dono vem do projeto do pacote; o repetido (mesma fonte e chave) volta como replayed. */
    @PostMapping("/api/v1/production-packages/{id}/usage")
    Map<String, Object> registrar(@PathVariable UUID id, @Valid @RequestBody Evento in) throws Exception {
        var rows = db.queryForList("SELECT k.project_id,p.owner_id FROM production_package k JOIN content_project p ON p.id=k.project_id WHERE k.id=?", id);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        String meta = in.meta() == null || in.meta().isNull() ? "{}" : json.writeValueAsString(in.meta());
        if (meta.length() > 4000) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "meta grande demais");
        int n = db.update("""
            INSERT INTO usage_event(user_id,project_id,package_id,kind,fonte,chave,quantidade,unidade,custo_usd,meta)
            VALUES(?,?,?,?,?,?,?,?,?,?::jsonb) ON CONFLICT (fonte,chave) DO NOTHING""",
            rows.getFirst().get("owner_id"), rows.getFirst().get("project_id"), id, in.kind(), in.fonte(), in.chave(), in.quantidade(), in.unidade(), in.custoUsd(), meta);
        return Map.of("replayed", n == 0);
    }

    /** Uso do mês (YYYY-MM, padrão o atual) de quem está logado; o administrador também vê o que não tem dono. */
    @GetMapping("/api/v1/me/uso")
    Map<String, Object> uso(@RequestParam(required = false) @Pattern(regexp = "\\d{4}-(0[1-9]|1[0-2])") String mes,
                            @RequestAttribute(Principal.ATRIBUTO) Principal p) {
        UUID user = p.exigirUsuario();
        YearMonth ym = mes == null ? YearMonth.now() : YearMonth.parse(mes);
        String donoSql = p.isAdmin() ? "(e.user_id=? OR e.user_id IS NULL)" : "e.user_id=?";
        Object[] args = {user, ym.atDay(1), ym.plusMonths(1).atDay(1)};
        var porTipo = db.queryForList("SELECT e.kind,count(*)::int AS eventos,sum(e.quantidade) AS quantidade,max(e.unidade) AS unidade,sum(e.custo_usd) AS \"custoUsd\" FROM usage_event e WHERE "
            + donoSql + " AND e.at>=? AND e.at<? GROUP BY e.kind ORDER BY e.kind", args);
        var porVideo = db.queryForList("""
            SELECT e.project_id AS "projectId",left(c.topic,120) AS topic,sum(e.custo_usd) AS "custoUsd",
              count(*) FILTER (WHERE e.kind='CLAUDE')::int AS "chamadasClaude",
              coalesce(sum(e.quantidade) FILTER (WHERE e.kind='GPU'),0) AS "segundosGpu"
            FROM usage_event e JOIN content_project c ON c.id=e.project_id WHERE""" + " " + donoSql + " " + """
             AND e.at>=? AND e.at<? GROUP BY e.project_id,c.topic ORDER BY sum(e.custo_usd) DESC,max(e.at) DESC LIMIT 50""", args);
        var porDia = db.queryForList("SELECT e.at::date AS dia,sum(e.custo_usd) AS \"custoUsd\" FROM usage_event e WHERE " + donoSql + " AND e.at>=? AND e.at<? GROUP BY 1 ORDER BY 1", args);
        BigDecimal total = BigDecimal.ZERO;
        for (var r : porTipo) total = total.add((BigDecimal) r.get("custoUsd"));
        var arm = db.queryForMap("SELECT coalesce(sum(bytes),0)::bigint AS usados,count(*)::int AS arquivos FROM user_file WHERE excluido_em IS NULL AND (user_id=?"
            + (p.isAdmin() ? " OR user_id IS NULL" : "") + ")", user);
        long cota = db.queryForObject("SELECT quota_bytes FROM app_user WHERE id=?", Long.class, user);
        return Map.of("mes", ym.toString(), "totalUsd", total, "usdBrl", usdBrl, "totalBrl", total.multiply(usdBrl).setScale(2, java.math.RoundingMode.HALF_UP),
            "porTipo", porTipo, "porVideo", porVideo, "porDia", porDia,
            "armazenamento", Map.of("usadosBytes", arm.get("usados"), "arquivos", arm.get("arquivos"), "cotaBytes", cota),
            "nota", "Custo do Claude é o equivalente em API informado pelo CLI (estimativa); GPU local custa zero; câmbio ARARA_USD_BRL é manual.");
    }
}
