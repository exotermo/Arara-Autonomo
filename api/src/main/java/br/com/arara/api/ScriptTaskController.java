package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.regex.Pattern;

/**
 * Tarefa de geração de roteiro. A API orquestra (fila, lease, idempotência, base aprovada e auditoria); o worker
 * Python gera a proposta com o Lumi e a devolve aqui, onde ela segue pelo mesmo caminho do script-approval.
 * Nenhuma rota daqui aprova roteiro: a decisão continua sendo só o callback autorizado do Pombo.
 */
@RestController
@RequestMapping("/api/v1")
@Transactional
class ScriptTaskController {
    private static final Pattern DIGIT=Pattern.compile("\\p{Nd}");
    private static final Pattern MONEY=Pattern.compile("(?iu)r\\$|\\breais\\b|\\bcentavos?\\b");
    private static final Pattern ERROR_CODE=Pattern.compile("[A-Z][A-Z0-9_]{2,59}");
    private final JdbcTemplate db; private final ObjectMapper json; private final ScriptSubmission scripts;
    ScriptTaskController(JdbcTemplate db,ObjectMapper json,ScriptSubmission scripts) { this.db=db; this.json=json; this.scripts=scripts; }

    /** Projeto não está mais na base da tarefa: outra versão, outra etapa ou outro produto. */
    private static final String STALE="""
        (p.version<>t.project_version OR p.status NOT IN ('LINK_APPROVED','SCRIPT_APPROVED','WAITING_SCRIPT_APPROVAL')
         OR NOT EXISTS (SELECT 1 FROM product_candidate c WHERE c.id=t.candidate_id AND c.superseded_approval_id IS NULL))
        """;

