package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.security.MessageDigest;
import java.util.*;

/**
 * Publicação (marcos 046/047). Um kit por pacote (textos por destino + thumbs); um pedido por destino ligado;
 * o publicador reserva, publica e confirma. Estado remoto desconhecido nunca volta sozinho para a fila.
 */
@RestController
@RequestMapping("/api/v1")
@Transactional
class PublicationController {
    static final List<String> DESTINATIONS=List.of("YOUTUBE_SHORTS","YOUTUBE","IG_REELS","IG_STORY","FACEBOOK_REELS","TIKTOK","KWAI");
    static final Map<String,String> NAMES=Map.of("YOUTUBE_SHORTS","YouTube Shorts","YOUTUBE","YouTube","IG_REELS","Instagram Reels (aparece no feed)",
        "IG_STORY","Instagram Stories","FACEBOOK_REELS","Facebook (Reels da Página)","TIKTOK","TikTok","KWAI","Kwai");
    static final int MAX_THUMB_BYTES=2_000_000;
    private final JdbcTemplate db;
    private final ObjectMapper json;
    private final boolean automatica;
    /** ARARA_PUBLICACAO_AUTOMATICA=false: o kit pronto não abre pedidos sozinho; o dono escolhe as redes na tela de postagem. */
    PublicationController(JdbcTemplate db,ObjectMapper json,@org.springframework.beans.factory.annotation.Value("${ARARA_PUBLICACAO_AUTOMATICA:true}") boolean automatica) { this.db=db; this.json=json; this.automatica=automatica; }
    private static ResponseStatusException conflict() { return ScriptSubmission.conflict(); }
    private static void require(boolean condition) { ScriptSubmission.require(condition); }

    // ---------- destinos ----------
    @org.springframework.beans.factory.annotation.Value("${YOUTUBE_AUDITADO:false}") private boolean youtubeAuditado;

    @GetMapping("/publication-destinations")
    Map<String,Object> destinations() {
        return Map.of("items",db.queryForList("SELECT code,enabled,mode,visibility,updated_at AS \"updatedAt\" FROM publication_destination ORDER BY code"));
    }
    record Destination(@NotNull Boolean enabled,@NotNull @Pattern(regexp="DRY_RUN|LIVE") String mode,@NotNull @Pattern(regexp="PRIVATE|UNLISTED|PUBLIC") String visibility) {}
    /** Só o operador liga destinos; pedidos já criados mantêm o modo e a visibilidade que foram aprovados. */
    @PutMapping("/publication-destinations/{code}")
    Map<String,Object> configure(@PathVariable String code,@Valid @RequestBody Destination request) {
        require(DESTINATIONS.contains(code));
        // O vídeo é vertical e curto: no YouTube ele já é um Short. "YouTube normal" espera uma versão horizontal.
        if("YOUTUBE_SHORTS".equals(code) && request.enabled() && "LIVE".equals(request.mode()) && !"PRIVATE".equals(request.visibility()) && !youtubeAuditado)
            throw new ResponseStatusException(HttpStatus.CONFLICT,"Enquanto o app não passar pela auditoria da YouTube API, o YouTube só aceita vídeo privado: escolha Privada (ou Ensaio)");
        if("YOUTUBE".equals(code) && request.enabled()) throw new ResponseStatusException(HttpStatus.CONFLICT,"YOUTUBE exige versão horizontal do vídeo; use YOUTUBE_SHORTS");
        db.update("UPDATE publication_destination SET enabled=?,mode=?,visibility=?,updated_at=now() WHERE code=?",request.enabled(),request.mode(),request.visibility(),code);
        return db.queryForMap("SELECT code,enabled,mode,visibility FROM publication_destination WHERE code=?",code);
    }

