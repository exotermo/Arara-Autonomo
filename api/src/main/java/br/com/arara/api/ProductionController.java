package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.util.*;

@RestController
@RequestMapping("/api/v1")
@Transactional
class ProductionController {
    private final JdbcTemplate db;
    private final ObjectMapper json;
    ProductionController(JdbcTemplate db, ObjectMapper json) { this.db=db; this.json=json; }

    private static ResponseStatusException conflict() {
        return new ResponseStatusException(HttpStatus.CONFLICT,"Versão ou reserva indisponível");
    }
    private static void require(boolean condition) {
        if (!condition) throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Dados incompatíveis com o contrato");
    }
    static boolean experimentPath(String path) {
        return path.matches("experimentos/[^\\\\:\\p{Cntrl}]+") &&
            Arrays.stream(path.split("/",-1)).noneMatch(s -> s.isBlank() || s.equals(".") || s.equals(".."));
    }
    static void validateContent(ObjectNode body) {
        JsonNode narration=body.path("narracao");
        String engine=narration.path("motor").asText("kokoro");
        require(engine.equals("kokoro") || (engine.equals("arquivo") && narration.path("arquivo").isTextual()));
        String voice=narration.toString().toLowerCase(Locale.ROOT);
        require(!voice.contains("microsoft") && !voice.contains("azure"));
        JsonNode product=body.path("produto");
        require(!product.hasNonNull("link") && !product.hasNonNull("preco") && !product.hasNonNull("preço"));
        for(JsonNode claim:product.path("afirmacoes")) {
            JsonNode sources=claim.path("fontes");
            require(sources.isArray() && !sources.isEmpty());
            for(JsonNode source:sources) require(source.isTextual() && !source.textValue().isBlank());
        }
        JsonNode script=body.at("/roteiro/texto_narracao");
        require(script.isTextual() && !script.textValue().toLowerCase(Locale.ROOT).contains("http"));
    }