    /**
     * Cria (ou devolve) a tarefa da versão atual. Usada pelo callback de LINK aprovado, na mesma transação da decisão,
     * e pelo operador para gerar de novo depois de um roteiro vencido. Devolve null quando o projeto não comporta tarefa.
     */
    static Map<String,Object> createFor(JdbcTemplate db,UUID project,String createdBy) {
        var rows=db.queryForList("SELECT status,version FROM content_project WHERE id=? FOR UPDATE",project);
        if(rows.isEmpty() || !ScriptSubmission.BASE_STATES.contains((String)rows.getFirst().get("status"))) return null;
        int version=(Integer)rows.getFirst().get("version");
        var existing=db.queryForList("SELECT id,status FROM script_task WHERE project_id=? AND project_version=?",project,version);
        if(!existing.isEmpty()) return Map.of("taskId",existing.getFirst().get("id"),"status",existing.getFirst().get("status"),"projectVersion",version,"replayed",true);
        if(db.queryForObject("SELECT EXISTS(SELECT 1 FROM approval_request WHERE project_id=? AND status='PENDING' AND expires_at>clock_timestamp())",Boolean.class,project)) return null;
        var candidate=db.queryForList("SELECT id FROM product_candidate WHERE project_id=? AND superseded_approval_id IS NULL",UUID.class,project);
        if(candidate.isEmpty()) return null;
        UUID id=UUID.randomUUID();
        db.update("INSERT INTO script_task(id,project_id,project_version,candidate_id,created_by) VALUES(?,?,?,?,?)",id,project,version,candidate.getFirst(),createdBy);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'SCRIPT_TASK_CREATED')",project);
        return Map.of("taskId",id,"status","PENDING","projectVersion",version,"replayed",false);
    }

    @PostMapping("/projects/{project}/script-tasks")
    ResponseEntity<Map<String,Object>> create(@PathVariable UUID project) {
        if(Boolean.FALSE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM content_project WHERE id=?)",Boolean.class,project)))
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var created=createFor(db,project,"api");
        if(created==null) throw new ResponseStatusException(HttpStatus.CONFLICT,"Projeto sem link aprovado, com decisão pendente ou sem produto atual");
        return ResponseEntity.status(Boolean.TRUE.equals(created.get("replayed"))?HttpStatus.OK:HttpStatus.CREATED).body(created);
    }

    record Redo(@Size(min=10,max=600) String briefing) {}

    /**
     * Operador pede um roteiro novo para um projeto que já chegou ao vídeo (aprovado ou rejeitado) ou cujo último
     * roteiro foi rejeitado: abre uma versão nova em LINK_APPROVED, mantendo tema, produto e link já aprovados, e cria
     * a tarefa de roteiro. O pacote e o vídeo da versão anterior ficam substituídos (as consultas de produção e
     * publicação exigem p.version=k.version). briefing (opcional): onde e como o produto é usado; vai ao Lumi.
     */
    @PostMapping("/projects/{project}/script-redo")
    ResponseEntity<Map<String,Object>> redo(@PathVariable UUID project, @Valid @RequestBody(required=false) Redo body) {
        var rows=db.queryForList("SELECT status,version FROM content_project WHERE id=? FOR UPDATE",project);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        String status=(String)rows.getFirst().get("status");
        // REJECTED só se a rejeição foi do roteiro da versão atual (tema, produto ou link rejeitados encerram o projeto)
        boolean roteiroRejeitado="REJECTED".equals(status) && Boolean.TRUE.equals(db.queryForObject(
            "SELECT EXISTS(SELECT 1 FROM approval_request a JOIN content_project p ON p.id=a.project_id WHERE a.project_id=? "
            +"AND a.kind='SCRIPT' AND a.status='REJECTED' AND a.project_version=p.version)",Boolean.class,project));
        if(!Set.of("VIDEO_APPROVED","VIDEO_REJECTED").contains(status) && !roteiroRejeitado)
            throw new ResponseStatusException(HttpStatus.CONFLICT,"Só refaz roteiro de projeto com vídeo aprovado ou rejeitado, ou com o roteiro rejeitado (estado atual: "+status+")");
        if(db.queryForObject("SELECT EXISTS(SELECT 1 FROM approval_request WHERE project_id=? AND status='PENDING' AND expires_at>clock_timestamp())",Boolean.class,project))
            throw new ResponseStatusException(HttpStatus.CONFLICT,"Há aprovação pendente no projeto");
        if(!db.queryForObject("SELECT EXISTS(SELECT 1 FROM product_candidate WHERE project_id=? AND superseded_approval_id IS NULL)",Boolean.class,project)
           || !db.queryForObject("SELECT EXISTS(SELECT 1 FROM affiliate_link WHERE project_id=?)",Boolean.class,project))
            throw new ResponseStatusException(HttpStatus.CONFLICT,"Projeto sem produto atual ou sem link");
        db.update("UPDATE content_project SET status='LINK_APPROVED',version=version+1,updated_at=now() WHERE id=?",project);
        if(body!=null && body.briefing()!=null)
            db.update("UPDATE content_project SET script_briefing=? WHERE id=?",body.briefing().strip(),project);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'SCRIPT_REDO_REQUESTED')",project);
        var created=createFor(db,project,"operator-redo");
        if(created==null) throw new ResponseStatusException(HttpStatus.CONFLICT,"Não foi possível criar a tarefa de roteiro");
        var out=new java.util.HashMap<String,Object>(created);
        out.put("previousStatus",status);
        out.put("previousVersion",rows.getFirst().get("version"));
        return ResponseEntity.status(HttpStatus.CREATED).body(out);
    }

    private static final String VIEW="""
        SELECT t.id,t.project_id,t.project_version,t.status AS stored_status,t.attempts,t.max_attempts,t.available_at,
          t.lease_until,t.worker_id,t.last_error_code,t.last_error,t.created_by,t.created_at,t.updated_at,
          t.package_id,k.version AS package_version,k.state AS package_state,k.scene_status,a.id AS approval_id,
          CASE
            WHEN t.status='SUBMITTED' THEN CASE
              WHEN a.status='PENDING' AND a.expires_at<=clock_timestamp() THEN 'SCRIPT_EXPIRED'
              WHEN a.status='PENDING' THEN 'WAITING_SCRIPT_APPROVAL'
              ELSE 'SCRIPT_'||a.status END
            WHEN t.status IN ('PENDING','GENERATING','FAILED') AND %s THEN 'SUPERSEDED'
            WHEN t.status='GENERATING' AND t.lease_until<=clock_timestamp() THEN 'PENDING'
            ELSE t.status END AS effective_status
        FROM script_task t JOIN content_project p ON p.id=t.project_id
        LEFT JOIN production_package k ON k.id=t.package_id LEFT JOIN approval_request a ON a.id=k.approval_id
        """.formatted(STALE);

    @GetMapping("/projects/{project}/script-tasks")
    Map<String,Object> list(@PathVariable UUID project) {
        if(Boolean.FALSE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM content_project WHERE id=?)",Boolean.class,project)))
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return Map.of("projectId",project,"tasks",db.queryForList(VIEW+" WHERE t.project_id=? ORDER BY t.created_at DESC LIMIT 50",project));
    }

    @GetMapping("/script-tasks/{id}")
    Map<String,Object> get(@PathVariable UUID id) {
        var rows=db.queryForList(VIEW+" WHERE t.id=?",id);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return rows.getFirst();
    }

    /** Marca como SUPERSEDED as tarefas abertas cuja base mudou e audita cada uma. */
    private void supersedeStale(UUID onlyTask) {
        var projects=db.queryForList("UPDATE script_task t SET status='SUPERSEDED',lease_id=NULL,lease_until=NULL,last_error_code='BASE_ALTERADA',updated_at=now() "+
            "FROM content_project p WHERE p.id=t.project_id AND t.status IN ('PENDING','GENERATING','FAILED') AND "+STALE+
            (onlyTask==null?"":" AND t.id=?")+" RETURNING t.project_id",UUID.class,onlyTask==null?new Object[0]:new Object[]{onlyTask});
        for(UUID project:projects) db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'SCRIPT_TASK_SUPERSEDED')",project);
    }

    record Claim(@NotBlank @Size(max=200) String workerId,@Min(60) @Max(3600) int leaseSeconds) {}
    @PostMapping("/script-tasks/claim")
    ResponseEntity<Map<String,Object>> claim(@Valid @RequestBody Claim request) {
        supersedeStale(null);
        var exhausted=db.queryForList("UPDATE script_task SET status='FAILED',lease_id=NULL,lease_until=NULL,last_error_code=coalesce(last_error_code,'LEASE_EXPIRADO'),updated_at=now() "+
            "WHERE status='GENERATING' AND lease_until<=clock_timestamp() AND attempts>=max_attempts RETURNING project_id",UUID.class);
        for(UUID project:exhausted) db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'SCRIPT_TASK_FAILED')",project);
        var rows=db.queryForList("""
            UPDATE script_task SET status='GENERATING',attempts=attempts+1,lease_id=?,worker_id=?,lease_seconds=?,
              lease_until=clock_timestamp()+make_interval(secs=>?),updated_at=now()
            WHERE id=(SELECT id FROM script_task WHERE (status='PENDING' AND available_at<=clock_timestamp())
                        OR (status='GENERATING' AND lease_until<=clock_timestamp())
                      ORDER BY available_at,created_at FOR UPDATE SKIP LOCKED LIMIT 1)
            RETURNING id,project_id,project_version,candidate_id,attempts,max_attempts,lease_id,lease_until
            """,UUID.randomUUID(),request.workerId(),request.leaseSeconds(),request.leaseSeconds());
        if(rows.isEmpty()) return ResponseEntity.noContent().build();
        var task=rows.getFirst(); UUID project=(UUID)task.get("project_id");
        var p=db.queryForMap("SELECT topic,script_briefing,brief->>'preset' AS preset FROM content_project WHERE id=?",project);
        var c=db.queryForMap("SELECT name,product_url,source_url FROM product_candidate WHERE id=?",task.get("candidate_id"));
        // Fontes numeradas: o modelo cita só os números; a API confere que cada URL citada veio daqui.
        List<Map<String,Object>> sources=new ArrayList<>();
        sources.add(source(1,"PRODUCT_PAGE",(String)c.get("product_url"),(String)c.get("name")));
        if(!Objects.equals(c.get("source_url"),c.get("product_url"))) sources.add(source(2,"PRODUCT_SOURCE",(String)c.get("source_url"),"Fonte do candidato"));
        for(var e:db.queryForList("SELECT e->>'source' AS kind,e->>'url' AS url,e->>'title' AS title FROM research_submission r, jsonb_array_elements(r.evidence) e WHERE r.project_id=? LIMIT 10",project))
            sources.add(source(sources.size()+1,"RESEARCH_"+((String)e.get("kind")).toUpperCase(Locale.ROOT),(String)e.get("url"),(String)e.get("title")));
        var context=new LinkedHashMap<String,Object>();
        context.put("topic",p.get("topic")); context.put("product",Map.of("name",c.get("name")));
        if(p.get("script_briefing")!=null) context.put("briefing",p.get("script_briefing"));
        // Preset de animação escolhido no painel (marco 057): vai ao pacote em visual.preset e o gateway de cena o aplica.
        if(p.get("preset")!=null) context.put("preset",p.get("preset"));
        context.put("sources",sources);
        var modelo=roteiroModelo(project);
        if(modelo!=null) context.put("roteiroModelo",modelo);
        context.put("scenePath","experimentos/roteiros/"+task.get("id")+"/cena.py");
        var out=new LinkedHashMap<String,Object>();
        out.put("taskId",task.get("id")); out.put("projectId",project); out.put("projectVersion",task.get("project_version"));
        out.put("attempt",task.get("attempts")); out.put("maxAttempts",task.get("max_attempts"));
        out.put("leaseId",task.get("lease_id")); out.put("leaseExpiresAt",((java.sql.Timestamp)task.get("lease_until")).toInstant().toString());
        out.put("context",context);
        return ResponseEntity.ok(out);
    }
    /**
     * Roteiro em modelo do projeto (marco 122): quando o dono escreveu falas (Ator: "fala"), o agente não inventa o roteiro, só o organiza.
     * Devolve nulo se o projeto não vem de um roteiro em modelo com falas.
     */
    private Map<String,Object> roteiroModelo(UUID project) {
        var rows=db.queryForList("SELECT dados::text FROM roteiro_modelo WHERE projeto_id=? ORDER BY criado_em DESC LIMIT 1",String.class,project);
        if(rows.isEmpty()) return null;
        try {
            JsonNode d=json.readTree(rows.getFirst());
            if(!d.path("falas").isArray() || d.path("falas").isEmpty()) return null;
            var out=new LinkedHashMap<String,Object>();
            out.put("titulo",d.at("/modelo/titulo").asText("")); out.put("problema",d.at("/modelo/problema").asText(""));
            out.put("produto",d.at("/modelo/produto").asText(""));
            out.put("cenario",json.convertValue(d.path("cenario"),Map.class));
            var atores=new ArrayList<Object>();
            for(JsonNode a:d.path("atores")) {
                var m=new LinkedHashMap<String,Object>();
                m.put("nome",a.path("nome").asText()); m.put("quem",RoteiroModelo.quem(a.path("nome").asText())); m.put("id",a.path("id").asText(null));
                m.put("tipo",a.path("tipo").asText(null)); m.put("voz",a.path("voz").asText(null)); m.put("papel",a.path("papel").asText(""));
                atores.add(m);
            }
            out.put("atores",atores);
            out.put("falas",json.convertValue(d.path("falas"),List.class));
            out.put("cenas",json.convertValue(d.at("/modelo/cenas"),List.class));
            return out;
        } catch(java.io.IOException e) { return null; }
    }
    private static Map<String,Object> source(int id,String kind,String url,String title) {
        var s=new LinkedHashMap<String,Object>(); s.put("id",id); s.put("kind",kind); s.put("url",url); s.put("title",title); return s;
    }

    private Map<String,Object> lockTask(UUID id) {
        var rows=db.queryForList("SELECT * FROM script_task WHERE id=? FOR UPDATE",id);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return rows.getFirst();
    }
    private static boolean holds(Map<String,Object> task,UUID lease) {
        return "GENERATING".equals(task.get("status")) && lease.equals(task.get("lease_id")) &&
            ((java.sql.Timestamp)task.get("lease_until")).toInstant().isAfter(java.time.Instant.now());
    }

    record Lease(@NotNull UUID leaseId) {}
    @PostMapping("/script-tasks/{id}/heartbeat")
    Map<String,Object> heartbeat(@PathVariable UUID id,@Valid @RequestBody Lease request) {
        if(!holds(lockTask(id),request.leaseId())) throw ScriptSubmission.conflict();
        var until=db.queryForObject("UPDATE script_task SET lease_until=clock_timestamp()+make_interval(secs=>lease_seconds),updated_at=now() WHERE id=? RETURNING lease_until",java.sql.Timestamp.class,id);
        return Map.of("leaseExpiresAt",until.toInstant().toString());
    }

    record Failure(@NotNull UUID leaseId,@NotBlank String code,@Size(max=300) String message,boolean retryable) {}
    @PostMapping("/script-tasks/{id}/failure")
    Map<String,Object> failure(@PathVariable UUID id,@Valid @RequestBody Failure request) {
        ScriptSubmission.require(ERROR_CODE.matcher(request.code()).matches());
        var task=lockTask(id);
        if(!holds(task,request.leaseId())) throw ScriptSubmission.conflict();
        String message=request.message()==null?null:request.message().replaceAll("\\p{Cntrl}"," ");
        boolean retry=request.retryable() && (Integer)task.get("attempts")<(Integer)task.get("max_attempts");
        var row=db.queryForMap("""
            UPDATE script_task SET status=?,lease_id=NULL,lease_until=NULL,last_error_code=?,last_error=?,updated_at=now(),
              available_at=clock_timestamp()+make_interval(secs=>least(900,30*power(2,greatest(attempts-1,0)))::int)
            WHERE id=? RETURNING status,available_at,project_id
            """,retry?"PENDING":"FAILED",request.code(),message,id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,?)",row.get("project_id"),retry?"SCRIPT_TASK_RETRY_SCHEDULED":"SCRIPT_TASK_FAILED");
        if(!retry) {   // falha definitiva: o operador fica sabendo (sem pedido de aprovação) e decide se refaz
            String topic=db.queryForObject("SELECT topic FROM content_project WHERE id=?",String.class,row.get("project_id"));
            ProductionController.alert(db,"script-failed:"+id,(UUID)row.get("project_id"),
                "⚠️ Roteiro não saiu ("+request.code()+"): "+(message==null?"sem detalhe":message.length()>500?message.substring(0,500)+"…":message)
                +"\nTema: "+(topic.length()>120?topic.substring(0,120)+"…":topic)
                +"\nNada foi enviado para aprovação. Para tentar de novo: POST /projects/"+row.get("project_id")+"/script-redo.");
        }
        return Map.of("taskId",id,"status",row.get("status"),"availableAt",((java.sql.Timestamp)row.get("available_at")).toInstant().toString());
    }

    /** Recuperação controlada pelo operador depois de FAILED (Lumi desligado por muito tempo, por exemplo). */
    @PostMapping("/script-tasks/{id}/retry")
    ResponseEntity<Map<String,Object>> retry(@PathVariable UUID id) {
        var task=lockTask(id);
        if(!"FAILED".equals(task.get("status"))) throw new ResponseStatusException(HttpStatus.CONFLICT,"Só uma tarefa FAILED pode ser repetida");
        scripts.lockBase((UUID)task.get("project_id"));
        supersedeStale(id);
        if(!"FAILED".equals(lockTask(id).get("status"))) return ResponseEntity.status(HttpStatus.CONFLICT).body(Map.of("taskId",id,"status","SUPERSEDED"));
        db.update("UPDATE script_task SET status='PENDING',attempts=0,available_at=now(),updated_at=now() WHERE id=?",id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'SCRIPT_TASK_RETRIED')",task.get("project_id"));
        return ResponseEntity.ok(Map.of("taskId",id,"status","PENDING"));
    }

    @PostMapping("/script-tasks/{id}/proposal")
    ResponseEntity<Map<String,Object>> proposal(@PathVariable UUID id,@RequestBody Map<String,Object> raw,@RequestHeader("Idempotency-Key") String key) throws Exception {
        ScriptSubmission.require(!key.isBlank() && key.length()<=255);
        UUID lease; ObjectNode body;
        try { lease=UUID.fromString(String.valueOf(raw.get("leaseId"))); body=(ObjectNode)json.valueToTree(raw.get("package")); }
        catch (RuntimeException e) { throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"leaseId e package são obrigatórios"); }
        String digest=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(body.toString().getBytes(StandardCharsets.UTF_8)));
        var task=lockTask(id);
        if("SUBMITTED".equals(task.get("status"))) {
            // Repetição depois de uma resposta perdida: devolve o mesmo pacote e a mesma aprovação, sem criar outra.
            if(!key.equals(task.get("proposal_key")) || !digest.equals(task.get("proposal_digest"))) throw ScriptSubmission.conflict();
            return ResponseEntity.ok(submitted(id,true));
        }
        if(!holds(task,lease)) throw ScriptSubmission.conflict();
        UUID project=(UUID)task.get("project_id");
        int version=scripts.lockBase(project);
        supersedeStale(id);
        if(version!=(Integer)task.get("project_version") || !"GENERATING".equals(lockTask(id).get("status")))
            return ResponseEntity.status(HttpStatus.CONFLICT).body(Map.of("taskId",id,"status","SUPERSEDED","reason","Produto, versão ou etapa mudou durante a geração"));
        validateProposal(id,body);
        scripts.submit(project,body,true);
        UUID packageId=UUID.fromString(body.path("id").asText());
        db.update("UPDATE script_task SET status='SUBMITTED',package_id=?,proposal_key=?,proposal_digest=?,lease_id=NULL,lease_until=NULL,last_error_code=NULL,last_error=NULL,updated_at=now() WHERE id=?",packageId,key,digest,id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'SCRIPT_TASK_SUBMITTED')",project);
        return ResponseEntity.status(HttpStatus.CREATED).body(submitted(id,false));
    }
    private Map<String,Object> submitted(UUID task,boolean replayed) {
        var row=db.queryForMap("SELECT k.id,k.version,k.approval_id,k.scene_status FROM script_task t JOIN production_package k ON k.id=t.package_id WHERE t.id=?",task);
        var out=new LinkedHashMap<String,Object>();
        out.put("taskId",task); out.put("packageId",row.get("id")); out.put("version",row.get("version"));
        out.put("approvalId",row.get("approval_id")); out.put("sceneStatus",row.get("scene_status"));
        out.put("status","WAITING_SCRIPT_APPROVAL"); out.put("replayed",replayed); out.put("notification","QUEUED_NOT_DELIVERED");
        return out;
    }

    /** Regras do agente além das do contrato: mesma tarefa, fontes só da base, números por extenso, sem preço, beats ancorados. */
    void validateProposal(UUID task,ObjectNode body) {
        ScriptSubmission.validatePackage(body);
        var bad=(java.util.function.Consumer<String>)reason->{ throw new ResponseStatusException(HttpStatus.BAD_REQUEST,reason); };
        if(!task.toString().equals(body.at("/geracao/tarefa").asText())) bad.accept("geracao.tarefa diferente da tarefa");
        if(!("experimentos/roteiros/"+task+"/cena.py").equals(body.at("/visual/cena").asText())) bad.accept("visual.cena fora do caminho da tarefa");
        String text=body.at("/roteiro/texto_narracao").asText();
        String lower=text.toLowerCase(Locale.ROOT);
        if(DIGIT.matcher(text).find()) bad.accept("Números devem estar por extenso na narração");
        if(MONEY.matcher(text).find()) bad.accept("A narração não cita preço");
        boolean doModelo="roteiro_modelo".equals(body.at("/geracao/origem").asText(""));   // falas escritas pelo dono: sem apelido de produto
        String nickname=body.at("/roteiro/apelido/nome").asText("");
        if(!doModelo && (nickname.isBlank() || body.at("/roteiro/apelido/artigo").asText("").isBlank() || !lower.contains(nickname.toLowerCase(Locale.ROOT)))) bad.accept("Apelido ausente da narração");
        JsonNode beats=body.at("/roteiro/beats");
        if(!beats.isArray() || beats.isEmpty() || beats.size()>20) bad.accept("Beats ausentes");
        for(JsonNode beat:beats) {
            String anchor=beat.path("ancora").asText("").toLowerCase(Locale.ROOT);
            if(anchor.isBlank() || !lower.contains(anchor) || beat.path("descricao").asText("").isBlank()) bad.accept("Beat sem âncora na narração");
        }
        var allowed=new HashSet<String>();
        db.queryForList("SELECT c.product_url,c.source_url FROM script_task t JOIN product_candidate c ON c.id=t.candidate_id WHERE t.id=?",task)
            .forEach(r->{ allowed.add((String)r.get("product_url")); allowed.add((String)r.get("source_url")); });
        db.queryForList("SELECT e->>'url' AS url FROM script_task t JOIN research_submission r ON r.project_id=t.project_id, jsonb_array_elements(r.evidence) e WHERE t.id=?",String.class,task)
            .forEach(allowed::add);
        for(JsonNode claim:body.at("/produto/afirmacoes")) for(JsonNode source:claim.path("fontes"))
            if(!allowed.contains(source.asText())) bad.accept("Afirmação cita fonte fora da base aprovada");
    }
}