    // ---------- kit ----------
    record Kit(@NotNull ObjectNode metadata,@NotBlank String thumbVertical,@NotBlank String thumbHorizontal) {}
    static void validateMetadata(JsonNode metadata) {
        for(String d:DESTINATIONS) {
            JsonNode m=metadata.path(d);
            require(m.isObject());
            String title=m.path("titulo").asText(""), text=m.path("texto").asText("");
            require(!text.isBlank() && text.length()<=("YOUTUBE".equals(d)||"YOUTUBE_SHORTS".equals(d)?5000:2200));
            if(d.startsWith("YOUTUBE")) require(!title.isBlank() && title.length()<=100 && !title.contains("<") && !title.contains(">"));
            // Divulgação do vínculo de afiliado é obrigatória em todo texto publicado.
            require(text.toLowerCase(Locale.ROOT).contains("afiliado"));
        }
    }
    static String sha(byte[]... parts) throws Exception {
        var md=MessageDigest.getInstance("SHA-256");
        for(byte[] p:parts) { md.update(p); md.update((byte)0); }
        return HexFormat.of().formatHex(md.digest());
    }
    private static boolean png(byte[] b) { return b.length>8 && (b[0]&0xff)==0x89 && b[1]=='P' && b[2]=='N' && b[3]=='G'; }
    private static boolean jpeg(byte[] b) { return b.length>3 && (b[0]&0xff)==0xFF && (b[1]&0xff)==0xD8; }

    /**
     * O worker de kit envia textos e thumbs do vídeo aprovado. Cria um pedido por destino ligado (ensaio já nasce
     * aprovado). Repetir o mesmo kit é seguro e cria só os pedidos de destinos ligados depois; outro kit é conflito.
     */
    @PutMapping("/publication-kits/{id}")
    Map<String,Object> putKit(@PathVariable UUID id,@Valid @RequestBody Kit request) throws Exception {
        byte[] vertical,horizontal;
        try { vertical=Base64.getDecoder().decode(request.thumbVertical()); horizontal=Base64.getDecoder().decode(request.thumbHorizontal()); }
        catch(IllegalArgumentException e) { throw new ResponseStatusException(HttpStatus.BAD_REQUEST); }
        for(byte[] t:List.of(vertical,horizontal)) require(t.length<=MAX_THUMB_BYTES && (png(t)||jpeg(t)));
        validateMetadata(request.metadata());
        String metadata=json.writeValueAsString(request.metadata());
        String digest=sha(metadata.getBytes(java.nio.charset.StandardCharsets.UTF_8),vertical,horizontal);
        var pkg=db.queryForList("SELECT k.project_id,k.version,k.state,p.status,p.version AS pv FROM production_package k JOIN content_project p ON p.id=k.project_id WHERE k.id=? FOR UPDATE OF k",id);
        if(pkg.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var row=pkg.getFirst();
        UUID project=(UUID)row.get("project_id");
        var stored=db.queryForList("SELECT sha256 FROM publication_kit WHERE package_id=?",String.class,id);
        boolean replay=!stored.isEmpty();
        if(replay && !stored.getFirst().equals(digest)) throw conflict();
        if(!replay) {
            if(!"PRODUCED".equals(row.get("state")) || !"VIDEO_APPROVED".equals(row.get("status")) || !row.get("version").equals(row.get("pv"))) throw conflict();
            if(db.queryForList("SELECT 1 FROM package_final WHERE package_id=?",id).isEmpty()) throw conflict();
            db.update("INSERT INTO publication_kit(package_id,version,metadata,sha256,thumb_vertical,thumb_horizontal) VALUES(?,?,?::jsonb,?,?,?)",
                id,row.get("version"),metadata,digest,vertical,horizontal);
            db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PUBLICATION_KIT_READY')",project);
        }
        var created=automatica?createRequests(id,project,(Integer)row.get("version"),null):List.<Map<String,Object>>of();
        return Map.of("id",id,"kitSha256",digest,"replayed",replay,"created",created);
    }
    /** Operador descarta um kit para gerar outro; só enquanto nenhum destino tem publicação dele. */
    @DeleteMapping("/publication-kits/{id}")
    Map<String,Object> deleteKit(@PathVariable UUID id) {
        var rows=db.queryForList("SELECT k.project_id FROM publication_kit t JOIN production_package k ON k.id=t.package_id WHERE t.package_id=? FOR UPDATE OF t",id);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        if(!db.queryForList("SELECT 1 FROM publication WHERE package_id=?",id).isEmpty())
            throw new ResponseStatusException(HttpStatus.CONFLICT,"Kit já tem publicações; use request-again por destino");
        db.update("DELETE FROM publication_kit WHERE package_id=?",id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PUBLICATION_KIT_DISCARDED')",rows.getFirst().get("project_id"));
        return Map.of("id",id,"deleted",true);
    }
    /** Pedidos para destinos ligados que ainda não têm publicação deste pacote (ativação um a um). */
    @PostMapping("/publication-kits/{id}/requests")
    Map<String,Object> requests(@PathVariable UUID id) {
        var rows=db.queryForList("SELECT k.project_id,k.version,p.status,p.version AS pv FROM publication_kit t JOIN production_package k ON k.id=t.package_id JOIN content_project p ON p.id=k.project_id WHERE t.package_id=? FOR UPDATE OF t",id);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var row=rows.getFirst();
        if(!"VIDEO_APPROVED".equals(row.get("status")) || !row.get("version").equals(row.get("pv"))) throw conflict();
        return Map.of("id",id,"created",createRequests(id,(UUID)row.get("project_id"),(Integer)row.get("version"),null));
    }
    /** `only` != null limita aos destinos escolhidos pelo dono (a tela de postagem). */
    List<Map<String,Object>> createRequests(UUID pkg,UUID project,int version,java.util.Collection<String> only) {
        var out=new ArrayList<Map<String,Object>>();
        for(var d:db.queryForList("SELECT code,mode,visibility FROM publication_destination d WHERE enabled AND NOT EXISTS(SELECT 1 FROM publication x WHERE x.package_id=? AND x.destination=d.code) ORDER BY code",pkg)) {
            if(only!=null && !only.contains((String)d.get("code"))) continue;
            UUID pub=UUID.randomUUID(); String mode=(String)d.get("mode");
            UUID approval=null;
            if("LIVE".equals(mode)) approval=newApproval(project,version,pub);
            db.update("INSERT INTO publication(id,package_id,project_id,destination,mode,visibility,approval_id,state) VALUES(?,?,?,?,?,?,?,?)",
                pub,pkg,project,d.get("code"),mode,d.get("visibility"),approval,approval==null?"APPROVED":"WAITING_APPROVAL");
            db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,?)",project,"LIVE".equals(mode)?"PUBLICATION_APPROVAL_REQUESTED":"PUBLICATION_REHEARSAL_QUEUED");
            var item=new LinkedHashMap<String,Object>(); item.put("publicationId",pub); item.put("destination",d.get("code")); item.put("mode",mode); item.put("approvalId",approval);
            out.add(item);
        }
        return out;
    }
    private UUID newApproval(UUID project,int version,UUID publication) {
        UUID approval=UUID.randomUUID();
        db.update("INSERT INTO approval_request(id,project_id,project_version,status,expires_at,kind) VALUES(?,?,?,'PENDING',now()+interval '10 hours','PUBLICATION')",approval,project,version);
        db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_APPROVAL',?,jsonb_build_object('approval_id',?::text,'project_id',?::text,'publication_id',?::text))",
            UUID.randomUUID(),"approval:"+approval,approval,project,publication);
        return approval;
    }

