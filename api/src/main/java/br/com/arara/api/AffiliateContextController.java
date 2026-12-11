package br.com.arara.api;

import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/v1/projects")
class AffiliateContextController {
    private final JdbcTemplate db;
    AffiliateContextController(JdbcTemplate db) { this.db = db; }

    @GetMapping("/{id}/affiliate-context")
    Map<String,Object> context(@PathVariable UUID id) {
        var rows = db.queryForList("""
            SELECT p.id AS project_id,p.version AS project_version,p.status,
                   c.id AS candidate_id,c.name,c.product_url,c.source_url,c.price_text,
                   c.availability_text,a.id AS approval_id,a.decided_at
            FROM content_project p
            JOIN product_candidate c ON c.project_id=p.id AND c.superseded_approval_id IS NULL
            JOIN approval_request a ON a.project_id=p.id AND a.project_version=p.version
              AND a.kind='PRODUCT' AND a.status='APPROVED'
            WHERE p.id=? AND p.status='PRODUCT_APPROVED'
            """,id);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.CONFLICT,"Produto atual ainda não aprovado");
        return rows.getFirst();
    }
}
