package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.util.*;

/**
 * Painel (marco 058a): leitura agregada dos projetos e o pedido do assistente "Novo vídeo".
 * Nunca muda estado de aprovação nem de produção; as ações continuam nos endpoints de cada etapa.
 */
@RestController
@RequestMapping("/api/v1/dashboard")
class DashboardController {
    private final JdbcTemplate db;
    private final ObjectMapper json;
    private final Acesso acesso;
    private final Presets presets;
    DashboardController(JdbcTemplate db, ObjectMapper json, Acesso acesso, Presets presets) { this.db=db; this.json=json; this.acesso=acesso; this.presets=presets; }

    record Brief(
        @NotBlank @Size(max=120) String produto,
        @NotBlank @Size(min=10,max=300) String uso,
        @NotBlank @Size(min=10,max=300) String ideia,
        @Size(max=60) String apelido,
        @NotBlank @Pattern(regexp="caotico|fofo|serio|absurdo") String tom,
        @NotBlank @Pattern(regexp="9:16") String formato,
        @Min(20) @Max(45) int duracao,
        @NotBlank @Pattern(regexp="[a-z0-9_-]{2,40}") String preset,   // slug ou id (uuid) do preset
        @Pattern(regexp="AFILIADO|CLIENTE") String origin,
        Boolean sobMedida) {}                                          // true: o Claude escreve a cena (+1 crédito), em qualquer preset

    /** Tema que vai à pesquisa: produto + ideia, até 500 caracteres. */
    static String topic(Brief b) {
        String t=b.produto().strip()+" — "+b.ideia().strip();
        return t.length()>500 ? t.substring(0,500) : t;
    }
    /** Briefing do roteiro (vai ao escritor como dado, 10 a 600 caracteres). O apelido é só sugestão. */
    static String briefing(Brief b) {
        var s=new StringBuilder("Uso real: ").append(b.uso().strip()).append(". Ideia: ").append(b.ideia().strip())
            .append(". Tom: ").append(b.tom()).append('.');
        if(b.apelido()!=null && !b.apelido().isBlank()) s.append(" Apelido sugerido: ").append(b.apelido().strip()).append('.');
        return s.length()>600 ? s.substring(0,600) : s.toString();
    }

