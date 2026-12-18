package br.com.arara.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.net.URI;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * Publicações vistas pelo cliente (marco 110): onde cada vídeo dele foi postado, o desempenho somado e a confirmação
 * da postagem assistida (Kwai), em que o cliente posta no app e cola o link aqui.
 */
@RestController
@RequestMapping("/api/v1/dashboard/publicacoes")
class PublicacoesClienteController {
    record Confirmacao(@NotBlank @Size(max = 500) String url) {}

    private static final Map<String, Set<String>> HOSTS = Map.of(
        "KWAI", Set.of("kwai.com", "www.kwai.com", "k.kwai.com", "s.kw.ai", "kw.ai"),
        "TIKTOK", Set.of("tiktok.com", "www.tiktok.com", "vm.tiktok.com", "vt.tiktok.com", "m.tiktok.com"));
    private final JdbcTemplate db;

    PublicacoesClienteController(JdbcTemplate db) { this.db = db; }

    @GetMapping
    Map<String, Object> listar(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        var itens = db.queryForList("""
            SELECT x.id,x.project_id AS "projetoId",p.topic AS "projeto",x.destination AS "destino",x.state AS "estado",x.visibility AS "visibilidade",
                   x.remote_url AS "url",x.published_at AS "publicadoEm",x.updated_at AS "atualizadoEm",
                   m.views,m.likes,m.comentarios,m.compartilhamentos,m.retencao_media AS "retencaoMedia",m.dia AS "metricasDe"
            FROM publication x JOIN content_project p ON p.id=x.project_id
            LEFT JOIN LATERAL (SELECT * FROM metrica_video mv WHERE mv.publication_id=x.id ORDER BY dia DESC LIMIT 1) m ON true
            WHERE p.owner_id=? AND x.mode='LIVE' ORDER BY x.updated_at DESC LIMIT 100""", who.exigirUsuario());
        return Map.of("items", itens);
    }

    @PostMapping("/{id}/confirmar") @Transactional
    Map<String, Object> confirmar(@PathVariable UUID id, @Valid @RequestBody Confirmacao c, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        var rows = db.queryForList("""
            SELECT x.destination,x.state,x.project_id FROM publication x JOIN content_project p ON p.id=x.project_id
            WHERE x.id=? AND p.owner_id=? FOR UPDATE OF x""", id, who.exigirUsuario());
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var r = rows.getFirst();
        if (!"ASSISTED".equals(r.get("state"))) throw new ResponseStatusException(HttpStatus.CONFLICT, "Esta publicação não está esperando a sua confirmação");
        String dest = (String) r.get("destination");
        URI u;
        try { u = URI.create(c.url().strip()); } catch (IllegalArgumentException e) { throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Link inválido"); }
        String host = u.getHost() == null ? "" : u.getHost().toLowerCase(Locale.ROOT);
        if (!"https".equals(u.getScheme()) || !HOSTS.getOrDefault(dest, Set.of()).contains(host))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Cole o link do post no " + PublicationController.NAMES.getOrDefault(dest, dest) + " (https)");
        db.update("UPDATE publication SET state='PUBLISHED',remote_url=?,published_at=now(),last_error=NULL,updated_at=now() WHERE id=?", u.toString(), id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PUBLICATION_CONFIRMED_BY_OWNER')", r.get("project_id"));
        return Map.of("id", id, "estado", "PUBLISHED", "url", u.toString());
    }
}
