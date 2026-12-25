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
    static final int MAX_SCENE_ATTEMPTS=2;
    static final int MAX_PREVIEW_BYTES=14_000_000;
    @GetMapping("/production-packages")
    Map<String,Object> list(@RequestParam(defaultValue="APPROVED") String status,@RequestParam(defaultValue="1") int limit) {
        require(limit>=1 && limit<=100);
        // APPROVED: pronto para o worker audiovisual. NEEDS_SCENE: aprovado, mas a cena ainda precisa ser escrita pelo Claude.
        return switch(status) {
            case "APPROVED" -> Map.of("items",db.queryForList("SELECT k.id,k.version,'APPROVED' AS status"+FROM_APPROVED+AVAILABLE+SCENE_READY+" ORDER BY a.decided_at,k.id LIMIT ?",limit));
            // Só o que o gateway de cena ainda deve tentar: pacotes com 2 falhas esperam reabertura manual (scene-retry).
            case "NEEDS_SCENE" -> Map.of("items",db.queryForList("SELECT k.id,k.version,k.project_id AS \"projectId\",'NEEDS_SCENE' AS status,k.package #>> '{visual,cena}' AS scene,k.scene_attempts AS \"sceneAttempts\""+FROM_APPROVED+" AND k.state='AVAILABLE' AND k.scene_status='NEEDS_SCENE' AND k.scene_attempts<"+MAX_SCENE_ATTEMPTS+" ORDER BY a.decided_at,k.id LIMIT ?",limit));
            // DELIVERY: vídeo aprovado pelo operador cujo arquivo final o worker ainda não enviou para entrega.
            case "DELIVERY" -> Map.of("items",db.queryForList("""
                SELECT k.id,k.version,'DELIVERY' AS status FROM production_package k JOIN content_project p ON p.id=k.project_id
                WHERE p.status='VIDEO_APPROVED' AND p.version=k.version AND k.state='PRODUCED'
                  AND NOT EXISTS(SELECT 1 FROM package_final f WHERE f.package_id=k.id)
                ORDER BY p.updated_at,k.id LIMIT ?""",limit));
            // KIT: vídeo aprovado e já entregue, ainda sem kit de publicação (textos e thumbs).
            case "KIT" -> Map.of("items",db.queryForList("""
                SELECT k.id,k.version,'KIT' AS status FROM production_package k JOIN content_project p ON p.id=k.project_id
                WHERE p.status='VIDEO_APPROVED' AND p.version=k.version AND k.state='PRODUCED'
                  AND EXISTS(SELECT 1 FROM package_final f WHERE f.package_id=k.id)
                  AND NOT EXISTS(SELECT 1 FROM publication_kit t WHERE t.package_id=k.id)
                ORDER BY p.updated_at,k.id LIMIT ?""",limit));
            // ARQUIVO: vídeo final entregue que ainda não foi guardado na conta do dono (nunca se o usuário já excluiu: a linha fica marcada).
            case "ARQUIVO" -> Map.of("items",db.queryForList("""
                SELECT k.id,k.version,'ARQUIVO' AS status FROM production_package k JOIN content_project p ON p.id=k.project_id
                WHERE p.status='VIDEO_APPROVED' AND p.version=k.version AND k.state='PRODUCED'
                  AND EXISTS(SELECT 1 FROM package_final f WHERE f.package_id=k.id)
                  AND NOT EXISTS(SELECT 1 FROM user_file u WHERE u.package_id=k.id AND u.tipo='VIDEO_FINAL')
                ORDER BY p.updated_at,k.id LIMIT ?""",limit));
            default -> throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"status deve ser APPROVED, NEEDS_SCENE, DELIVERY, KIT ou ARQUIVO");
        };
    }

    @GetMapping("/production-packages/{id}")
    Map<String,Object> get(@PathVariable UUID id) throws Exception {
        var rows=db.queryForList("""
            SELECT k.id,k.project_id,k.version,k.state,k.scene_status,k.scene_sha256,k.scene_ready_at,k.package::text AS package,
              a.id AS approval_id,
              CASE WHEN a.status='PENDING' AND a.expires_at<=clock_timestamp() THEN 'EXPIRED' ELSE a.status END AS approval_status,
              a.decided_at, p.status AS project_status, p.version AS project_version,
              k.scene_attempts,k.scene_last_error,v.sha256 AS preview_sha256,v.bytes AS preview_bytes,
              va.id AS video_approval_id,
              CASE WHEN va.status='PENDING' AND va.expires_at<=clock_timestamp() THEN 'EXPIRED' ELSE va.status END AS video_approval_status,
              va.decided_at AS video_decided_at,
              f.sha256 AS final_sha256,f.bytes AS final_bytes,f.content IS NOT NULL AS final_attached,f.local_path AS final_path,
              (SELECT j.status FROM job j WHERE j.dedupe_key='final:'||k.id::text) AS delivery_status
            FROM production_package k JOIN approval_request a ON a.id=k.approval_id JOIN content_project p ON p.id=k.project_id
            LEFT JOIN package_preview v ON v.package_id=k.id
            LEFT JOIN package_final f ON f.package_id=k.id
            LEFT JOIN LATERAL (SELECT * FROM approval_request x WHERE x.project_id=k.project_id AND x.project_version=k.version AND x.kind='VIDEO'
              ORDER BY x.created_at DESC LIMIT 1) va ON true
            WHERE k.id=?""",id);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var row=rows.getFirst(); var out=new LinkedHashMap<String,Object>();
        out.put("id",id); out.put("projectId",row.get("project_id")); out.put("version",row.get("version"));
        out.put("state",row.get("state")); out.put("sceneStatus",row.get("scene_status"));
        out.put("sceneSha256",row.get("scene_sha256")); out.put("sceneReadyAt",row.get("scene_ready_at"));
        out.put("approvalId",row.get("approval_id")); out.put("approvalStatus",row.get("approval_status"));
        out.put("decidedAt",row.get("decided_at"));
        out.put("current",row.get("project_version").equals(row.get("version")));
        out.put("projectStatus",row.get("project_status"));
        out.put("sceneAttempts",row.get("scene_attempts")); out.put("sceneLastError",row.get("scene_last_error"));
        out.put("previewSha256",row.get("preview_sha256")); out.put("previewBytes",row.get("preview_bytes"));
        out.put("videoApprovalId",row.get("video_approval_id")); out.put("videoApprovalStatus",row.get("video_approval_status"));
        out.put("videoDecidedAt",row.get("video_decided_at"));
        out.put("finalSha256",row.get("final_sha256")); out.put("finalBytes",row.get("final_bytes"));
        out.put("finalAttached",row.get("final_attached")); out.put("finalPath",row.get("final_path"));
        out.put("deliveryStatus",row.get("delivery_status"));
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

    record SceneFailure(@NotBlank @Pattern(regexp="[A-Z][A-Z0-9_]{2,59}") String code,@Size(max=2000) String message) {}
    /** O gateway de cena registra uma tentativa que não produziu cena válida; na última, avisa o operador. */
    @PostMapping("/production-packages/{id}/scene-failure")
    Map<String,Object> sceneFailure(@PathVariable UUID id,@Valid @RequestBody SceneFailure request) {
        lock(id);
        var row=db.queryForMap("SELECT project_id,scene_status,state,scene_attempts FROM production_package WHERE id=?",id);
        if(!"NEEDS_SCENE".equals(row.get("scene_status")) || !"AVAILABLE".equals(row.get("state")) || (Integer)row.get("scene_attempts")>=MAX_SCENE_ATTEMPTS) throw conflict();
        String message=request.message()==null?"":request.message();
        int attempts=db.queryForObject("UPDATE production_package SET scene_attempts=scene_attempts+1,scene_last_error=? WHERE id=? RETURNING scene_attempts",Integer.class,request.code()+": "+message,id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'SCENE_FAILED')",row.get("project_id"));
        boolean last=attempts>=MAX_SCENE_ATTEMPTS;
        if(last) alert(db,"scene-failed:"+id+":"+attempts,(UUID)row.get("project_id"),
            "⚠️ Arara: a cena do pacote "+id.toString().substring(0,8)+" falhou "+attempts+" vezes ("+request.code()+"). O vídeo não sai até a cena ser reaberta (scene-retry) ou escrita à mão.");
        return Map.of("id",id,"sceneAttempts",attempts,"final",last);
    }
    /**
     * Reabre o pacote para o gateway: depois de 2 falhas de cena, ou depois de uma produção reprovada
     * (PRODUCTION_FAILED), quando a cena volta a NEEDS_SCENE com o motivo da reprovação para o Claude corrigir.
     * O roteiro aprovado continua o mesmo; vale só enquanto a aprovação do roteiro estiver no prazo.
     */
    @PostMapping("/production-packages/{id}/scene-retry")
    Map<String,Object> sceneRetry(@PathVariable UUID id) {
        lock(id);
        var row=db.queryForMap("SELECT project_id,scene_status,state,(SELECT string_agg(coalesce(e->>'codigo','?')||': '||left(coalesce(e->>'mensagem',''),900),' | ') FROM jsonb_array_elements(coalesce(result->'erros','[]'::jsonb)) e) AS erros FROM production_package WHERE id=?",id);
        if("NEEDS_SCENE".equals(row.get("scene_status")) && "AVAILABLE".equals(row.get("state"))) {
            db.update("UPDATE production_package SET scene_attempts=0 WHERE id=?",id);
            db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'SCENE_RETRY')",row.get("project_id"));
            return Map.of("id",id,"sceneAttempts",0,"sceneStatus","NEEDS_SCENE");
        }
        if(!"PRODUCTION_FAILED".equals(row.get("state")) || db.queryForList("SELECT k.id"+FROM_APPROVED+" AND k.id=?",id).isEmpty()) throw conflict();
        String motivo="PRODUCAO_REPROVADA: "+String.valueOf(row.get("erros"));
        db.update("""
            UPDATE production_package SET state='AVAILABLE',scene_status='NEEDS_SCENE',scene_sha256=NULL,scene_ready_at=NULL,
              scene_attempts=0,scene_last_error=?,lease_id=NULL,lease_until=NULL,worker_id=NULL,claim_key=NULL,result_key=NULL WHERE id=?""",
            motivo.substring(0,Math.min(2000,motivo.length())),id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'SCENE_REOPENED')",row.get("project_id"));
        return Map.of("id",id,"sceneAttempts",0,"sceneStatus","NEEDS_SCENE");
    }
    /** Aviso de texto ao operador pelo Pombo, enfileirado na mesma transação (outbox). */
    static int alert(JdbcTemplate db,String dedupe,UUID project,String text) { return alert(db,dedupe,project,text,false); }
    /** `painel`: andamento sem urgência, vai para o painel que se atualiza sozinho; o resto (falha, pedido) é mensagem própria. */
    static int alert(JdbcTemplate db,String dedupe,UUID project,String text,boolean painel) {
        return db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_ALERT',?,jsonb_build_object('project_id',?::text,'text',?::text,'painel',?::text)) ON CONFLICT (dedupe_key) DO NOTHING",UUID.randomUUID(),dedupe,project,text,Boolean.toString(painel));
    }

    /** Mensagens de progresso por pacote e versão (barra no WhatsApp): acima disso, ignora em silêncio. */
    static final int PROGRESS_LIMIT=12;
    static String progressKey(UUID id,int version,String stage,int band) {
        return "progresso:"+id+":"+version+":"+stage+":"+band;
    }
    record Progress(@NotBlank @Pattern(regexp="[a-z_]{2,30}") String etapa,@Min(0) @Max(100) int pct,
                    @Min(0) @Max(4) int faixa,@NotBlank @Size(max=400) String texto,Boolean silencioso) {}
    /** Progresso da cena (gateway) e da esteira (worker): vira NOTIFY_ALERT, uma vez por etapa e faixa, até
     *  PROGRESS_LIMIT por versão. Só para pacote corrente com roteiro aprovado; nunca muda estado. */
    @PostMapping("/production-packages/{id}/progress")
    Map<String,Object> progress(@PathVariable UUID id,@Valid @RequestBody Progress request) {
        var rows=db.queryForList("""
            SELECT k.project_id,k.version FROM production_package k JOIN content_project p ON p.id=k.project_id
            WHERE k.id=? AND p.version=k.version AND p.status='SCRIPT_APPROVED'
              AND k.state IN ('AVAILABLE','IN_PRODUCTION')""",id);
        if(rows.isEmpty()) return Map.of("enviado",false,"motivo","fora_de_producao");
        var row=rows.getFirst();
        int version=((Number)row.get("version")).intValue();
        // O painel sempre vê o último progresso, mesmo quando o WhatsApp já atingiu o limite.
        db.update("""
            INSERT INTO production_progress(package_id,version,etapa,pct,texto) VALUES(?,?,?,?,?)
            ON CONFLICT (package_id) DO UPDATE SET version=EXCLUDED.version,etapa=EXCLUDED.etapa,pct=EXCLUDED.pct,
              texto=EXCLUDED.texto,updated_at=now()""",id,version,request.etapa(),request.pct(),request.texto());
        // Atualização só para o painel (batimento): não vira aviso no WhatsApp nem gasta o limite.
        if(Boolean.TRUE.equals(request.silencioso())) return Map.of("enviado",false,"motivo","painel");
        String prefix="progresso:"+id+":"+version+":";
        Integer sent=db.queryForObject("SELECT count(*) FROM job WHERE kind='NOTIFY_ALERT' AND starts_with(dedupe_key,?)",Integer.class,prefix);
        if(sent!=null && sent>=PROGRESS_LIMIT) return Map.of("enviado",false,"motivo","limite");
        int n=alert(db,progressKey(id,version,request.etapa(),request.faixa()),(UUID)row.get("project_id"),request.texto(),true);
        return Map.of("enviado",n>0);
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
        require(Set.of("0.1","0.2","0.3").contains(body.path("versao_contrato").asText()));
        require(body.path("etapas").isArray() && body.path("erros").isArray() && body.path("artefatos").isObject());
        for(var asset:body.path("artefatos")) require(asset.path("sha256").asText().matches("[a-fA-F0-9]{64}") && !asset.path("caminho").asText().isBlank() && !asset.path("tipo").asText().isBlank() && (!asset.has("bytes") || (asset.path("bytes").isIntegralNumber() && asset.path("bytes").asLong()>=0)));
        String next=switch(body.path("status").asText()){
            case "concluido" -> "PRODUCED"; case "parcial" -> "PRODUCED_PARTIAL"; case "falhou" -> "PRODUCTION_FAILED";
            default -> throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        };
        db.update("UPDATE production_package SET state=?,result_key=?,result=?::jsonb,lease_until=NULL WHERE id=?",next,key,data,id);
        if(!"PRODUCED".equals(next)) {
            UUID project=db.queryForObject("SELECT project_id FROM production_package WHERE id=?",UUID.class,id);
            var codes=new ArrayList<String>();
            for(var e:body.path("erros")) if(codes.size()<3) codes.add(e.path("codigo").asText("?"));
            db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,?)",project,next);
            alert(db,"production:"+id+":"+key,project,"⚠️ Arara: a produção do pacote "+id.toString().substring(0,8)+" terminou como "+next+
                (codes.isEmpty()?".":" ("+String.join(", ",codes)+").")+" Para o Claude refazer a cena com esse motivo: POST /production-packages/"+id+"/scene-retry.");
        }
        return Map.of("id",id,"status",next);
    }

    /**
     * O worker envia a prévia reduzida do vídeo concluído. Na mesma transação: guarda a prévia, abre o pedido VIDEO
     * e enfileira a notificação com o mp4. Repetir o mesmo arquivo devolve o mesmo pedido.
     */
    /** Cópia da prévia com marca d'água para a página pública (a esteira gera; só vale para um pacote que já tem prévia). */
    @PutMapping(value="/production-packages/{id}/preview-marca",consumes="video/mp4")
    Map<String,Object> previewMarca(@PathVariable UUID id,@RequestBody byte[] content) throws Exception {
        require(content.length>0 && content.length<=MAX_PREVIEW_BYTES);
        require(db.queryForObject("SELECT EXISTS(SELECT 1 FROM package_preview WHERE package_id=?)",Boolean.class,id));
        String sha=java.util.HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(content));
        int n=db.update("INSERT INTO package_preview_marca(package_id,sha256,bytes,content) VALUES(?,?,?,?) ON CONFLICT (package_id) DO NOTHING",id,sha,content.length,content);
        return Map.of("id",id,"sha256",sha,"replayed",n==0);
    }

    @PutMapping(value="/production-packages/{id}/preview",consumes="video/mp4")
    Map<String,Object> preview(@PathVariable UUID id,@RequestBody byte[] content) throws Exception {
        require(content.length>0 && content.length<=MAX_PREVIEW_BYTES);
        String state=lock(id);
        String sha=java.util.HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(content));
        var row=db.queryForMap("SELECT project_id,version,result #>> '{artefatos,previa,sha256}' AS expected FROM production_package WHERE id=?",id);
        UUID project=(UUID)row.get("project_id"); int version=(Integer)row.get("version");
        var stored=db.queryForList("SELECT sha256 FROM package_preview WHERE package_id=?",String.class,id);
        if(!stored.isEmpty()) {
            if(!stored.getFirst().equals(sha)) throw conflict();
            UUID approval=db.queryForObject("SELECT id FROM approval_request WHERE project_id=? AND project_version=? AND kind='VIDEO' ORDER BY created_at LIMIT 1",UUID.class,project,version);
            return Map.of("id",id,"approvalId",approval,"previewSha256",sha,"replayed",true);
        }
        if(!"PRODUCED".equals(state)) throw conflict();
        require(sha.equalsIgnoreCase(String.valueOf(row.get("expected"))));
        var projects=db.queryForList("SELECT status,version FROM content_project WHERE id=? FOR UPDATE",project);
        if(!"SCRIPT_APPROVED".equals(projects.getFirst().get("status")) || !Integer.valueOf(version).equals(projects.getFirst().get("version"))) throw conflict();
        if(db.queryForObject("SELECT EXISTS(SELECT 1 FROM approval_request WHERE project_id=? AND status='PENDING')",Boolean.class,project)) throw conflict();
        UUID approval=UUID.randomUUID();
        db.update("INSERT INTO package_preview(package_id,sha256,bytes,content) VALUES(?,?,?,?)",id,sha,content.length,content);
        db.update("INSERT INTO approval_request(id,project_id,project_version,status,expires_at,kind) VALUES(?,?,?,'PENDING',now()+interval '10 hours','VIDEO')",approval,project,version);
        db.update("UPDATE content_project SET status='WAITING_VIDEO_APPROVAL',updated_at=now() WHERE id=?",project);
        db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_APPROVAL',?,jsonb_build_object('approval_id',?::text,'project_id',?::text))",UUID.randomUUID(),"approval:"+approval,approval,project);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'VIDEO_APPROVAL_REQUESTED')",project);
        return Map.of("id",id,"approvalId",approval,"previewSha256",sha,"replayed",false,"status","WAITING_VIDEO_APPROVAL");
    }

    /**
     * Entrega do vídeo final aprovado: o worker envia o arquivo (mesmo SHA-256 do artefato "video" do resultado)
     * e a API enfileira o envio pelo Pombo. Repetir o mesmo arquivo é seguro; outro arquivo é conflito.
     */
    @PutMapping(value="/production-packages/{id}/final",consumes="video/mp4")
    Map<String,Object> finalVideo(@PathVariable UUID id,@RequestParam @Size(max=1000) String path,@RequestBody byte[] content) throws Exception {
        require(content.length>0 && content.length<=MAX_PREVIEW_BYTES);
        String sha=java.util.HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(content));
        return deliver(id,sha,content.length,content,path);
    }
    record FinalLocal(@NotBlank @Size(max=1000) String path,@NotBlank @Pattern(regexp="[a-f0-9]{64}") String sha256,@Min(1) long bytes) {}
    /** Vídeo final grande demais para o WhatsApp: o operador recebe só o aviso com o caminho do arquivo. */
    @PostMapping("/production-packages/{id}/final-local")
    Map<String,Object> finalLocal(@PathVariable UUID id,@Valid @RequestBody FinalLocal request) {
        return deliver(id,request.sha256(),request.bytes(),null,request.path());
    }
    private Map<String,Object> deliver(UUID id,String sha,long bytes,byte[] content,String path) {
        require(path!=null && !path.isBlank() && path.length()<=1000);
        String state=lock(id);
        var stored=db.queryForList("SELECT sha256 FROM package_final WHERE package_id=?",String.class,id);
        if(!stored.isEmpty()) {
            if(!stored.getFirst().equals(sha)) throw conflict();
            return Map.of("id",id,"finalSha256",sha,"replayed",true,"attached",content!=null);
        }
        var row=db.queryForMap("SELECT k.project_id,k.version,k.result #>> '{artefatos,video,sha256}' AS expected,p.status,p.version AS pv FROM production_package k JOIN content_project p ON p.id=k.project_id WHERE k.id=?",id);
        if(!"PRODUCED".equals(state) || !"VIDEO_APPROVED".equals(row.get("status")) || !row.get("version").equals(row.get("pv"))) throw conflict();
        require(sha.equalsIgnoreCase(String.valueOf(row.get("expected"))));
        UUID project=(UUID)row.get("project_id");
        db.update("INSERT INTO package_final(package_id,sha256,bytes,content,local_path) VALUES(?,?,?,?,?)",id,sha,bytes,content,path);
        db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_FINAL',?,jsonb_build_object('package_id',?::text,'project_id',?::text))",UUID.randomUUID(),"final:"+id,id,project);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'VIDEO_DELIVERY_QUEUED')",project);
        return Map.of("id",id,"finalSha256",sha,"replayed",false,"attached",content!=null);
    }
}