    @PostMapping("/projects") @ResponseStatus(HttpStatus.CREATED) @Transactional
    Map<String,Object> create(@Valid @RequestBody Brief b,@RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        acesso.exigirFrente(who,"VIDEO3D");
        // O preset (do sistema ou do cliente) é congelado no pedido: editar depois não muda este vídeo.
        var escolhido=presets.resolver(who,b.preset());
        if(Boolean.TRUE.equals(b.sobMedida())) {
            if("nunca".equals(escolhido.spec().path("claude").asText()))
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"O preset "+escolhido.slug()+" não permite cena sob medida");
            escolhido.spec().put("claude","sempre");      // congelado assim: o gateway chama o Claude desde o início
        }
        acesso.consumirCreditos(who,Presets.custo(escolhido.spec()));
        // Vídeo com link de afiliado é a Frente 2; sem ela, o vídeo é de cliente (só 3D).
        String origin=b.origin()==null ? (acesso.temFrente(who,"LINK") ? "AFILIADO" : "CLIENTE") : b.origin();
        if("AFILIADO".equals(origin)) acesso.exigirFrente(who,"LINK");
        UUID id=UUID.randomUUID();
        var brief=json.createObjectNode();
        brief.put("produto",b.produto().strip()); brief.put("uso",b.uso().strip()); brief.put("ideia",b.ideia().strip());
        if(b.apelido()!=null && !b.apelido().isBlank()) brief.put("apelido",b.apelido().strip());
        brief.put("tom",b.tom()); brief.put("formato",b.formato()); brief.put("duracao",b.duracao()); brief.put("preset",escolhido.slug());
        brief.put("preset_id",escolhido.id().toString()); brief.put("preset_versao",escolhido.versao()); brief.set("preset_spec",escolhido.spec());
        db.update("INSERT INTO content_project(id,topic,status,script_briefing,brief,origin,owner_id) VALUES(?,?,'DRAFT',?,?::jsonb,?,?)",
            id,topic(b),briefing(b),json.writeValueAsString(brief),origin,who.isService() ? null : who.userId());
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PROJECT_CREATED')",id);
        return Map.of("id",id,"topic",topic(b),"status","DRAFT","version",1,"origin",origin);
    }

    private static Object[] concat(Object[] antes,Object... depois) {
        Object[] r=java.util.Arrays.copyOf(antes,antes.length+depois.length);
        System.arraycopy(depois,0,r,antes.length,depois.length);
        return r;
    }

    private static final String CURRENT_PACKAGE="""
        LEFT JOIN LATERAL (SELECT k.id,k.state,k.scene_status,k.scene_attempts,
            k.package #>> '{roteiro,titulo}' AS titulo,
            COALESCE(k.package #>> '{roteiro,apelido,nome}', k.package #>> '{roteiro,apelido}') AS apelido
          FROM production_package k WHERE k.project_id=p.id AND k.version=p.version) k ON true
        LEFT JOIN production_progress g ON g.package_id=k.id AND g.version=p.version
        LEFT JOIN LATERAL (SELECT a.id,a.kind,a.expires_at FROM approval_request a WHERE a.project_id=p.id
            AND a.status='PENDING' AND a.expires_at>clock_timestamp() ORDER BY a.created_at DESC LIMIT 1) w ON true
        """;
    private static final String SUMMARY="""
        p.id,p.topic,p.status,p.version,p.origin,p.created_at AS "createdAt",p.updated_at AS "updatedAt",
        k.id AS "packageId",k.state AS "packageState",k.scene_status AS "sceneStatus",k.scene_attempts AS "sceneAttempts",
        k.titulo,k.apelido,g.etapa AS "progressStage",g.pct AS "progressPct",g.texto AS "progressText",
        g.updated_at AS "progressAt",w.kind AS "pendingApproval",w.expires_at AS "pendingExpiresAt",
        EXISTS(SELECT 1 FROM package_preview v WHERE v.package_id=k.id) AS "hasPreview"
        """;

    @GetMapping("/projects")
    Map<String,Object> list(@RequestParam(defaultValue="50") int limit,@RequestParam(defaultValue="false") boolean arquivados,
                            @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if(limit<1 || limit>200) throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"limit entre 1 e 200");
        return Map.of("items",db.queryForList("SELECT "+SUMMARY+" FROM content_project p "+CURRENT_PACKAGE
            +" WHERE p.archived_at IS "+(arquivados ? "NOT NULL" : "NULL")+" AND "+acesso.filtroDono(who)+" ORDER BY p.updated_at DESC,p.id LIMIT ?",
            concat(acesso.parametroDono(who),limit)));
    }

    @PostMapping("/projects/{id}/archive") @Transactional
    Map<String,Object> archive(@PathVariable UUID id,@RequestParam(defaultValue="true") boolean arquivar,@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        acesso.exigirProjeto(who,id);
        int n=db.update("UPDATE content_project SET archived_at="+(arquivar ? "COALESCE(archived_at,now())" : "NULL")+" WHERE id=?",id);
        if(n==0) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,?)",id,arquivar ? "PROJECT_ARCHIVED" : "PROJECT_UNARCHIVED");
        return Map.of("id",id,"archived",arquivar);
    }

    @GetMapping("/projects/{id}")
    Map<String,Object> get(@PathVariable UUID id,@RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        acesso.exigirProjeto(who,id);
        var rows=db.queryForList("SELECT "+SUMMARY+",p.brief::text AS brief,p.script_briefing AS \"scriptBriefing\" FROM content_project p "
            +CURRENT_PACKAGE+" WHERE p.id=?",id);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var out=new LinkedHashMap<String,Object>(rows.getFirst());
        Object brief=out.remove("brief");
        out.put("brief",brief==null ? null : json.readTree((String)brief));
        out.put("approvals",db.queryForList("""
            SELECT a.id,a.kind,a.project_version AS "projectVersion",
              CASE WHEN a.status='PENDING' AND a.expires_at<=clock_timestamp() THEN 'EXPIRED' ELSE a.status END AS status,
              a.created_at AS "createdAt",a.decided_at AS "decidedAt",a.expires_at AS "expiresAt",
              CASE WHEN j.status='DONE' THEN 'ENVIADO' WHEN j.status='FAILED' THEN 'FALHOU'
                   WHEN j.status IS NOT NULL AND j.attempts>0 THEN 'TENTANDO' WHEN j.status IS NOT NULL THEN 'NA_FILA' END AS whatsapp
            FROM approval_request a LEFT JOIN LATERAL (SELECT status,attempts FROM job
              WHERE kind='NOTIFY_APPROVAL' AND dedupe_key='approval:'||a.id::text ORDER BY created_at DESC LIMIT 1) j ON true
            WHERE a.project_id=? ORDER BY a.created_at DESC,a.id LIMIT 30""",id));
        out.put("events",db.queryForList(
            "SELECT event_type AS type,created_at AS \"createdAt\" FROM audit_event WHERE project_id=? ORDER BY id DESC LIMIT 100",id));
        out.put("scriptTasks",db.queryForList("""
            SELECT id,project_version AS "projectVersion",status,attempts,last_error_code AS "lastErrorCode",updated_at AS "updatedAt"
            FROM script_task WHERE project_id=? ORDER BY created_at DESC LIMIT 5""",id));
        out.put("product",db.queryForList("""
            SELECT c.name FROM product_candidate c WHERE c.project_id=? AND c.superseded_approval_id IS NULL
            ORDER BY c.created_at DESC LIMIT 1""",id).stream().findFirst().map(r->r.get("name")).orElse(null));
        return out;
    }

    /** Prévia reduzida (a mesma enviada ao WhatsApp) para o player do painel. */
    /** A mensagem de aprovação esgotou as tentativas (Pombo ou internet fora): manda de novo, só se ainda vale decidir. */
    @PostMapping("/projects/{id}/approvals/{approvalId}/reenviar") @Transactional
    Map<String,Object> reenviarAprovacao(@PathVariable UUID id,@PathVariable UUID approvalId,@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        acesso.exigirProjeto(who,id);
        int n=db.update("""
            UPDATE job j SET status='READY',attempts=0,available_at=now(),lease_until=NULL FROM approval_request a
            WHERE a.id=? AND a.project_id=? AND a.status='PENDING' AND a.expires_at>clock_timestamp()
              AND j.kind='NOTIFY_APPROVAL' AND j.dedupe_key='approval:'||a.id::text AND j.status='FAILED'""",approvalId,id);
        if (n==0) throw new ResponseStatusException(HttpStatus.CONFLICT,"Essa mensagem não está com falha ou a aprovação já não vale.");
        return Map.of("reenviado",true);
    }

    @GetMapping(value="/packages/{id}/preview",produces="video/mp4")
    ResponseEntity<byte[]> preview(@PathVariable UUID id,@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        var dono=db.queryForList("SELECT project_id FROM production_package WHERE id=?",UUID.class,id);
        if(dono.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        acesso.exigirProjeto(who,dono.getFirst());
        var rows=db.queryForList("SELECT content,sha256 FROM package_preview WHERE package_id=?",id);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return ResponseEntity.ok().contentType(MediaType.parseMediaType("video/mp4"))
            .header(HttpHeaders.ETAG,"\""+rows.getFirst().get("sha256")+"\"")
            .header(HttpHeaders.CACHE_CONTROL,"private, max-age=3600")
            .body((byte[])rows.getFirst().get("content"));
    }
}
