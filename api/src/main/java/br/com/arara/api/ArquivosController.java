package br.com.arara.api;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.constraints.Pattern;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.*;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.util.*;

/**
 * Arquivos de vídeo por usuário (marco 069): o worker envia o vídeo final aprovado (streaming), o usuário lista, baixa e exclui.
 * O disco só recebe nomes montados aqui (UUID e prefixo do SHA-256), nunca texto do cliente.
 */
@RestController
class ArquivosController {
    static final long MAX_BYTES = 1L << 30;
    private final JdbcTemplate db;
    private final Path base;

    ArquivosController(JdbcTemplate db, @Value("${ARARA_FILES_DIR:./arquivos}") String dir) throws IOException {
        this.db = db;
        this.base = Path.of(dir).toAbsolutePath().normalize();
        Files.createDirectories(base.resolve(".tmp"));
    }

    private Path resolver(String caminho) {
        Path p = base.resolve(caminho).normalize();
        if (!p.startsWith(base)) throw new IllegalStateException("Caminho fora da pasta de arquivos");
        return p;
    }

    private static boolean dono(Principal p, Object owner) {
        if (p.isService()) return true;
        return owner == null ? p.isAdmin() : owner.equals(p.userId());
    }

    // ---------- worker ----------

    @PutMapping(value = "/api/v1/production-packages/{id}/final-file", consumes = "video/mp4")
    Map<String, Object> receber(@PathVariable UUID id, @RequestParam @Pattern(regexp = "[a-f0-9]{64}") String sha256, HttpServletRequest req) throws Exception {
        var rows = db.queryForList("""
            SELECT f.sha256,f.bytes,k.project_id,p.owner_id FROM package_final f
            JOIN production_package k ON k.id=f.package_id JOIN content_project p ON p.id=k.project_id WHERE f.package_id=?""", id);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.CONFLICT, "O vídeo final deste pacote ainda não foi aprovado e entregue");
        var r = rows.getFirst();
        if (!sha256.equals(r.get("sha256"))) throw new ResponseStatusException(HttpStatus.CONFLICT, "SHA-256 diferente do arquivo aprovado");
        if (!db.queryForList("SELECT 1 FROM user_file WHERE package_id=? AND tipo='VIDEO_FINAL' AND excluido_em IS NULL", id).isEmpty())
            return Map.of("replayed", true);
        long bytes = ((Number) r.get("bytes")).longValue(), declarado = req.getContentLengthLong();
        if (declarado != bytes || bytes > MAX_BYTES) throw new ResponseStatusException(HttpStatus.CONFLICT, "Tamanho diferente do arquivo aprovado");
        Object owner = r.get("owner_id");
        if (owner != null) {
            long usados = db.queryForObject("SELECT coalesce(sum(bytes),0) FROM user_file WHERE user_id=? AND excluido_em IS NULL", Long.class, owner);
            long cota = db.queryForObject("SELECT quota_bytes FROM app_user WHERE id=?", Long.class, owner);
            if (usados + bytes > cota) throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE, "COTA_EXCEDIDA: sem espaço para guardar este vídeo");
        }
        Path tmp = Files.createTempFile(base.resolve(".tmp"), "up-", ".part");
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            long lidos;
            try (InputStream in = new DigestInputStream(req.getInputStream(), md); var out = Files.newOutputStream(tmp)) { lidos = in.transferTo(out); }
            if (lidos != bytes || !HexFormat.of().formatHex(md.digest()).equals(sha256))
                throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY, "Conteúdo não confere com o tamanho e o SHA-256 informados");
            String rel = (owner == null ? "sem-dono" : owner.toString()) + "/" + id + "/video-" + sha256.substring(0, 8) + ".mp4";
            Path destino = resolver(rel);
            Files.createDirectories(destino.getParent());
            Files.move(tmp, destino, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
            try {
                db.update("INSERT INTO user_file(user_id,project_id,package_id,tipo,bytes,sha256,caminho) VALUES(?,?,?,'VIDEO_FINAL',?,?,?)", owner, r.get("project_id"), id, bytes, sha256, rel);
            } catch (org.springframework.dao.DuplicateKeyException e) { return Map.of("replayed", true); }
            return Map.of("replayed", false, "bytes", bytes);
        } finally {
            Files.deleteIfExists(tmp);
        }
    }

    /**
     * Vídeo montado pelo editor (marco 098): o worker envia o arquivo em qualidade total, em streaming, enquanto o job está RUNNING.
     * Guarda em Arquivos do dono do projeto (cota), substituindo a exportação anterior do mesmo pacote.
     */
    @PutMapping(value = "/api/v1/editor/jobs/{id}/final-file", consumes = "video/mp4")
    Map<String, Object> receberEditado(@PathVariable UUID id, @RequestParam @Pattern(regexp = "[a-f0-9]{64}") String sha256,
                                       @RequestAttribute(Principal.ATRIBUTO) Principal who, HttpServletRequest req) throws Exception {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        var rows = db.queryForList("""
            SELECT j.package_id,k.project_id,p.owner_id FROM edit_job j JOIN production_package k ON k.id=j.package_id
            JOIN content_project p ON p.id=k.project_id WHERE j.id=? AND j.state='RUNNING'""", id);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.CONFLICT, "A montagem não está em andamento");
        var r = rows.getFirst();
        long bytes = req.getContentLengthLong();
        if (bytes <= 0 || bytes > MAX_BYTES) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Tamanho do arquivo inválido");
        Object owner = r.get("owner_id");
        UUID pacote = (UUID) r.get("package_id");
        if (owner != null) {
            long usados = db.queryForObject("SELECT coalesce(sum(bytes),0) FROM user_file WHERE user_id=? AND excluido_em IS NULL AND NOT (package_id=? AND tipo='VIDEO_EDITADO')", Long.class, owner, pacote);
            long cota = db.queryForObject("SELECT quota_bytes FROM app_user WHERE id=?", Long.class, owner);
            if (usados + bytes > cota) throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE, "COTA_EXCEDIDA: sem espaço para guardar o vídeo montado; exclua arquivos antigos em Arquivos");
        }
        Path tmp = Files.createTempFile(base.resolve(".tmp"), "ed-", ".part");
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            long lidos;
            try (InputStream in = new DigestInputStream(req.getInputStream(), md); var out = Files.newOutputStream(tmp)) { lidos = in.transferTo(out); }
            if (lidos != bytes || !HexFormat.of().formatHex(md.digest()).equals(sha256))
                throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY, "Conteúdo não confere com o tamanho e o SHA-256 informados");
            String rel = (owner == null ? "sem-dono" : owner.toString()) + "/" + pacote + "/editado-" + sha256.substring(0, 8) + ".mp4";
            Path destino = resolver(rel);
            Files.createDirectories(destino.getParent());
            var antigos = db.queryForList("SELECT id,caminho FROM user_file WHERE package_id=? AND tipo='VIDEO_EDITADO' AND excluido_em IS NULL", pacote);
            db.update("UPDATE user_file SET excluido_em=now() WHERE package_id=? AND tipo='VIDEO_EDITADO' AND excluido_em IS NULL", pacote);
            Files.move(tmp, destino, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
            UUID arquivo = db.queryForObject("INSERT INTO user_file(user_id,project_id,package_id,tipo,bytes,sha256,caminho) VALUES(?,?,?,'VIDEO_EDITADO',?,?,?) RETURNING id",
                UUID.class, owner, r.get("project_id"), pacote, bytes, sha256, rel);
            db.update("UPDATE edit_job SET file_id=? WHERE id=?", arquivo, id);
            for (var a : antigos) if (!rel.equals(a.get("caminho"))) Files.deleteIfExists(resolver((String) a.get("caminho")));
            return Map.of("arquivoId", arquivo, "bytes", bytes);
        } finally {
            Files.deleteIfExists(tmp);
        }
    }

    // ---------- painel ----------

    @GetMapping("/api/v1/dashboard/files")
    Map<String, Object> listar(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        String filtro = who.isService() ? "TRUE" : who.isAdmin() ? "(f.user_id=? OR f.user_id IS NULL)" : "f.user_id=?";
        Object[] args = who.isService() ? new Object[0] : new Object[]{who.userId()};
        var itens = db.queryForList("""
            SELECT f.id,f.tipo,f.bytes,f.sha256,f.criado_em AS "criadoEm",f.project_id AS "projectId",f.package_id AS "packageId",left(c.topic,120) AS topic,
              k.package #>> '{roteiro,titulo}' AS titulo,
              EXISTS(SELECT 1 FROM publication u WHERE u.package_id=f.package_id AND u.state IN ('WAITING_APPROVAL','APPROVED','PUBLISHING')) AS "emPublicacao"
            FROM user_file f JOIN content_project c ON c.id=f.project_id JOIN production_package k ON k.id=f.package_id
            WHERE f.excluido_em IS NULL""" + " AND " + filtro + " ORDER BY f.criado_em DESC LIMIT 200", args);
        long usados = itens.stream().mapToLong(i -> ((Number) i.get("bytes")).longValue()).sum();
        Long cota = who.isService() ? null : db.queryForObject("SELECT quota_bytes FROM app_user WHERE id=?", Long.class, who.userId());
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("items", itens); out.put("usadosBytes", usados); out.put("cotaBytes", cota);
        return out;
    }

    private Map<String, Object> arquivo(UUID id, Principal who) {
        var rows = db.queryForList("SELECT f.id,f.user_id,f.package_id,f.project_id,f.sha256,f.caminho,f.bytes FROM user_file f WHERE f.id=? AND f.excluido_em IS NULL", id);
        if (rows.isEmpty() || !dono(who, rows.getFirst().get("user_id"))) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return rows.getFirst();
    }

    @GetMapping("/api/v1/dashboard/files/{id}/download")
    ResponseEntity<Resource> baixar(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        var f = arquivo(id, who);
        Path p = resolver((String) f.get("caminho"));
        if (!Files.isRegularFile(p)) throw new ResponseStatusException(HttpStatus.GONE, "O arquivo não está mais no armazenamento");
        // Resource: o Spring atende Range (retomada e player) sozinho.
        return ResponseEntity.ok().contentType(MediaType.parseMediaType("video/mp4"))
            .header(HttpHeaders.CONTENT_DISPOSITION, ContentDisposition.attachment().filename("arara-" + ((String) f.get("sha256")).substring(0, 8) + ".mp4").build().toString())
            .header("X-Content-Type-Options", "nosniff").header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .body(new FileSystemResource(p));
    }

    @DeleteMapping("/api/v1/dashboard/files/{id}")
    Map<String, Object> excluir(@PathVariable UUID id, @RequestParam(defaultValue = "false") boolean confirmar, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws IOException {
        if (!confirmar) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Confirme a exclusão (confirmar=true): é irreversível");
        var f = arquivo(id, who);
        if (Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM publication WHERE package_id=? AND state IN ('WAITING_APPROVAL','APPROVED','PUBLISHING'))", Boolean.class, f.get("package_id"))))
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Há publicação pendente ou em andamento deste vídeo; aguarde ou rejeite antes de excluir");
        int n = db.update("UPDATE user_file SET excluido_em=now() WHERE id=? AND excluido_em IS NULL", id);
        if (n == 1) {
            Files.deleteIfExists(resolver((String) f.get("caminho")));
            db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'FILE_DELETED')", f.get("project_id"));
        }
        return Map.of("id", id, "excluido", n == 1, "bytesLiberados", f.get("bytes"));
    }
}