    @PostMapping("/projects/{project}/script-approval")
    @ResponseStatus(HttpStatus.CREATED)
    Map<String,Object> submit(@PathVariable UUID project,@RequestBody ObjectNode body) {
        validateContent(body);
        String text=body.at("/roteiro/texto_narracao").asText("");
        String scene=body.at("/visual/cena").asText("");
        require(Set.of("0.1","0.2").contains(body.path("versao_contrato").asText()) && !text.isBlank() &&
            text.length()<=1400 && experimentPath(scene) && scene.endsWith(".py"));
        JsonNode audio=body.at("/narracao/arquivo");
        require(audio.isMissingNode() || audio.isNull() || experimentPath(audio.asText()));
        // Lock the project before assigning the next immutable revision.
        var states=db.queryForList("SELECT status FROM content_project WHERE id=? FOR UPDATE",String.class,project);
        if(states.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        if(!Set.of("LINK_APPROVED","SCRIPT_APPROVED","WAITING_SCRIPT_APPROVAL").contains(states.getFirst())) throw conflict();
        db.update("UPDATE approval_request SET status='EXPIRED' WHERE project_id=? AND kind='SCRIPT' AND status='PENDING' AND expires_at<=clock_timestamp()",project);
        if(db.queryForObject("SELECT EXISTS(SELECT 1 FROM approval_request WHERE project_id=? AND status='PENDING')",Boolean.class,project)) throw conflict();
        if(db.queryForObject("SELECT EXISTS(SELECT 1 FROM production_package WHERE project_id=? AND state='IN_PRODUCTION' AND lease_until>clock_timestamp())",Boolean.class,project)) throw conflict();
        int version=db.queryForObject("UPDATE content_project SET version=version+1,status='WAITING_SCRIPT_APPROVAL',updated_at=now() WHERE id=? RETURNING version",Integer.class,project);
        UUID id=UUID.randomUUID(), approval=UUID.randomUUID();
        body.put("id",id.toString()).put("versao",version).remove("aprovacao");
        db.update("INSERT INTO approval_request(id,project_id,project_version,status,expires_at,kind) VALUES(?,?,?,'PENDING',now()+interval '10 hours','SCRIPT')",approval,project,version);
        db.update("INSERT INTO production_package(id,project_id,version,approval_id,package) VALUES(?,?,?,?,?::jsonb)",id,project,version,approval,body.toString());
        db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_APPROVAL',?,jsonb_build_object('approval_id',?::text,'project_id',?::text))",UUID.randomUUID(),"approval:"+approval,approval,project);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'SCRIPT_APPROVAL_REQUESTED')",project);
        return Map.of("id",id,"version",version,"approvalId",approval,"status","WAITING_SCRIPT_APPROVAL");
    }

    private static final String FROM_APPROVED="""
         FROM production_package k JOIN approval_request a ON a.id=k.approval_id
         JOIN content_project p ON p.id=k.project_id
         WHERE a.status='APPROVED' AND p.status='SCRIPT_APPROVED' AND p.version=k.version
         AND a.decided_at+interval '10 hours'>clock_timestamp()
        """;
    private static final String AVAILABLE=" AND (k.state='AVAILABLE' OR (k.state='IN_PRODUCTION' AND k.lease_until<=clock_timestamp()))";
    @GetMapping("/production-packages")
    Map<String,Object> list(@RequestParam(defaultValue="APPROVED") String status,@RequestParam(defaultValue="1") int limit) {
        require(status.equals("APPROVED") && limit>=1 && limit<=100);
        return Map.of("items",db.queryForList("SELECT k.id,k.version,'APPROVED' AS status"+FROM_APPROVED+AVAILABLE+" ORDER BY a.decided_at,k.id LIMIT ?",limit));
    }

    record Claim(@NotBlank @Size(max=200) String workerId,@Min(1) @Max(14400) int leaseSeconds) {}
    private String lock(UUID id) {
        var states=db.queryForList("SELECT state FROM production_package WHERE id=? FOR UPDATE",String.class,id);
        if(states.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return states.getFirst();
    }
    private boolean current(UUID id,UUID lease) {
        return db.queryForObject("SELECT EXISTS(SELECT 1 FROM production_package WHERE id=? AND state='IN_PRODUCTION' AND lease_id=? AND lease_until>clock_timestamp())",Boolean.class,id,lease);
    }
    @PostMapping("/production-packages/{id}/claim")
    Map<String,Object> claim(@PathVariable UUID id,@Valid @RequestBody Claim request,@RequestHeader("Idempotency-Key") String key) throws Exception {
        require(!key.isBlank() && key.length()<=255);
        lock(id);
        var replay=db.queryForList("SELECT worker_id,lease_seconds FROM production_package WHERE id=? AND claim_key=? AND state='IN_PRODUCTION' AND lease_until>clock_timestamp()",id,key);
        if(replay.isEmpty()) {
            // Serialize with a newer script submission, then check the committed revision.
            db.queryForObject("SELECT id FROM content_project WHERE id=(SELECT project_id FROM production_package WHERE id=?) FOR UPDATE",UUID.class,id);
            if(db.queryForList("SELECT k.id"+FROM_APPROVED+AVAILABLE+" AND k.id=?",id).isEmpty()) throw conflict();
            db.update("UPDATE production_package SET state='IN_PRODUCTION',lease_id=?,lease_until=clock_timestamp()+make_interval(secs=>?),worker_id=?,lease_seconds=?,claim_key=? WHERE id=?",UUID.randomUUID(),request.leaseSeconds(),request.workerId(),request.leaseSeconds(),key,id);
        } else if(!request.workerId().equals(replay.getFirst().get("worker_id")) || !Integer.valueOf(request.leaseSeconds()).equals(replay.getFirst().get("lease_seconds"))) throw conflict();
        var row=db.queryForMap("""
            SELECT k.version,k.lease_id,k.lease_until,k.package::text,a.id,a.decided_by,a.decided_at
            FROM production_package k JOIN approval_request a ON a.id=k.approval_id WHERE k.id=?
            """,id);
        ObjectNode body=(ObjectNode)json.readTree((String)row.get("package"));
        body.putObject("aprovacao").put("id",row.get("id").toString()).put("aprovado_por",row.get("decided_by").toString()).put("em",instant(row.get("decided_at")));
        return Map.of("id",id,"version",row.get("version"),"package",body,"status","IN_PRODUCTION","leaseId",row.get("lease_id"),"leaseExpiresAt",instant(row.get("lease_until")));
    }
    private static String instant(Object timestamp) { return ((java.sql.Timestamp)timestamp).toInstant().toString(); }
    record Lease(@NotNull UUID leaseId) {}
    @PostMapping("/production-packages/{id}/heartbeat")
    Map<String,Object> heartbeat(@PathVariable UUID id,@Valid @RequestBody Lease request) {
        lock(id);
        if(!current(id,request.leaseId())) throw conflict();
        var time=db.queryForObject("UPDATE production_package SET lease_until=clock_timestamp()+make_interval(secs=>lease_seconds) WHERE id=? RETURNING lease_until",java.sql.Timestamp.class,id);
        return Map.of("leaseExpiresAt",instant(time));
    }
    record Result(@NotNull UUID leaseId,@NotNull ObjectNode result) {}
    @PostMapping("/production-packages/{id}/result")
    Map<String,Object> result(@PathVariable UUID id,@Valid @RequestBody Result request,@RequestHeader("Idempotency-Key") String key) {
        require(!key.isBlank() && key.length()<=255);
        String state=lock(id);
        var body=request.result();
        String data=body.toString();
        if(db.queryForObject("SELECT EXISTS(SELECT 1 FROM production_package WHERE id=? AND lease_id=? AND result_key=? AND result=?::jsonb)",Boolean.class,id,request.leaseId(),key,data)) return Map.of("id",id,"status",state);
        if(!current(id,request.leaseId())) throw conflict();
        require(id.toString().equals(body.path("pacote_id").asText()) && body.path("pacote_versao").isIntegralNumber() &&
            body.path("pacote_versao").asInt()==db.queryForObject("SELECT version FROM production_package WHERE id=?",Integer.class,id));
        require(Set.of("0.1","0.2").contains(body.path("versao_contrato").asText()));
        require(body.path("etapas").isArray() && body.path("erros").isArray() && body.path("artefatos").isObject());
        for(var asset:body.path("artefatos")) require(asset.path("sha256").asText().matches("[a-fA-F0-9]{64}") && !asset.path("caminho").asText().isBlank() && !asset.path("tipo").asText().isBlank() && (!asset.has("bytes") || (asset.path("bytes").isIntegralNumber() && asset.path("bytes").asLong()>=0)));
        String next=switch(body.path("status").asText()){
            case "concluido" -> "PRODUCED"; case "parcial" -> "PRODUCED_PARTIAL"; case "falhou" -> "PRODUCTION_FAILED";
            default -> throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        };
        db.update("UPDATE production_package SET state=?,result_key=?,result=?::jsonb,lease_until=NULL WHERE id=?",next,key,data,id);
        return Map.of("id",id,"status",next);
    }
}
