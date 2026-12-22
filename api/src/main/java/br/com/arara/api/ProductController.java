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
import java.util.Map;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/projects/{projectId}")
class ProductController {
    private final JdbcTemplate db;
    private final Afiliados afiliados;
    ProductController(JdbcTemplate db,Afiliados afiliados) { this.db=db; this.afiliados=afiliados; }
    record Candidate(@NotBlank @Size(max=300) String name,@NotBlank @Size(max=2048) String productUrl,
                     @Size(max=100) String priceText,@Size(max=150) String availabilityText,
                     @NotBlank @Size(max=2048) String sourceUrl) {}
    record Link(@NotBlank @Size(max=2048) String url, UUID candidateId, Integer projectVersion) {}
    static void validateUrl(String value) {
        try {
            var u=URI.create(value);
            if (!"https".equalsIgnoreCase(u.getScheme()) || u.getHost()==null || u.getUserInfo()!=null)
                throw new IllegalArgumentException();
        } catch (IllegalArgumentException e) { throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"URL deve ser HTTPS e sem credenciais"); }
    }
    @PostMapping("/candidate") @ResponseStatus(HttpStatus.CREATED) @Transactional
    Map<String,Object> candidate(@PathVariable UUID projectId,@Valid @RequestBody Candidate c) {
        validateUrl(c.productUrl());validateUrl(c.sourceUrl());
        advance(projectId,"TOPIC_APPROVED","WAITING_PRODUCT_APPROVAL");
        return insertCandidate(projectId,c);
    }

    @PostMapping("/candidate/replace/{approvalId}") @ResponseStatus(HttpStatus.CREATED) @Transactional
    Map<String,Object> replace(@PathVariable UUID projectId,@PathVariable UUID approvalId,@Valid @RequestBody Candidate c) {
        validateUrl(c.productUrl());
        validateUrl(c.sourceUrl());
        int changed=db.update("""
            UPDATE content_project p SET status='WAITING_PRODUCT_APPROVAL',version=version+1,updated_at=now()
            WHERE p.id=? AND p.status='PRODUCT_APPROVED'
              AND EXISTS (SELECT 1 FROM approval_request a WHERE a.id=? AND a.project_id=p.id
                          AND a.kind='PRODUCT' AND a.status='APPROVED' AND a.project_version=p.version)
              AND NOT EXISTS (SELECT 1 FROM affiliate_link l WHERE l.project_id=p.id)
            """,projectId,approvalId);
        if (changed!=1) throw new ResponseStatusException(HttpStatus.CONFLICT,"Produto ou etapa mudou");
        if (db.update("UPDATE product_candidate SET superseded_approval_id=? WHERE project_id=? AND superseded_approval_id IS NULL",approvalId,projectId)!=1)
            throw new ResponseStatusException(HttpStatus.CONFLICT,"Candidato atual não encontrado");
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PRODUCT_REPLACED')",projectId);
        return insertCandidate(projectId,c);
    }

    private Map<String,Object> insertCandidate(UUID projectId,Candidate c) {
        db.update("INSERT INTO product_candidate(id,project_id,name,product_url,price_text,availability_text,source_url) VALUES(?,?,?,?,?,?,?)",UUID.randomUUID(),projectId,c.name().trim(),c.productUrl(),c.priceText(),c.availabilityText(),c.sourceUrl());
        return enqueue(projectId,"PRODUCT");
    }
    @PostMapping("/affiliate-link") @ResponseStatus(HttpStatus.CREATED) @Transactional
    Map<String,Object> link(@PathVariable UUID projectId,@Valid @RequestBody Link link) {
        validateUrl(link.url());
        if (Afiliados.linkDeExemplo(link.url()))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"O link tem uma tag de exemplo (como SUATAG-20). Use o seu ID de afiliado de verdade ou cadastre-o em Integrações → Afiliados");
        if (link.candidateId()!=null || link.projectVersion()!=null) {
            if (link.candidateId()==null || link.projectVersion()==null)
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Informe candidato e versão juntos");
            int changed=db.update("""
                UPDATE content_project p SET status='WAITING_LINK_APPROVAL',updated_at=now()
                WHERE p.id=? AND p.status='PRODUCT_APPROVED' AND p.version=?
                  AND EXISTS(SELECT 1 FROM product_candidate c WHERE c.project_id=p.id AND c.id=?
                    AND c.superseded_approval_id IS NULL)
                """,projectId,link.projectVersion(),link.candidateId());
            if (changed!=1) throw new ResponseStatusException(HttpStatus.CONFLICT,"Produto ou versão mudou");
        } else {
            advance(projectId,"PRODUCT_APPROVED","WAITING_LINK_APPROVAL");
        }
        // marco 110: se o dono ligou o programa de afiliado da loja, o link vira o dele (a URL original fica guardada)
        UUID dono=db.queryForObject("SELECT owner_id FROM content_project WHERE id=?",UUID.class,projectId);
        var conv=afiliados.converter(dono,link.url());
        db.update("INSERT INTO affiliate_link(id,project_id,url,url_original,conversor) VALUES(?,?,?,?,?)",UUID.randomUUID(),projectId,
            conv==null?link.url():conv.url(),conv==null?null:link.url(),conv==null?null:conv.conversor());
        return enqueue(projectId,"LINK");
    }
    private void advance(UUID id,String before,String after) {
        if(db.update("UPDATE content_project SET status=?,updated_at=now() WHERE id=? AND status=?",after,id,before)!=1)
            throw new ResponseStatusException(HttpStatus.CONFLICT,"Etapa anterior ainda não aprovada");
    }
    private Map<String,Object> enqueue(UUID id,String kind) {
        int version=db.queryForObject("SELECT version FROM content_project WHERE id=?",Integer.class,id); UUID approvalId=UUID.randomUUID();
        db.update("INSERT INTO approval_request(id,project_id,project_version,status,expires_at,kind) VALUES(?,?,?,'PENDING',now()+interval '10 hours',?)",approvalId,id,version,kind);
        db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_APPROVAL',?,jsonb_build_object('approval_id',?::text,'project_id',?::text))",UUID.randomUUID(),"approval:"+approvalId,approvalId,id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,?)",id,kind+"_APPROVAL_REQUESTED");
        return Map.of("approvalId",approvalId,"projectId",id,"kind",kind,"status","PENDING","notification","QUEUED_NOT_DELIVERED");
    }
}