    /** Dados para o worker de kit: só de vídeo aprovado e entregue. O link é o aprovado pelo operador (LINK). */
    @GetMapping("/publication-kits/{id}/context")
    Map<String,Object> context(@PathVariable UUID id) throws Exception {
        var rows=db.queryForList("""
            SELECT k.id,k.version,k.project_id,k.package::text AS package,f.local_path,f.sha256,l.url AS affiliate_url,c.name AS product
            FROM production_package k JOIN content_project p ON p.id=k.project_id JOIN package_final f ON f.package_id=k.id
            LEFT JOIN affiliate_link l ON l.project_id=k.project_id
            LEFT JOIN product_candidate c ON c.project_id=k.project_id AND c.superseded_approval_id IS NULL
            WHERE k.id=? AND p.status='VIDEO_APPROVED' AND p.version=k.version AND k.state='PRODUCED'""",id);
        if(rows.isEmpty()) throw conflict();
        var row=rows.getFirst(); var pkg=json.readTree((String)row.get("package"));
        var out=new LinkedHashMap<String,Object>();
        out.put("packageId",id); out.put("version",row.get("version")); out.put("projectId",row.get("project_id"));
        out.put("titulo",pkg.at("/roteiro/titulo").asText("")); out.put("narracao",pkg.at("/roteiro/texto_narracao").asText(""));
        out.put("apelido",(pkg.at("/roteiro/apelido/artigo").asText("")+" "+pkg.at("/roteiro/apelido/nome").asText("")).trim());
        out.put("produto",row.get("product")==null?pkg.at("/produto/nome_generico").asText(""):row.get("product"));
        out.put("affiliateUrl",Afiliados.linkDeExemplo((String)row.get("affiliate_url"))?null:row.get("affiliate_url"));   // tag de exemplo: o kit não promete link
        out.put("video",Map.of("path",row.get("local_path"),"sha256",row.get("sha256")));
        return out;
    }

