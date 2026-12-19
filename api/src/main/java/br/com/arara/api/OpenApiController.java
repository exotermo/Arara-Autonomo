package br.com.arara.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import org.springframework.core.io.Resource;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.util.Map;
import java.util.UUID;

/**
 * API aberta v1, para automações (n8n, Zapier, Make, scripts). Só chave de API, com escopos. Reaproveita as regras do painel
 * (frentes, créditos, dono do projeto), então uma chave nunca enxerga nem faz mais do que o próprio usuário faria no painel.
 */
@RestController
@RequestMapping("/api/v1/open")
class OpenApiController {
    private final JdbcTemplate db;
    private final DashboardController painel;
    private final RadarController radar;
    private final ArquivosController arquivos;
    private final Acesso acesso;

    OpenApiController(JdbcTemplate db, DashboardController painel, RadarController radar, ArquivosController arquivos, Acesso acesso) {
        this.db = db; this.painel = painel; this.radar = radar; this.arquivos = arquivos; this.acesso = acesso;
    }

    private static void escopo(Principal who, String e) {
        if (!who.temEscopo(e)) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "A chave não tem o escopo " + e);
    }

    /** A especificação da API é pública (o filtro de autenticação deixa passar só este GET). */
    @GetMapping(value = "/openapi.yaml", produces = "application/yaml")
    ResponseEntity<Resource> especificacao() {
        return ResponseEntity.ok().header("Cache-Control", "public, max-age=300").header("X-Content-Type-Options", "nosniff").body(new org.springframework.core.io.ClassPathResource("static/openapi.yaml"));
    }

    @GetMapping("/me")
    Map<String, Object> eu(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        var r = db.queryForMap("SELECT id,email,nome FROM app_user WHERE id=?", who.exigirUsuario());
        return Map.of("id", r.get("id"), "email", r.get("email"), "nome", r.get("nome"), "frentes", acesso.frentesDe(who), "escopos", who.escopos().stream().sorted().toList(), "creditosVideo", acesso.creditosVideo(who) == null ? -1 : acesso.creditosVideo(who));
    }

    @GetMapping("/projects")
    Map<String, Object> projetos(@RequestParam(defaultValue = "50") int limit, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        escopo(who, "projects:read");
        return painel.list(limit, false, who);
    }

    @PostMapping("/projects") @ResponseStatus(HttpStatus.CREATED)
    Map<String, Object> criar(@Valid @RequestBody DashboardController.Brief brief, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        escopo(who, "projects:write");
        return painel.create(brief, who);
    }

    @GetMapping("/projects/{id}")
    Map<String, Object> projeto(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        escopo(who, "projects:read");
        return painel.get(id, who);
    }

    /** Vídeo final do projeto, com Range (o Spring atende sozinho). 404 enquanto não houver vídeo aprovado e entregue. */
    @GetMapping("/projects/{id}/video")
    ResponseEntity<Resource> video(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        escopo(who, "files:read");
        acesso.exigirProjeto(who, id);
        var f = db.queryForList("SELECT id FROM user_file WHERE project_id=? AND excluido_em IS NULL ORDER BY criado_em DESC LIMIT 1", UUID.class, id);
        if (f.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Este projeto ainda não tem vídeo final");
        return arquivos.baixar(f.getFirst(), who);
    }

    @GetMapping("/radar/products")
    Map<String, Object> produtos(@RequestParam(required = false) @Pattern(regexp = "[a-z0-9-]{2,60}") String nicho,
                                 @RequestParam(required = false) @Pattern(regexp = "[a-z0-9-]{2,60}") String subnicho,
                                 @RequestParam(required = false) @Pattern(regexp = "NOVO|APROVADO|DESCARTADO|VIROU_VIDEO|ATIVOS") String status,
                                 @RequestParam(required = false) @Size(min = 2, max = 60) String q,
                                 @RequestParam(defaultValue = "50") int limit, @RequestParam(defaultValue = "0") int offset,
                                 @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        escopo(who, "radar:read");
        return radar.produtos(nicho, subnicho, status, null, q, limit, offset, true, who);   // API aberta: sem o filtro de preferências (marco 112)
    }

    record Decisao(@NotNull @Pattern(regexp = "NOVO|APROVADO|DESCARTADO") String status) {}

    @PostMapping("/radar/products/{id}/decision")
    Map<String, Object> decidir(@PathVariable UUID id, @Valid @RequestBody Decisao in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        escopo(who, "radar:write");
        return radar.decidir(id, new RadarController.DecisaoIn(in.status(), null), who);
    }

    /** Alternativa por consulta aos webhooks: eventos dos projetos do usuário depois do cursor. */
    @GetMapping("/events")
    Map<String, Object> eventos(@RequestParam(defaultValue = "0") long after, @RequestParam(defaultValue = "100") int limit, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        escopo(who, "events:read");
        if (limit < 1 || limit > 500 || after < 0) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "limit entre 1 e 500 e after >= 0");
        var itens = db.queryForList("""
            SELECT e.id,e.project_id AS "projectId",e.event_type AS type,e.created_at AS "createdAt" FROM audit_event e JOIN content_project p ON p.id=e.project_id
            WHERE p.owner_id=? AND e.id>? ORDER BY e.id LIMIT ?""", who.exigirUsuario(), after, limit);
        return Map.of("items", itens, "next", itens.isEmpty() ? after : ((Number) itens.getLast().get("id")).longValue());
    }
}
