package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;

/**
 * Editor de vídeo (marco 093). O usuário edita uma lista de decisões (EDL) sobre a placa 3D já renderizada; exportar vira
 * um job que o worker audiovisual resolve com ffmpeg (sem IA, sem Blender). Rotas do painel em /dashboard (dono do projeto);
 * rotas do worker em /editor (só token de serviço).
 */
@RestController
@RequestMapping("/api/v1")
class EditorController {
    static final int MAX_EDL_BYTES = 64 * 1024;
    static final int MAX_PREVIEW_BYTES = 12 * 1024 * 1024;
    static final int MAX_TENTATIVAS = 3;
    private final JdbcTemplate db;
    private final Acesso acesso;
    private final ObjectMapper json;
    private final java.math.BigDecimal tetoVideo;

    EditorController(JdbcTemplate db, Acesso acesso, ObjectMapper json,
                     @org.springframework.beans.factory.annotation.Value("${ARARA_IA_TETO_VIDEO_USD:12}") java.math.BigDecimal tetoVideo) {
        this.db = db; this.acesso = acesso; this.json = json; this.tetoVideo = tetoVideo;
    }

    private int rodadasUsadas(UUID projeto) {
        return db.queryForObject("SELECT count(*) FROM edit_correcao WHERE project_id=? AND estado<>'REJEITADA'", Integer.class, projeto);
    }

    /** Rodadas de correção do projeto com pedidos e custo já como JSON. */
    private List<Map<String, Object>> correcoes(UUID projeto) throws Exception {
        Correcao3D.devolverVencidas(db, projeto);
        var out = new ArrayList<Map<String, Object>>();
        for (var r : Correcao3D.listar(db, projeto)) {
            var m = new LinkedHashMap<String, Object>(r);
            m.put("pedidos", json.readTree((String) r.get("pedidos")));
            m.put("custo", r.get("custo") == null ? null : json.readTree((String) r.get("custo")));
            out.add(m);
        }
        return out;
    }

    /** Estado das rodadas mesmo quando a versão atual ainda não foi produzida (correção em andamento). */
    @GetMapping("/dashboard/projects/{id}/edicao/correcoes")
    Map<String, Object> listarCorrecoes(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        acesso.exigirProjeto(who, id);
        return Map.of("correcoes", correcoes(id), "rodadasUsadas", rodadasUsadas(id), "rodadasMax", MAX_RODADAS);
    }

