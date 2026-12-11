package br.com.arara.api;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.OffsetDateTime;
import java.util.*;

@RestController
@RequestMapping("/api/v1")
class ResearchController {
    private final JdbcTemplate db; private final ObjectMapper mapper;
    ResearchController(JdbcTemplate db,ObjectMapper mapper){this.db=db;this.mapper=mapper;}
    record Evidence(@NotBlank @Size(max=40) String source,@NotBlank @Size(max=512) String url,
                    @NotBlank @Size(max=250) String title,@NotNull OffsetDateTime observedAt,
                    @Min(0) @Max(30) Integer windowDays, @PositiveOrZero Long viewsTotal, @Min(1) @Max(50) Integer rank, OffsetDateTime publishedAt) {}
    record Analysis(@NotBlank @Size(max=40) String model,@NotBlank @Size(max=20) String decision,
                    @NotBlank @Size(max=500) String justification,@NotEmpty @Size(max=10) List<@NotNull Integer> evidenceIds,
                    @NotBlank @Size(max=500) String cautions) {}
    record Submission(@NotBlank @Size(max=300) String topic,@NotNull OffsetDateTime observedAt,
                      @NotEmpty @Size(max=10) List<@Valid @NotNull Evidence> evidence,@Valid Analysis analysis) {}
    static void validateEvidence(Evidence e) {
        try {
            URI u=URI.create(e.url()); String host=u.getHost();
            boolean validYoutube="youtube_search".equals(e.source()) && ("www.youtube.com".equalsIgnoreCase(host)||"youtube.com".equalsIgnoreCase(host));
            boolean validTrends="google_trends_rss_snapshot".equals(e.source()) && "trends.google.com".equalsIgnoreCase(host);
            if (!"https".equalsIgnoreCase(u.getScheme()) || u.getUserInfo()!=null || u.getPort()!=-1 || !(validYoutube||validTrends) || e.title().chars().anyMatch(Character::isISOControl)) throw new IllegalArgumentException();
            if (validYoutube && (e.windowDays()==null || (e.windowDays()!=7 && e.windowDays()!=30))) throw new IllegalArgumentException();
            if (validTrends && e.windowDays()!=null) throw new IllegalArgumentException();
        } catch (IllegalArgumentException ex) { throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Evidência inválida ou fonte não suportada"); }
    }
    @PostMapping("/research-submissions") @ResponseStatus(HttpStatus.CREATED) @Transactional
    Map<String,Object> submit(@RequestHeader("Idempotency-Key") String key,@Valid @RequestBody Submission body) throws Exception {
        if (!key.matches("[A-Za-z0-9_-]{16,128}") || body.topic().chars().anyMatch(Character::isISOControl))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Chave ou tema inválido");
        body.evidence().forEach(ResearchController::validateEvidence);
        Analysis analysis=body.analysis();
        if (analysis!=null && (!"ceia-research/lumi-4b".equals(analysis.model()) ||
            !("REVISAR".equals(analysis.decision())||"DESCARTAR".equals(analysis.decision())) ||
            analysis.justification().chars().anyMatch(Character::isISOControl) || analysis.cautions().chars().anyMatch(Character::isISOControl) ||
            analysis.evidenceIds().stream().anyMatch(i->i<1||i>body.evidence().size()) ||
            new HashSet<>(analysis.evidenceIds()).size()!=analysis.evidenceIds().size()))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Análise inválida");
        String json=mapper.writeValueAsString(body.evidence());
        String digest=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(mapper.writeValueAsBytes(body)));
        db.queryForObject("SELECT pg_advisory_xact_lock(hashtextextended(?,0)) IS NULL",Boolean.class,key);
        var existing=db.queryForList("SELECT r.request_digest,r.project_id,a.id AS approval_id FROM research_submission r JOIN approval_request a ON a.project_id=r.project_id AND a.kind='TOPIC' WHERE r.idempotency_key=? ORDER BY a.created_at ASC,a.id ASC LIMIT 1",key);
        if (!existing.isEmpty()) {
            var row=existing.getFirst();
            if (!digest.equals(row.get("request_digest"))) throw new ResponseStatusException(HttpStatus.CONFLICT,"Chave já usada com conteúdo diferente");
            return Map.of("projectId",row.get("project_id"),"approvalId",row.get("approval_id"),"replayed",true);
        }
        UUID project=UUID.randomUUID(), approval=UUID.randomUUID();
        db.update("INSERT INTO content_project(id,topic,status) VALUES(?,?,'WAITING_TOPIC_APPROVAL')",project,body.topic().trim());
        db.update("INSERT INTO research_submission(idempotency_key,request_digest,project_id,observed_at,evidence,analysis) VALUES(?,?,?,?::timestamptz,?::jsonb,?::jsonb)",key,digest,project,body.observedAt().toString(),json,analysis==null ? null : mapper.writeValueAsString(analysis));
        db.update("INSERT INTO approval_request(id,project_id,project_version,status,expires_at,kind) VALUES(?,?,1,'PENDING',now()+interval '10 hours','TOPIC')",approval,project);
        db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_APPROVAL',?,jsonb_build_object('approval_id',?::text,'project_id',?::text))",UUID.randomUUID(),"approval:"+approval,approval,project);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'RESEARCH_SUBMITTED')",project);
        return Map.of("projectId",project,"approvalId",approval,"replayed",false,"notification","QUEUED_NOT_DELIVERED");
    }
    @GetMapping("/projects/{id}/research")
    Map<String,Object> research(@PathVariable UUID id) throws JsonProcessingException {
        var rows=db.queryForList("SELECT observed_at,evidence::text AS evidence,analysis::text AS analysis FROM research_submission WHERE project_id=?",id);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var row=rows.getFirst(); var result=new LinkedHashMap<String,Object>();
        result.put("projectId",id);result.put("observedAt",row.get("observed_at"));result.put("evidence",mapper.readTree((String)row.get("evidence")));
        if(row.get("analysis")!=null)result.put("analysis",mapper.readTree((String)row.get("analysis")));
        return result;
    }
}