    @GetMapping(value="/publication-kits/{id}/thumb/{kind}",produces={MediaType.IMAGE_PNG_VALUE,MediaType.IMAGE_JPEG_VALUE})
    byte[] thumb(@PathVariable UUID id,@PathVariable String kind,@RequestParam(required=false) UUID publicationId) {
        require(kind.equals("vertical")||kind.equals("horizontal"));
        // thumb corrigida a pedido do dono vale só para a rede daquele pedido (YouTube usa a horizontal; as demais, a vertical)
        if(publicationId!=null) {
            var c=db.queryForList("SELECT thumb_corrigida FROM publication WHERE id=? AND package_id=? AND thumb_corrigida IS NOT NULL AND (destination LIKE 'YOUTUBE%')=(?='horizontal')",byte[].class,publicationId,id,kind);
            if(!c.isEmpty()) return c.getFirst();
        }
        var rows=db.queryForList("SELECT thumb_"+kind+" FROM publication_kit WHERE package_id=?",byte[].class,id);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return rows.getFirst();
    }

    // ---------- publicações ----------
    private static final String VIEW="""
        SELECT x.id,x.package_id AS "packageId",x.project_id AS "projectId",x.destination,x.mode,x.visibility,x.state,x.attempts,
          x.approval_id AS "approvalId",
          CASE WHEN a.status='PENDING' AND a.expires_at<=clock_timestamp() THEN 'EXPIRED' ELSE a.status END AS "approvalStatus",
          x.attempt_ref AS "attemptRef",x.remote_id AS "remoteId",x.remote_url AS "remoteUrl",x.last_error AS "lastError",
          x.published_at AS "publishedAt",x.updated_at AS "updatedAt"
        FROM publication x LEFT JOIN approval_request a ON a.id=x.approval_id
        """;
    @GetMapping("/publications")
    Map<String,Object> list(@RequestParam(required=false) String state,@RequestParam(required=false) UUID packageId,@RequestParam(defaultValue="20") int limit) {
        require(limit>=1 && limit<=100);
        if("APPROVED".equals(state))
            return Map.of("items",db.queryForList(VIEW+" WHERE x.state='APPROVED' AND "+READY+" ORDER BY x.updated_at,x.id LIMIT ?",limit));
        if(state!=null) require(state.matches("[A-Z_]{3,30}"));
        return Map.of("items",db.queryForList(VIEW+" WHERE (?::text IS NULL OR x.state=?) AND (?::uuid IS NULL OR x.package_id=?) ORDER BY x.created_at,x.destination LIMIT ?",
            state,state,packageId,packageId,limit));
    }
    /** Pronto para publicar: ensaio, ou pedido aprovado com o projeto ainda no vídeo aprovado da mesma versão. */
    private static final String READY="""
        EXISTS(SELECT 1 FROM content_project p JOIN production_package k ON k.id=x.package_id
               WHERE p.id=x.project_id AND p.status='VIDEO_APPROVED' AND p.version=k.version)
        AND (x.mode='DRY_RUN' OR a.status='APPROVED')
        """;
    @GetMapping("/publications/{id}")
    Map<String,Object> get(@PathVariable UUID id) {
        var rows=db.queryForList(VIEW+" WHERE x.id=?",id);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return rows.getFirst();
    }
    private Map<String,Object> lock(UUID id) {
        var rows=db.queryForList("SELECT x.*,a.status AS approval_status FROM publication x LEFT JOIN approval_request a ON a.id=x.approval_id WHERE x.id=? FOR UPDATE OF x",id);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return rows.getFirst();
    }