    /** Pacote da versão atual do projeto, a duração do vídeo e se existe placa para editar. */
    private Map<String, Object> pacote(UUID projeto) {
        var rows = db.queryForList("""
            SELECT k.id, COALESCE((k.result #>> '{metadados,duracao_s}')::numeric, 0)::float8 AS duracao,
                   jsonb_path_exists(k.result, '$.**.placa') AS placa
            FROM production_package k JOIN content_project p ON p.id=k.project_id AND p.version=k.version
            WHERE p.id=? AND k.state IN ('PRODUCED','PRODUCED_PARTIAL')""", projeto);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.CONFLICT, "O vídeo ainda não foi produzido");
        return rows.getFirst();
    }

    private static String hash(String normalizado) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(normalizado.getBytes(StandardCharsets.UTF_8)));
    }

    /** JSON canônico (chaves ordenadas), para o mesmo conteúdo dar sempre o mesmo hash. */
    private String canonico(JsonNode n) throws Exception {
        return json.writer().with(com.fasterxml.jackson.databind.SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS)
            .writeValueAsString(json.treeToValue(n, Object.class));
    }

    @GetMapping("/dashboard/projects/{id}/edicao")
    Map<String, Object> ler(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        acesso.exigirProjeto(who, id);
        var k = pacote(id);
        UUID pid = (UUID) k.get("id");
        var out = new LinkedHashMap<String, Object>();
        out.put("packageId", pid);
        out.put("duracao", k.get("duracao"));
        out.put("temPlaca", k.get("placa"));
        var d = db.queryForList("SELECT edl::text AS edl, edl_hash AS hash, updated_at AS \"atualizadoEm\" FROM edit_decision WHERE package_id=?", pid);
        out.put("edl", d.isEmpty() ? json.readTree("{\"versao\":1,\"itens\":[]}") : json.readTree((String) d.getFirst().get("edl")));
        out.put("hash", d.isEmpty() ? null : d.getFirst().get("hash"));
        var j = db.queryForList("""
            SELECT id, edl_hash AS hash, state, attempts, error, bytes, (preview IS NOT NULL) AS "temVideo",
                   (SELECT f.id FROM user_file f WHERE f.id=edit_job.file_id AND f.excluido_em IS NULL) AS "arquivoId", updated_at AS "atualizadoEm"
            FROM edit_job WHERE package_id=? ORDER BY updated_at DESC LIMIT 5""", pid);
        out.put("jobs", j);
        out.put("marcadores", db.queryForList("""
            SELECT id, t_ms AS "tMs", texto, camada, estado, rodada FROM edit_marker WHERE package_id=? ORDER BY t_ms, created_at LIMIT 200""", pid));
        out.put("correcoes", correcoes(id));
        out.put("rodadasUsadas", rodadasUsadas(id));
        out.put("rodadasMax", MAX_RODADAS);
        var m = db.queryForList("SELECT conteudo::text FROM edit_midia WHERE package_id=?", String.class, pid);
        out.put("midia", m.isEmpty() ? null : json.readTree(m.getFirst()));
        return out;
    }

    static final int MAX_RODADAS = 2;
    static final int MAX_MARCADORES = 100;
    record Marcador(@jakarta.validation.constraints.Min(0) @jakarta.validation.constraints.Max(3600000) int tMs,
                    @jakarta.validation.constraints.NotBlank @jakarta.validation.constraints.Size(max = 300) String texto,
                    @jakarta.validation.constraints.Min(1) @jakarta.validation.constraints.Max(3) int camada) {}

    /** Marca um ponto da timeline. Camada 1: ajuste de edição; camada 3: pedido de correção no 3D (a camada 2 ainda não existe). */
    @PostMapping("/dashboard/projects/{id}/edicao/marcadores") @Transactional
    Map<String, Object> marcar(@PathVariable UUID id, @jakarta.validation.Valid @RequestBody Marcador m, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        acesso.exigirProjeto(who, id);
        if (m.camada() == 2) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "A camada 2 (correção de cena por parâmetros) ainda não existe");
        var k = pacote(id);
        UUID pid = (UUID) k.get("id");
        if (db.queryForObject("SELECT count(*) FROM edit_marker WHERE package_id=?", Integer.class, pid) >= MAX_MARCADORES)
            throw new ResponseStatusException(HttpStatus.CONFLICT, "No máximo " + MAX_MARCADORES + " marcadores por vídeo");
        if (m.tMs() > ((Number) k.get("duracao")).doubleValue() * 1000 + 500) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Marcador depois do fim do vídeo");
        UUID novo = UUID.randomUUID();
        db.update("INSERT INTO edit_marker(id,package_id,t_ms,texto,camada,created_by) VALUES(?,?,?,?,?,?)", novo, pid, m.tMs(), m.texto().strip(), m.camada(), who.userId());
        return Map.of("id", novo);
    }

    record Estado(@jakarta.validation.constraints.Pattern(regexp = "ABERTO|APLICADO|IGNORADO") String estado) {}

    @PutMapping("/dashboard/projects/{id}/edicao/marcadores/{marcador}")
    Map<String, Object> estadoMarcador(@PathVariable UUID id, @PathVariable UUID marcador, @jakarta.validation.Valid @RequestBody Estado e, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        acesso.exigirProjeto(who, id);
        int n = db.update("""
            UPDATE edit_marker SET estado=? WHERE id=? AND estado<>'ENVIADO'
              AND package_id IN (SELECT k.id FROM production_package k WHERE k.project_id=?)""", e.estado(), marcador, id);
        if (n == 0) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return Map.of("id", marcador, "estado", e.estado());
    }

    @DeleteMapping("/dashboard/projects/{id}/edicao/marcadores/{marcador}")
    Map<String, Object> apagarMarcador(@PathVariable UUID id, @PathVariable UUID marcador, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        acesso.exigirProjeto(who, id);
        int n = db.update("DELETE FROM edit_marker WHERE id=? AND estado<>'ENVIADO' AND package_id IN (SELECT k.id FROM production_package k WHERE k.project_id=?)", marcador, id);
        if (n == 0) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return Map.of("id", marcador);
    }

    /**
     * Junta os marcadores abertos de camada 3 numa rodada de correção do 3D (máximo 2 por vídeo, contadas no projeto).
     * Corrigir a cena usa IA e um novo render, então nada roda sem o OK: a rodada vira um pedido de aprovação CORRECAO_3D
     * no WhatsApp com o custo estimado (Correcao3D). Aprovada, nasce a versão seguinte; rejeitada ou vencida, volta.
     */
    @PostMapping("/dashboard/projects/{id}/edicao/correcoes") @Transactional
    Map<String, Object> pedirCorrecoes(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        acesso.exigirProjeto(who, id);
        var proj = db.queryForMap("SELECT version FROM content_project WHERE id=? FOR UPDATE", id);
        var k = pacote(id);
        UUID pid = (UUID) k.get("id");
        Correcao3D.devolverVencidas(db, id);
        if (db.queryForObject("SELECT EXISTS(SELECT 1 FROM edit_correcao WHERE project_id=? AND estado='AGUARDANDO_APROVACAO')", Boolean.class, id))
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Já existe uma correção aguardando a sua aprovação no WhatsApp");
        int usadas = rodadasUsadas(id);
        if (usadas >= MAX_RODADAS) throw new ResponseStatusException(HttpStatus.CONFLICT, "As " + MAX_RODADAS + " rodadas de correção deste vídeo já foram usadas");
        var abertos = db.queryForList("SELECT id, t_ms, texto FROM edit_marker WHERE package_id=? AND camada=3 AND estado='ABERTO' ORDER BY t_ms", pid);
        if (abertos.isEmpty()) throw new ResponseStatusException(HttpStatus.CONFLICT, "Nenhum marcador de correção no 3D está aberto");
        int rodada = usadas + 1;
        var pedidos = new ArrayList<Map<String, Object>>();
        for (var a : abertos) pedidos.add(Map.of("tMs", ((Number) a.get("t_ms")).intValue(), "texto", a.get("texto")));
        var custo = Correcao3D.estimar(db, pid, tetoVideo);
        // A 1ª rodada é incluída no vídeo; da 2ª em diante gasta 1 crédito (volta se a correção for recusada ou vencer).
        int creditos = rodada >= 2 ? 1 : 0;
        UUID plano = creditos > 0 ? acesso.consumirCreditos(who, creditos) : null;
        custo.put("creditos", creditos);
        UUID cid = UUID.randomUUID(), approval = UUID.randomUUID();
        db.update("INSERT INTO approval_request(id,project_id,project_version,status,expires_at,kind) VALUES(?,?,?,'PENDING',now()+interval '24 hours','CORRECAO_3D')",
            approval, id, proj.get("version"));
        db.update("INSERT INTO edit_correcao(id,package_id,project_id,rodada,pedidos,created_by,approval_id,estado,custo_estimado,creditos_debitados,entitlement_id) VALUES(?,?,?,?,?::jsonb,?,?,'AGUARDANDO_APROVACAO',?::jsonb,?,?)",
            cid, pid, id, rodada, json.writeValueAsString(pedidos), who.userId(), approval, json.writeValueAsString(custo), plano == null ? 0 : creditos, plano);
        db.update("UPDATE edit_marker SET estado='ENVIADO', rodada=? WHERE package_id=? AND camada=3 AND estado='ABERTO'", rodada, pid);
        db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_APPROVAL',?,jsonb_build_object('approval_id',?::text,'project_id',?::text))",
            UUID.randomUUID(), "approval:" + approval, approval, id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'EDIT_CORRECTION_REQUESTED')", id);
        return Map.of("rodada", rodada, "pedidos", pedidos.size(), "restantes", MAX_RODADAS - rodada, "approvalId", approval, "custo", custo, "estado", "AGUARDANDO_APROVACAO");
    }

    /** Guarda o rascunho (sem exportar). O corpo é a EDL; recusada com a lista de problemas se inválida. */
    @PutMapping("/dashboard/projects/{id}/edicao") @Transactional
    Map<String, Object> gravar(@PathVariable UUID id, @RequestBody String corpo, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        acesso.exigirProjeto(who, id);
        if (corpo.getBytes(StandardCharsets.UTF_8).length > MAX_EDL_BYTES) throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE);
        var k = pacote(id);
        JsonNode edl = lerEdl(corpo, ((Number) k.get("duracao")).doubleValue());
        UUID pid = (UUID) k.get("id");
        String h = hash(canonico(edl));
        db.update("""
            INSERT INTO edit_decision(package_id,edl,edl_hash,updated_by) VALUES(?,?::jsonb,?,?)
            ON CONFLICT (package_id) DO UPDATE SET edl=EXCLUDED.edl, edl_hash=EXCLUDED.edl_hash, updated_by=EXCLUDED.updated_by, updated_at=now()""",
            pid, canonico(edl), h, who.userId());
        return Map.of("packageId", pid, "hash", h);
    }

    /** Pede a montagem da EDL gravada. Idempotente: a mesma EDL no mesmo pacote reaproveita o job (e falha volta à fila até 3 vezes). */
    @PostMapping("/dashboard/projects/{id}/edicao/exportar") @Transactional
    Map<String, Object> exportar(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        acesso.exigirProjeto(who, id);
        var k = pacote(id);
        if (!Boolean.TRUE.equals(k.get("placa"))) throw new ResponseStatusException(HttpStatus.CONFLICT, "Este vídeo foi produzido antes do editor: refaça a produção para gerar a placa");
        UUID pid = (UUID) k.get("id");
        var d = db.queryForList("SELECT edl::text AS edl, edl_hash AS hash FROM edit_decision WHERE package_id=?", pid);
        if (d.isEmpty()) throw new ResponseStatusException(HttpStatus.CONFLICT, "Salve a edição antes de exportar");
        String h = (String) d.getFirst().get("hash");
        UUID novo = UUID.randomUUID();
        int n = db.update("INSERT INTO edit_job(id,package_id,edl_hash,edl) VALUES(?,?,?,?::jsonb) ON CONFLICT (package_id,edl_hash) DO NOTHING",
            novo, pid, h, d.getFirst().get("edl"));
        var job = db.queryForList("SELECT id,state,attempts FROM edit_job WHERE package_id=? AND edl_hash=? FOR UPDATE", pid, h).getFirst();
        boolean reenfileirado = false;
        if (n == 0 && "FAILED".equals(job.get("state")) && (Integer) job.get("attempts") < MAX_TENTATIVAS) {
            db.update("UPDATE edit_job SET state='PENDING', error=NULL, updated_at=now() WHERE id=?", job.get("id"));
            reenfileirado = true;
        }
        return Map.of("jobId", job.get("id"), "state", reenfileirado || n == 1 ? "PENDING" : job.get("state"), "reaproveitado", n == 0 && !reenfileirado);
    }

    /** Vídeo editado (360p) da última exportação concluída ou de um job específico. */
    @GetMapping(value = "/dashboard/projects/{id}/edicao/video", produces = "video/mp4")
    ResponseEntity<byte[]> video(@PathVariable UUID id, @RequestParam(required = false) UUID job, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        acesso.exigirProjeto(who, id);
        var rows = db.queryForList("""
            SELECT j.preview, j.edl_hash FROM edit_job j JOIN production_package k ON k.id=j.package_id
            JOIN content_project p ON p.id=k.project_id AND p.version=k.version
            WHERE p.id=? AND j.state='DONE' AND j.preview IS NOT NULL AND (?::uuid IS NULL OR j.id=?::uuid)
            ORDER BY j.updated_at DESC LIMIT 1""", id, job, job);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return ResponseEntity.ok().contentType(MediaType.parseMediaType("video/mp4"))
            .header(HttpHeaders.ETAG, "\"" + rows.getFirst().get("edl_hash") + "\"")
            .header(HttpHeaders.CACHE_CONTROL, "private, max-age=3600").body((byte[]) rows.getFirst().get("preview"));
    }

    @GetMapping("/dashboard/musicas")
    Map<String, Object> musicas(@RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        var c = db.queryForList("SELECT conteudo::text FROM editor_catalogo WHERE id=1", String.class);
        return Map.of("catalogo", c.isEmpty() ? json.readTree("{\"musicas\":[],\"efeitos\":[]}") : json.readTree(c.getFirst()));
    }

    private JsonNode lerEdl(String corpo, double duracao) throws Exception {
        JsonNode edl;
        try { edl = json.readTree(corpo); } catch (Exception e) { throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "JSON inválido"); }
        var problemas = EdlValidador.validar(edl, duracao);
        if (!problemas.isEmpty()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, String.join("; ", problemas.subList(0, Math.min(8, problemas.size()))));
        return edl;
    }

    // ---- Rotas do worker (token de serviço) ----

    /** Reserva o próximo job (ou um com a reserva vencida). 204 se não há. */
    @PostMapping("/editor/jobs/next") @Transactional
    ResponseEntity<Map<String, Object>> proximo(@RequestParam(defaultValue = "worker") String worker, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        var rows = db.queryForList("""
            SELECT j.id, j.package_id, j.edl::text AS edl, j.edl_hash AS hash,
                   COALESCE((k.result #>> '{metadados,duracao_s}')::numeric, 0)::float8 AS duracao
            FROM edit_job j JOIN production_package k ON k.id=j.package_id
            WHERE j.state='PENDING' OR (j.state='RUNNING' AND j.lease_until < now())
            ORDER BY j.created_at LIMIT 1 FOR UPDATE OF j SKIP LOCKED""");
        if (rows.isEmpty()) return ResponseEntity.noContent().build();
        var r = rows.getFirst();
        db.update("UPDATE edit_job SET state='RUNNING', attempts=attempts+1, lease_until=now()+interval '10 minutes', worker_id=?, updated_at=now() WHERE id=?",
            worker.substring(0, Math.min(80, worker.length())), r.get("id"));
        var out = new LinkedHashMap<String, Object>();
        out.put("jobId", r.get("id")); out.put("packageId", r.get("package_id")); out.put("hash", r.get("hash"));
        out.put("duracao", r.get("duracao")); out.put("edl", json.readTree((String) r.get("edl")));
        return ResponseEntity.ok(out);
    }

    /** O vídeo editado em 360p para o player do painel. */
    @PutMapping(value = "/editor/jobs/{id}/video", consumes = "video/mp4")
    Map<String, Object> enviarVideo(@PathVariable UUID id, @RequestBody byte[] conteudo, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        if (conteudo.length == 0 || conteudo.length > MAX_PREVIEW_BYTES) throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        int n = db.update("UPDATE edit_job SET preview=?, updated_at=now() WHERE id=? AND state='RUNNING'", conteudo, id);
        if (n == 0) throw new ResponseStatusException(HttpStatus.CONFLICT);
        return Map.of("id", id, "bytes", conteudo.length);
    }

    record Resultado(boolean ok, String erro, Long bytes) {}

    @PostMapping("/editor/jobs/{id}/result")
    Map<String, Object> resultado(@PathVariable UUID id, @RequestBody Resultado r, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        String erro = r.erro() == null ? null : r.erro().substring(0, Math.min(500, r.erro().length()));
        int n = r.ok()
            ? db.update("UPDATE edit_job SET state='DONE', error=NULL, bytes=?, lease_until=NULL, updated_at=now() WHERE id=? AND state='RUNNING' AND preview IS NOT NULL", r.bytes(), id)
            : db.update("UPDATE edit_job SET state='FAILED', error=?, lease_until=NULL, updated_at=now() WHERE id=? AND state='RUNNING'", erro, id);
        if (n == 0) throw new ResponseStatusException(HttpStatus.CONFLICT);
        return Map.of("id", id, "state", r.ok() ? "DONE" : "FAILED");
    }

    /** O worker publica as músicas e efeitos disponíveis (metadados). */
    @PutMapping("/editor/catalogo")
    Map<String, Object> catalogo(@RequestBody JsonNode corpo, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        String txt = json.writeValueAsString(corpo);
        if (txt.length() > 100_000) throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE);
        db.update("INSERT INTO editor_catalogo(id,conteudo) VALUES(1,?::jsonb) ON CONFLICT (id) DO UPDATE SET conteudo=EXCLUDED.conteudo, atualizado_em=now()", txt);
        return Map.of("ok", true);
    }

    static final int MAX_BLOCOS = 400, MAX_PICOS = 6000;

    /** O worker publica os blocos de legenda, os trechos de fala e os picos da narração de um pacote (idempotente). */
    @PutMapping("/editor/midia/{pid}")
    Map<String, Object> midia(@PathVariable UUID pid, @RequestBody JsonNode corpo, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        var legendas = corpo.path("legendas");
        var fala = corpo.path("fala");
        var picos = corpo.path("picos").path("dados");
        if (!legendas.isArray() || legendas.size() > MAX_BLOCOS || !fala.isArray() || fala.size() > MAX_BLOCOS || !picos.isArray() || picos.size() > MAX_PICOS)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Mídia inválida");
        for (var b : legendas) {
            if (!b.path("ini").isNumber() || !b.path("fim").isNumber() || !b.path("texto").isTextual() || b.path("texto").asText().length() > 200 || b.path("fim").asDouble() < b.path("ini").asDouble())
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Bloco de legenda inválido");
        }
        for (var f : fala) if (!f.isArray() || f.size() != 2 || !f.get(0).isNumber() || !f.get(1).isNumber()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Trecho de fala inválido");
        for (var v : picos) if (!v.isInt() || v.asInt() < 0 || v.asInt() > 100) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Pico inválido");
        if (db.queryForObject("SELECT count(*) FROM production_package WHERE id=?", Integer.class, pid) == 0) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        String txt = json.writeValueAsString(corpo);
        if (txt.length() > 120_000) throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE);
        db.update("INSERT INTO edit_midia(package_id,conteudo) VALUES(?,?::jsonb) ON CONFLICT (package_id) DO UPDATE SET conteudo=EXCLUDED.conteudo, atualizado_em=now()", pid, txt);
        return Map.of("ok", true);
    }
}
