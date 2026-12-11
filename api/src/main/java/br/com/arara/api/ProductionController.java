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
    private final ScriptSubmission scripts;
    ProductionController(JdbcTemplate db, ObjectMapper json, ScriptSubmission scripts) { this.db=db; this.json=json; this.scripts=scripts; }

    private static ResponseStatusException conflict() { return ScriptSubmission.conflict(); }
    private static void require(boolean condition) { ScriptSubmission.require(condition); }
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
        // Envio manual: quem envia já traz a cena pronta em experimentos/.
        return scripts.submit(project,body,false);
    }

    private static final String FROM_APPROVED="""
         FROM production_package k JOIN approval_request a ON a.id=k.approval_id
         JOIN content_project p ON p.id=k.project_id
         WHERE a.status='APPROVED' AND p.status='SCRIPT_APPROVED' AND p.version=k.version
         AND a.decided_at+interval '10 hours'>clock_timestamp()
        """;
    private static final String SCENE_READY=" AND k.scene_status='READY'";
    private static final String AVAILABLE=" AND (k.state='AVAILABLE' OR (k.state='IN_PRODUCTION' AND k.lease_until<=clock_timestamp()))";
    @GetMapping("/production-packages")
    Map<String,Object> list(@RequestParam(defaultValue="APPROVED") String status,@RequestParam(defaultValue="1") int limit) {
        require(limit>=1 && limit<=100);
        // APPROVED: pronto para o worker audiovisual. NEEDS_SCENE: aprovado, mas a cena ainda precisa ser escrita pelo Claude.
        return switch(status) {
            case "APPROVED" -> Map.of("items",db.queryForList("SELECT k.id,k.version,'APPROVED' AS status"+FROM_APPROVED+AVAILABLE+SCENE_READY+" ORDER BY a.decided_at,k.id LIMIT ?",limit));
            case "NEEDS_SCENE" -> Map.of("items",db.queryForList("SELECT k.id,k.version,k.project_id AS \"projectId\",'NEEDS_SCENE' AS status,k.package #>> '{visual,cena}' AS scene"+FROM_APPROVED+" AND k.state='AVAILABLE' AND k.scene_status='NEEDS_SCENE' ORDER BY a.decided_at,k.id LIMIT ?",limit));
            default -> throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"status deve ser APPROVED ou NEEDS_SCENE");
        };
    }

    @GetMapping("/production-packages/{id}")
    Map<String,Object> get(@PathVariable UUID id) throws Exception {
        var rows=db.queryForList("""
            SELECT k.id,k.project_id,k.version,k.state,k.scene_status,k.scene_sha256,k.scene_ready_at,k.package::text AS package,
              a.id AS approval_id,
              CASE WHEN a.status='PENDING' AND a.expires_at<=clock_timestamp() THEN 'EXPIRED' ELSE a.status END AS approval_status,
              a.decided_at, p.status AS project_status, p.version AS project_version
            FROM production_package k JOIN approval_request a ON a.id=k.approval_id JOIN content_project p ON p.id=k.project_id
            WHERE k.id=?""",id);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var row=rows.getFirst(); var out=new LinkedHashMap<String,Object>();
        out.put("id",id); out.put("projectId",row.get("project_id")); out.put("version",row.get("version"));
        out.put("state",row.get("state")); out.put("sceneStatus",row.get("scene_status"));
        out.put("sceneSha256",row.get("scene_sha256")); out.put("sceneReadyAt",row.get("scene_ready_at"));
        out.put("approvalId",row.get("approval_id")); out.put("approvalStatus",row.get("approval_status"));
        out.put("decidedAt",row.get("decided_at"));
        out.put("current",row.get("project_version").equals(row.get("version")));
        out.put("package",json.readTree((String)row.get("package")));
        return out;
    }

    record Scene(@NotBlank @Size(max=500) String path,@NotBlank @Pattern(regexp="[a-f0-9]{64}") String sha256) {}
    /** O Claude escreveu e conferiu a cena: grava o hash e libera o pacote para o worker audiovisual. */
    @PostMapping("/production-packages/{id}/scene")
    Map<String,Object> sceneReady(@PathVariable UUID id,@Valid @RequestBody Scene request) {
        lock(id);
        var row=db.queryForMap("SELECT project_id,scene_status,scene_sha256,package #>> '{visual,cena}' AS scene FROM production_package WHERE id=?",id);
        require(request.path().equals(row.get("scene")));
        if("READY".equals(row.get("scene_status"))) {
            if(row.get("scene_sha256")==null || !request.sha256().equals(row.get("scene_sha256"))) throw conflict();
            return Map.of("id",id,"sceneStatus","READY","replayed",true);
        }
        db.update("UPDATE production_package SET scene_status='READY',scene_sha256=?,scene_ready_at=now() WHERE id=?",request.sha256(),id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'SCENE_READY')",row.get("project_id"));
        return Map.of("id",id,"sceneStatus","READY","replayed",false);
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
            if(db.queryForList("SELECT k.id"+FROM_APPROVED+AVAILABLE+SCENE_READY+" AND k.id=?",id).isEmpty()) throw conflict();
            db.update("UPDATE production_package SET state='IN_PRODUCTION',lease_id=?,lease_until=clock_timestamp()+make_interval(secs=>?),worker_id=?,lease_seconds=?,claim_key=? WHERE id=?",UUID.randomUUID(),request.leaseSeconds(),request.workerId(),request.leaseSeconds(),key,id);
        } else if(!request.workerId().equals(replay.getFirst().get("worker_id")) || !Integer.valueOf(request.leaseSeconds()).equals(replay.getFirst().get("lease_seconds"))) throw conflict();
        var row=db.queryForMap("""
            SELECT k.version,k.lease_id,k.lease_until,k.package::text,k.scene_sha256,a.id,a.decided_by,a.decided_at
            FROM production_package k JOIN approval_request a ON a.id=k.approval_id WHERE k.id=?
            """,id);
        ObjectNode body=(ObjectNode)json.readTree((String)row.get("package"));
        if(row.get("scene_sha256")!=null && body.path("visual").isObject())
            ((ObjectNode)body.path("visual")).put("cena_sha256",(String)row.get("scene_sha256"));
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
