package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import java.util.*;

/**
 * Único caminho que cria um pacote de roteiro e o pedido de aprovação SCRIPT: usado pela rota manual
 * {@code script-approval} e pelo agente de roteiro. Precisa rodar dentro da transação de quem chama.
 */
@Component
class ScriptSubmission {
    static final Set<String> BASE_STATES=Set.of("LINK_APPROVED","SCRIPT_APPROVED","WAITING_SCRIPT_APPROVAL");
    private final JdbcTemplate db;
    private final com.fasterxml.jackson.databind.ObjectMapper json;
    ScriptSubmission(JdbcTemplate db, com.fasterxml.jackson.databind.ObjectMapper json) { this.db=db; this.json=json; }

    static ResponseStatusException conflict() {
        return new ResponseStatusException(HttpStatus.CONFLICT,"Versão ou reserva indisponível");
    }
    static void require(boolean condition) {
        if (!condition) throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Dados incompatíveis com o contrato");
    }

    /** Valida o pacote e o estado do projeto (que deve estar travado por quem chama) sem gravar nada. */
    static void validatePackage(ObjectNode body) {
        ProductionController.validateContent(body);
        String text=body.at("/roteiro/texto_narracao").asText("");
        String scene=body.at("/visual/cena").asText("");
        require(Set.of("0.1","0.2","0.3").contains(body.path("versao_contrato").asText()) && !text.isBlank() &&
            text.length()<=1400 && ProductionController.experimentPath(scene) && scene.endsWith(".py"));
        JsonNode audio=body.at("/narracao/arquivo");
        require(audio.isMissingNode() || audio.isNull() || ProductionController.experimentPath(audio.asText()));
    }

    /** Projeto travado com FOR UPDATE e em estado que aceita roteiro; devolve a versão atual. */
    int lockBase(UUID project) {
        var rows=db.queryForList("SELECT status,version FROM content_project WHERE id=? FOR UPDATE",project);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        if(!BASE_STATES.contains((String)rows.getFirst().get("status"))) throw conflict();
        return (Integer)rows.getFirst().get("version");
    }

    /** O preset congelado no pedido (content_project.brief.preset_spec) vai ao pacote pela API, nunca pelo agente de roteiro. */
    private void presetCongelado(UUID project,ObjectNode body) {
        String spec=db.queryForObject("SELECT brief->'preset_spec' FROM content_project WHERE id=?",String.class,project);
        ObjectNode visual=body.withObject("/visual");
        visual.remove("preset_spec");
        if(spec==null) return;
        try { visual.set("preset_spec",json.readTree(spec)); }
        catch(java.io.IOException e) { throw new IllegalStateException(e); }
    }

    @Transactional(propagation=Propagation.MANDATORY)
    Map<String,Object> submit(UUID project,ObjectNode body,boolean needsScene) {
        validatePackage(body);
        lockBase(project);
        db.update("UPDATE approval_request SET status='EXPIRED' WHERE project_id=? AND kind='SCRIPT' AND status='PENDING' AND expires_at<=clock_timestamp()",project);
        if(db.queryForObject("SELECT EXISTS(SELECT 1 FROM approval_request WHERE project_id=? AND status='PENDING')",Boolean.class,project)) throw conflict();
        if(db.queryForObject("SELECT EXISTS(SELECT 1 FROM production_package WHERE project_id=? AND state='IN_PRODUCTION' AND lease_until>clock_timestamp())",Boolean.class,project)) throw conflict();
        int version=db.queryForObject("UPDATE content_project SET version=version+1,status='WAITING_SCRIPT_APPROVAL',updated_at=now() WHERE id=? RETURNING version",Integer.class,project);
        UUID id=UUID.randomUUID(), approval=UUID.randomUUID();
        body.put("id",id.toString()).put("versao",version).remove("aprovacao");
        presetCongelado(project,body);
        db.update("INSERT INTO approval_request(id,project_id,project_version,status,expires_at,kind) VALUES(?,?,?,'PENDING',now()+interval '10 hours','SCRIPT')",approval,project,version);
        db.update("INSERT INTO production_package(id,project_id,version,approval_id,package,scene_status) VALUES(?,?,?,?,?::jsonb,?)",id,project,version,approval,body.toString(),needsScene?"NEEDS_SCENE":"READY");
        db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_APPROVAL',?,jsonb_build_object('approval_id',?::text,'project_id',?::text))",UUID.randomUUID(),"approval:"+approval,approval,project);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'SCRIPT_APPROVAL_REQUESTED')",project);
        var result=new LinkedHashMap<String,Object>();
        result.put("id",id); result.put("version",version); result.put("approvalId",approval);
        result.put("status","WAITING_SCRIPT_APPROVAL"); result.put("sceneStatus",needsScene?"NEEDS_SCENE":"READY");
        return result;
    }
}
