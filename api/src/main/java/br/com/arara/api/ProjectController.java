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
              expires_at,decided_at,created_at,project_version,renewed_from
            FROM approval_request WHERE project_id=? ORDER BY created_at DESC,id LIMIT 50
            """,id);
        return Map.of("projectId",id,"approvals",items,"limit",50);
    }

    @GetMapping("/{id}/approvals/{approvalId}/notification")
    Map<String,Object> notification(@PathVariable UUID id,@PathVariable UUID approvalId) {
        var rows=db.queryForList("""
            SELECT j.status, j.attempts, j.pombo_message_id, j.available_at, j.lease_until
            FROM approval_request a JOIN job j ON j.kind='NOTIFY_APPROVAL'
              AND j.dedupe_key='approval:'||a.id::text
            WHERE a.id=? AND a.project_id=?
            """,approvalId,id);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND,"Notificação não encontrada");
        var row=rows.getFirst();
        Map<String,Object> result=new LinkedHashMap<>();
        result.put("projectId",id); result.put("approvalId",approvalId);
        result.put("jobStatus",row.get("status")); result.put("attempts",row.get("attempts"));
        result.put("pomboMessageId",row.get("pombo_message_id"));
        result.put("availableAt",row.get("available_at")); result.put("leaseUntil",row.get("lease_until"));
        result.put("deliveryStatus","UNKNOWN");
        result.put("interpretation","Estado local; mesmo com ID, entrega ao WhatsApp não foi verificada.");
        return result;
    }

    record RenewRequest(Boolean reviewConfirmed) {}
    @PostMapping("/{id}/approvals/{approvalId}/renew") @ResponseStatus(HttpStatus.CREATED) @Transactional
    Map<String,Object> renew(@PathVariable UUID id,@PathVariable UUID approvalId,@RequestBody(required=false) RenewRequest input) {
        var oldRows=db.queryForList("SELECT id,project_id,kind,status,project_version,expires_at<=clock_timestamp() AS due FROM approval_request WHERE id=? AND project_id=? FOR UPDATE",approvalId,id);
        if (oldRows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND,"Aprovação não encontrada");
        var old=oldRows.getFirst();
        var previous=db.queryForList("SELECT id FROM approval_request WHERE renewed_from=?",approvalId);
        if (!previous.isEmpty()) return Map.of("projectId",id,"approvalId",previous.getFirst().get("id"),"replayed",true);
        String kind=(String)old.get("kind");
        if ("SCRIPT".equals(kind)) throw new ResponseStatusException(HttpStatus.CONFLICT,"Submeta novamente o pacote de roteiro para revisão");
        if (("PRODUCT".equals(kind)||"LINK".equals(kind)) && (input==null || !Boolean.TRUE.equals(input.reviewConfirmed())))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Confirme a revisão do produto, condições e link quando aplicável");
        if (!("EXPIRED".equals(old.get("status")) || ("PENDING".equals(old.get("status")) && Boolean.TRUE.equals(old.get("due")))))
            throw new ResponseStatusException(HttpStatus.CONFLICT,"Somente uma aprovação expirada pode ser renovada");
        var projects=db.queryForList("SELECT status,version FROM content_project WHERE id=? FOR UPDATE",id);
        if (projects.isEmpty() || !("WAITING_"+kind+"_APPROVAL").equals(projects.getFirst().get("status")) ||
            !old.get("project_version").equals(projects.getFirst().get("version")))
            throw new ResponseStatusException(HttpStatus.CONFLICT,"Etapa ou versão do projeto mudou");
        if (Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM approval_request WHERE project_id=? AND status='PENDING' AND id<>?)",Boolean.class,id,approvalId)))
            throw new ResponseStatusException(HttpStatus.CONFLICT,"Projeto já tem aprovação pendente");
        if ("PENDING".equals(old.get("status"))) {
            db.update("UPDATE approval_request SET status='EXPIRED' WHERE id=?",approvalId);
            db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,?)",id,kind+"_APPROVAL_EXPIRED");
        }
        UUID next=UUID.randomUUID();
        db.update("INSERT INTO approval_request(id,project_id,project_version,status,expires_at,kind,renewed_from) VALUES(?,?,?,'PENDING',now()+interval '10 hours',?,?)",next,id,old.get("project_version"),kind,approvalId);
        db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_APPROVAL',?,jsonb_build_object('approval_id',?::text,'project_id',?::text))",UUID.randomUUID(),"approval:"+next,next,id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,?)",id,kind+"_APPROVAL_RENEWED");
        return Map.of("projectId",id,"approvalId",next,"replayed",false,"notification","QUEUED_NOT_DELIVERED");
    }

    @PostMapping("/{id}/topic-approval") @ResponseStatus(HttpStatus.CREATED) @Transactional
    Map<String,Object> requestApproval(@PathVariable UUID id) {
        UUID approvalId = abrirAprovacaoTema(db, id);
        return Map.of("approvalId",approvalId,"projectId",id,"status","PENDING","notification","QUEUED_NOT_DELIVERED");
    }

    /** Rascunho vira "aguardando aprovação do tema" e o pedido segue para o WhatsApp. Também usado pelos comandos de WhatsApp (marco 092). */
    static UUID abrirAprovacaoTema(JdbcTemplate db, UUID id) {
        int changed = db.update("UPDATE content_project SET status='WAITING_TOPIC_APPROVAL',updated_at=now() WHERE id=? AND status='DRAFT'",id);
        if (changed != 1) throw new ResponseStatusException(HttpStatus.CONFLICT,"Projeto não está em rascunho");
        int version = db.queryForObject("SELECT version FROM content_project WHERE id=?",Integer.class,id);
        UUID approvalId = UUID.randomUUID();
        db.update("INSERT INTO approval_request(id,project_id,project_version,status,expires_at) VALUES(?,?,?,'PENDING',now() + interval '10 hours')",approvalId,id,version);
        db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_APPROVAL',?,jsonb_build_object('approval_id',?::text,'project_id',?::text))", UUID.randomUUID(),"approval:"+approvalId,approvalId,id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'TOPIC_APPROVAL_REQUESTED')",id);
        return approvalId;
    }
}
