package br.com.arara.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.util.*;

@RestController
@RequestMapping("/api/v1/projects")
class ProjectController {
    private final JdbcTemplate db;
    ProjectController(JdbcTemplate db) { this.db = db; }
    record CreateRequest(@NotBlank @Size(max=500) String topic) {}
    @PostMapping @ResponseStatus(HttpStatus.CREATED) @Transactional
    Map<String,Object> create(@Valid @RequestBody CreateRequest input) {
        UUID id = UUID.randomUUID();
        db.update("INSERT INTO content_project(id,topic,status) VALUES(?,?,'DRAFT')", id, input.topic().trim());
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PROJECT_CREATED')", id);
        return Map.of("id",id,"topic",input.topic().trim(),"status","DRAFT","version",1);
    }
    @GetMapping("/{id}")
    Map<String,Object> get(@PathVariable UUID id) {
        var rows = db.queryForList("SELECT id,topic,status,version,created_at,updated_at FROM content_project WHERE id=?",id);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return rows.getFirst();
    }
    @GetMapping("/{id}/approvals")
    Map<String,Object> approvals(@PathVariable UUID id) {
        if (Boolean.FALSE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM content_project WHERE id=?)",Boolean.class,id)))
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var items=db.queryForList("""
            SELECT id,kind,status AS stored_status,
              CASE WHEN status='PENDING' AND expires_at<=now() THEN 'EXPIRED' ELSE status END AS effective_status,
              expires_at,decided_at,created_at,project_version
            FROM approval_request WHERE project_id=? ORDER BY created_at DESC,id LIMIT 50
            """,id);
        return Map.of("projectId",id,"approvals",items,"limit",50);
    }

    @PostMapping("/{id}/topic-approval") @ResponseStatus(HttpStatus.CREATED) @Transactional
    Map<String,Object> requestApproval(@PathVariable UUID id) {
        int changed = db.update("UPDATE content_project SET status='WAITING_TOPIC_APPROVAL',updated_at=now() WHERE id=? AND status='DRAFT'",id);
        if (changed != 1) throw new ResponseStatusException(HttpStatus.CONFLICT,"Projeto não está em rascunho");
        int version = db.queryForObject("SELECT version FROM content_project WHERE id=?",Integer.class,id);
        UUID approvalId = UUID.randomUUID();
        db.update("INSERT INTO approval_request(id,project_id,project_version,status,expires_at) VALUES(?,?,?,'PENDING',now() + interval '24 hours')",approvalId,id,version);
        db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_APPROVAL',?,jsonb_build_object('approval_id',?::text,'project_id',?::text))", UUID.randomUUID(),"approval:"+approvalId,approvalId,id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'TOPIC_APPROVAL_REQUESTED')",id);
        return Map.of("approvalId",approvalId,"projectId",id,"status","PENDING","notification","QUEUED_NOT_DELIVERED");
    }
}