    record Claim(@NotBlank @Size(max=200) String workerId,@Min(60) @Max(7200) int leaseSeconds) {}
    /** Reserva para publicar. Devolve tudo que o adaptador precisa; a partir daqui o estado é PUBLISHING. */
    @PostMapping("/publications/{id}/claim")
    Map<String,Object> claim(@PathVariable UUID id,@Valid @RequestBody Claim request) throws Exception {
        lock(id);
        if(db.queryForList("SELECT 1 FROM publication x LEFT JOIN approval_request a ON a.id=x.approval_id WHERE x.id=? AND x.state='APPROVED' AND "+READY,id).isEmpty()) throw conflict();
        UUID lease=UUID.randomUUID();
        db.update("UPDATE publication SET state='PUBLISHING',attempts=attempts+1,lease_id=?,lease_until=clock_timestamp()+make_interval(secs=>?),worker_id=?,attempt_ref=NULL,last_error=NULL,updated_at=now() WHERE id=?",
            lease,request.leaseSeconds(),request.workerId(),id);
        var row=db.queryForMap("""
            SELECT x.destination,x.mode,x.visibility,x.project_id,COALESCE(x.texto_corrigido,t.metadata->x.destination)::text AS texto,t.metadata::text AS metadata,f.local_path,f.sha256 AS video_sha256,k.package::text AS package
            FROM publication x JOIN publication_kit t ON t.package_id=x.package_id JOIN package_final f ON f.package_id=x.package_id
            JOIN production_package k ON k.id=x.package_id WHERE x.id=?""",id);
        var out=new LinkedHashMap<String,Object>();
        out.put("id",id); out.put("leaseId",lease); out.put("destination",row.get("destination")); out.put("mode",row.get("mode"));
        out.put("visibility",row.get("visibility"));
        out.put("metadata",row.get("texto")!=null?json.readTree((String)row.get("texto")):json.readTree((String)row.get("metadata")).path((String)row.get("destination")));
        UUID pacote=db.queryForObject("SELECT package_id FROM publication WHERE id=?",UUID.class,id);
        // vídeo exportado no editor (música, cortes, legendas) tem prioridade sobre o vídeo final do pacote; o publicador baixa pelo arquivoId
        var editado=db.queryForList("SELECT f.id,f.sha256 FROM edit_job j JOIN user_file f ON f.id=j.file_id AND f.excluido_em IS NULL WHERE j.package_id=? AND j.state='DONE' ORDER BY j.updated_at DESC LIMIT 1",pacote);
        out.put("video",editado.isEmpty()?Map.of("path",row.get("local_path"),"sha256",row.get("video_sha256")):Map.of("arquivoId",editado.getFirst().get("id"),"sha256",editado.getFirst().get("sha256"),"editado",true));
        out.put("packageId",pacote);
        // marco 110: o publicador posta com a conta do dono do vídeo (token curto pela rota de serviço)
        out.put("ownerId",db.queryForObject("SELECT owner_id FROM content_project WHERE id=?",UUID.class,row.get("project_id")));
        return out;
    }
    private void requireLease(Map<String,Object> row,UUID lease) {
        if(!"PUBLISHING".equals(row.get("state")) || !lease.equals(row.get("lease_id")) ||
            ((java.sql.Timestamp)row.get("lease_until")).toInstant().isBefore(java.time.Instant.now())) throw conflict();
    }
    record Progress(@NotNull UUID leaseId,@Size(max=300) String attemptRef) {}
    /** Antes de cada ação remota: renova o lease e grava a referência para reconciliar (ex.: id do container na Meta). */
    @PostMapping("/publications/{id}/progress")
    Map<String,Object> progress(@PathVariable UUID id,@Valid @RequestBody Progress request) {
        var row=lock(id); requireLease(row,request.leaseId());
        db.update("UPDATE publication SET lease_until=clock_timestamp()+interval '30 minutes',attempt_ref=coalesce(?,attempt_ref),updated_at=now() WHERE id=?",request.attemptRef(),id);
        return Map.of("id",id,"state","PUBLISHING");
    }
    record Result(@NotNull UUID leaseId,@NotNull @Pattern(regexp="publicado|ensaiado|falhou|desconhecido|precisa_humano|assistido") String status,
                  @Size(max=300) String remoteId,@Size(max=1000) String url,@Size(max=2000) String error) {}
    @PostMapping("/publications/{id}/result")
    Map<String,Object> result(@PathVariable UUID id,@Valid @RequestBody Result request) {
        var row=lock(id);
        String next=switch(request.status()) {
            case "publicado" -> "PUBLISHED"; case "ensaiado" -> "REHEARSED"; case "falhou" -> "FAILED";
            case "desconhecido" -> "UNKNOWN"; case "assistido" -> "ASSISTED"; default -> "NEEDS_HUMAN";
        };
        if(next.equals(row.get("state")) && request.leaseId().equals(row.get("lease_id"))) return Map.of("id",id,"state",next,"replayed",true);
        requireLease(row,request.leaseId());
        if("PUBLISHED".equals(next)) {
            if("DRY_RUN".equals(row.get("mode"))) throw conflict();
            require(request.url()!=null && request.url().startsWith("https://"));
        }
        if("REHEARSED".equals(next) && !"DRY_RUN".equals(row.get("mode"))) throw conflict();
        if("ASSISTED".equals(next) && "DRY_RUN".equals(row.get("mode"))) throw conflict();
        db.update("UPDATE publication SET state=?,lease_until=NULL,remote_id=coalesce(?,remote_id),remote_url=coalesce(?,remote_url),last_error=?,published_at=CASE WHEN ?='PUBLISHED' THEN now() ELSE published_at END,updated_at=now() WHERE id=?",
            next,request.remoteId(),request.url(),request.error(),next,id);
        UUID project=(UUID)row.get("project_id"); String dest=NAMES.get((String)row.get("destination"));
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,?)",project,"PUBLICATION_"+next);
        String key="publication:"+id+":"+row.get("lease_id");
        switch(next) {
            case "PUBLISHED" -> db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_ALERT',?,jsonb_build_object('project_id',?::text,'text',?::text)) ON CONFLICT (dedupe_key) DO NOTHING",
                UUID.randomUUID(),key,project,publishedText(dest,(String)row.get("visibility"),request.url()));
            case "REHEARSED" -> ProductionController.alert(db,key,project,"🧪 Ensaio em "+dest+" concluído: o publicador fez tudo menos o clique final. Nada foi publicado."+
                (request.error()==null?"":"\n"+request.error()));
            case "FAILED" -> ProductionController.alert(db,key,project,"⚠️ Publicação em "+dest+" falhou antes de enviar: "+cut(request.error(),400)+
                "\nNada foi publicado. Corrija o motivo e peça de novo em Exportar → Enviar para aprovação e postar (a rede volta a ficar marcável).");
            case "ASSISTED" -> ProductionController.alert(db,key,project,"📲 "+dest+" é postado por você: baixe o vídeo no painel, poste no app com a legenda abaixo e depois cole o link do post no painel (Publicações → Confirmar).\n\n"+
                cut(request.error(),1500));
            case "UNKNOWN" -> ProductionController.alert(db,key,project,"⚠️ Publicação em "+dest+" caiu depois do envio: não sei se foi publicada. Não vou repetir sozinho."+
                "\nConfira na plataforma e informe: POST /publications/"+id+"/reconcile.");
            default -> ProductionController.alert(db,key,project,"✋ "+dest+" pede ação humana (login, verificação ou aviso da plataforma): "+cut(request.error(),400)+
                "\nResolva no navegador do publicador e depois: POST /publications/"+id+"/retry.");
        }
        return Map.of("id",id,"state",next,"replayed",false);
    }
    static String publishedText(String destination,String visibility,String url) {
        String vis=switch(visibility){ case "PUBLIC" -> "público"; case "UNLISTED" -> "não listado"; default -> "privado"; };
        return "📣 Publicado em "+destination+" ("+vis+"): "+url;
    }
    private static String cut(String s,int n) { return s==null?"sem detalhe":s.length()<=n?s:s.substring(0,n)+"…"; }

    /** Operador: tenta de novo com a mesma aprovação (falha antes do envio, ação humana resolvida ou novo ensaio). */
    @PostMapping("/publications/{id}/retry")
    Map<String,Object> retry(@PathVariable UUID id) {
        var row=lock(id);
        String state=(String)row.get("state");
        boolean ok=Set.of("FAILED","NEEDS_HUMAN").contains(state) || ("REHEARSED".equals(state) && "DRY_RUN".equals(row.get("mode")));
        if(!ok) throw conflict();
        db.update("UPDATE publication SET state='APPROVED',lease_id=NULL,lease_until=NULL,updated_at=now() WHERE id=?",id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PUBLICATION_RETRY')",row.get("project_id"));
        return Map.of("id",id,"state","APPROVED");
    }
    /**
     * Operador: novo pedido com o modo e a visibilidade atuais do destino (ensaio passou e agora é real,
     * pedido rejeitado ou vencido). A aprovação anterior não vale para o novo modo.
     */
    @PostMapping("/publications/{id}/request-again")
    Map<String,Object> requestAgain(@PathVariable UUID id) {
        var row=lock(id);
        String state=(String)row.get("state");
        boolean expired=row.get("approval_id")!=null && !db.queryForList("SELECT 1 FROM approval_request WHERE id=? AND (status='EXPIRED' OR (status='PENDING' AND expires_at<=clock_timestamp()))",row.get("approval_id")).isEmpty();
        if(!(Set.of("REHEARSED","REJECTED","FAILED","NEEDS_HUMAN").contains(state) || ("WAITING_APPROVAL".equals(state) && expired))) throw conflict();
        var pkg=db.queryForMap("SELECT k.version,p.status,p.version AS pv FROM production_package k JOIN content_project p ON p.id=k.project_id WHERE k.id=?",row.get("package_id"));
        if(!"VIDEO_APPROVED".equals(pkg.get("status")) || !pkg.get("version").equals(pkg.get("pv"))) throw conflict();
        var d=db.queryForMap("SELECT enabled,mode,visibility FROM publication_destination WHERE code=?",row.get("destination"));
        if(!Boolean.TRUE.equals(d.get("enabled"))) throw new ResponseStatusException(HttpStatus.CONFLICT,"Destino desligado");
        if(row.get("approval_id")!=null) db.update("UPDATE approval_request SET status='EXPIRED' WHERE id=? AND status='PENDING'",row.get("approval_id"));
        String mode=(String)d.get("mode");
        UUID approval="LIVE".equals(mode)?newApproval((UUID)row.get("project_id"),(Integer)pkg.get("version"),id):null;
        db.update("UPDATE publication SET mode=?,visibility=?,approval_id=?,state=?,lease_id=NULL,lease_until=NULL,attempt_ref=NULL,last_error=NULL,updated_at=now() WHERE id=?",
            mode,d.get("visibility"),approval,approval==null?"APPROVED":"WAITING_APPROVAL",id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PUBLICATION_REQUESTED_AGAIN')",row.get("project_id"));
        var out=new LinkedHashMap<String,Object>(); out.put("id",id); out.put("mode",mode); out.put("approvalId",approval);
        out.put("state",approval==null?"APPROVED":"WAITING_APPROVAL");
        return out;
    }
    record Reconcile(@NotNull @Pattern(regexp="publicado|nao_publicado") String status,@Size(max=300) String remoteId,@Size(max=1000) String url) {}
    /** Operador confere na plataforma o que aconteceu com um envio de estado desconhecido. */
    @PostMapping("/publications/{id}/reconcile")
    Map<String,Object> reconcile(@PathVariable UUID id,@Valid @RequestBody Reconcile request) {
        var row=lock(id);
        if(!"UNKNOWN".equals(row.get("state"))) throw conflict();
        if("publicado".equals(request.status())) {
            require(request.url()!=null && request.url().startsWith("https://"));
            db.update("UPDATE publication SET state='PUBLISHED',remote_id=?,remote_url=?,published_at=now(),updated_at=now() WHERE id=?",request.remoteId(),request.url(),id);
        } else {
            db.update("UPDATE publication SET state='APPROVED',lease_id=NULL,lease_until=NULL,updated_at=now() WHERE id=?",id);
        }
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,?)",row.get("project_id"),"PUBLICATION_RECONCILED");
        return Map.of("id",id,"state","publicado".equals(request.status())?"PUBLISHED":"APPROVED");
    }

    /** Lease vencido no meio de uma publicação: o envio pode ter acontecido. Vira UNKNOWN e avisa; nunca volta à fila. */
    @Scheduled(fixedDelayString="${ARARA_PUBLICATION_SWEEP_MS:60000}")
    void sweep() {
        for(var row:db.queryForList("UPDATE publication SET state='UNKNOWN',last_error='LEASE_VENCIDO',updated_at=now() WHERE state='PUBLISHING' AND lease_until<clock_timestamp() RETURNING id,project_id,destination,lease_id")) {
            UUID id=(UUID)row.get("id");
            db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PUBLICATION_UNKNOWN')",row.get("project_id"));
            ProductionController.alert(db,"publication:"+id+":"+row.get("lease_id"),(UUID)row.get("project_id"),
                "⚠️ O publicador parou de responder durante a publicação em "+NAMES.get((String)row.get("destination"))+". Não sei se foi publicada; não vou repetir sozinho."+
                "\nConfira na plataforma e informe: POST /publications/"+id+"/reconcile.");
        }
    }
}
