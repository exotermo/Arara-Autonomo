package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ClassPathResource;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.*;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.sql.Timestamp;
import java.text.Normalizer;
import java.time.Duration;
import java.util.*;

/**
 * Acervo do painel (marco 111, `#/presets/acervo`): os bonecos, cenários e objetos que a esteira sabe montar
 * (`resources/acervo/acervo.json`, gerado por producao-audiovisual/ferramentas/exportar_acervo.py) e os modelos que o
 * cliente envia (.glb 3D, .png/.svg 2D).
 * - O envio é o arquivo cru no corpo, checado na hora ({@link AnaliseModelo}). 2D aprovado já fica PRONTO (a miniatura é
 *   o próprio arquivo); 3D aprovado fica ANALISANDO até o serviço de miniaturas (no host, com Blender) mandar o render.
 * - Arquivos em ARARA_FILES_DIR/modelos/<usuario>/, contando na cota do cliente.
 */
@RestController
class AcervoController {
    static final int MAX_MODELOS = 20;
    static final long MAX_BYTES_3D = 30L * 1024 * 1024, MAX_BYTES_2D = 5L * 1024 * 1024, MAX_MINIATURA = 1024 * 1024;
    private static final List<String> MOTORES_3D = List.of("3d_cartoon", "3d_explicativo", "lowpoly_quiz");
    private final JdbcTemplate db;
    private final ObjectMapper json;
    private final Path base;
    private final ObjectNode sistema;
    private final Set<String> categorias = new HashSet<>();

    record Edicao(@NotBlank @Size(min = 2, max = 60) String nome, @NotBlank @Pattern(regexp = "[a-z_]{2,32}") String categoria) {}
    record Recusa(@NotBlank @Size(max = 300) String erro) {}

    AcervoController(JdbcTemplate db, ObjectMapper json, @Value("${ARARA_FILES_DIR:./arquivos}") String dir) throws IOException {
        this.db = db;
        this.json = json;
        this.base = Path.of(dir).toAbsolutePath().normalize();
        Files.createDirectories(base.resolve(".tmp"));
        try (var in = new ClassPathResource("acervo/acervo.json").getInputStream()) { sistema = (ObjectNode) json.readTree(in); }
        sistema.path("categorias").forEach(c -> categorias.add(c.path("slug").asText()));
    }

    // ------------------------------------------------------------------ painel
    @GetMapping("/api/v1/dashboard/acervo")
    ObjectNode acervo(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        UUID u = who.exigirUsuario();
        ObjectNode r = sistema.deepCopy();
        ArrayNode modelos = (ArrayNode) r.get("modelos");
        var meus = db.queryForList("SELECT * FROM modelo_cliente WHERE user_id=? ORDER BY criado_em DESC", u);
        for (var m : meus) modelos.add(modelo(m));
        ObjectNode lim = r.putObject("limites");
        lim.put("maxModelos", MAX_MODELOS).put("usados", meus.size()).put("maxBytes3d", MAX_BYTES_3D).put("maxBytes2d", MAX_BYTES_2D);
        return r;
    }

    @PostMapping(value = "/api/v1/dashboard/acervo/modelos", consumes = {"model/gltf-binary", "image/png", "image/svg+xml"})
    ResponseEntity<Map<String, Object>> enviar(@RequestParam @Size(min = 2, max = 60) String nome, @RequestParam @Pattern(regexp = "[a-z_]{2,32}") String categoria,
                                               @RequestParam(required = false) Boolean direitos, HttpServletRequest req,
                                               @RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        UUID u = who.exigirUsuario();
        if (!Boolean.TRUE.equals(direitos)) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Confirme que você tem os direitos de uso deste arquivo");
        String nomeLimpo = nome.strip().replaceAll("\\s+", " ");
        if (nomeLimpo.length() < 2 || nomeLimpo.codePoints().anyMatch(Character::isISOControl))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Nome inválido");
        if (!categorias.contains(categoria)) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Categoria desconhecida");
        String formato;
        try { formato = AnaliseModelo.formatoPeloTipo(req.getContentType()); }
        catch (IllegalArgumentException e) { throw new ResponseStatusException(HttpStatus.BAD_REQUEST, e.getMessage()); }
        String tipo = formato.equals("glb") ? "3d" : "2d";
        long max = tipo.equals("3d") ? MAX_BYTES_3D : MAX_BYTES_2D, declarado = req.getContentLengthLong();
        if (declarado > max) throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE, "Arquivo grande demais: até " + max / 1024 / 1024 + " MB");
        if (db.queryForObject("SELECT count(*) FROM modelo_cliente WHERE user_id=?", Integer.class, u) >= MAX_MODELOS)
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Você chegou ao limite de " + MAX_MODELOS + " modelos: apague um para enviar outro");
        Path tmp = Files.createTempFile(base.resolve(".tmp"), "modelo-", ".part");
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            long lidos;
            try (InputStream in = new DigestInputStream(req.getInputStream(), md); var out = Files.newOutputStream(tmp)) {
                lidos = in.transferTo(new LimiteSaida(out, max));
            } catch (LimiteSaida.Excedido e) {
                throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE, "Arquivo grande demais: até " + max / 1024 / 1024 + " MB");
            }
            if (lidos == 0) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Arquivo vazio");
            long usados = db.queryForObject("SELECT coalesce(sum(bytes),0) FROM user_file WHERE user_id=? AND excluido_em IS NULL", Long.class, u)
                + db.queryForObject("SELECT coalesce(sum(bytes),0) FROM modelo_cliente WHERE user_id=?", Long.class, u);
            Long cota = db.queryForObject("SELECT quota_bytes FROM app_user WHERE id=?", Long.class, u);
            if (cota != null && usados + lidos > cota) throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE, "COTA_EXCEDIDA: sem espaço para guardar este arquivo");
            AnaliseModelo.Resultado res;
            try { res = AnaliseModelo.analisar(formato, tmp); }
            catch (IllegalArgumentException e) { throw new ResponseStatusException(HttpStatus.BAD_REQUEST, e.getMessage()); }
            UUID id = UUID.randomUUID();
            String rel = "modelos/" + u + "/" + id + "." + formato;
            Path destino = resolver(rel);
            Files.createDirectories(destino.getParent());
            Files.move(tmp, destino, StandardCopyOption.ATOMIC_MOVE);
            String status = !res.ok() ? "RECUSADO" : tipo.equals("2d") ? "PRONTO" : "ANALISANDO";
            String dims = res.dims() == null ? null : json.writeValueAsString(res.dims());
            String sha = HexFormat.of().formatHex(md.digest()), slugBase = "meu_" + slug(nomeLimpo);
            for (int n = 1; ; n++) {
                String s = n == 1 ? slugBase : slugBase.substring(0, Math.min(slugBase.length(), 60)) + "_" + n;
                try {
                    db.update("""
                        INSERT INTO modelo_cliente(id,user_id,slug,nome,categoria,tipo,formato,bytes,sha256,caminho,status,erro,dims,triangulos,direitos_em)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?::jsonb,?,now())""", id, u, s, nomeLimpo, categoria, tipo, formato, lidos, sha, rel, status,
                        res.erro(), dims, res.triangulos());
                    break;
                } catch (DuplicateKeyException e) { if (n > 50) throw e; }
            }
            return ResponseEntity.status(HttpStatus.CREATED).body(Map.of("modelo", modelo(db.queryForMap("SELECT * FROM modelo_cliente WHERE id=?", id))));
        } finally {
            Files.deleteIfExists(tmp);
        }
    }

    @PutMapping("/api/v1/dashboard/acervo/modelos/{id}")
    Map<String, Object> editar(@PathVariable UUID id, @Valid @RequestBody Edicao e, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (!categorias.contains(e.categoria())) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Categoria desconhecida");
        String nome = e.nome().strip().replaceAll("\\s+", " ");
        if (nome.length() < 2) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Nome inválido");
        if (db.update("UPDATE modelo_cliente SET nome=?,categoria=?,atualizado_em=now() WHERE id=? AND user_id=?", nome, e.categoria(), id, who.exigirUsuario()) == 0)
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return Map.of("modelo", modelo(db.queryForMap("SELECT * FROM modelo_cliente WHERE id=?", id)));
    }

    @DeleteMapping("/api/v1/dashboard/acervo/modelos/{id}")
    Map<String, Object> apagar(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws IOException {
        var rows = db.queryForList("DELETE FROM modelo_cliente WHERE id=? AND user_id=? RETURNING caminho,miniatura", id, who.exigirUsuario());
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        for (String k : List.of("caminho", "miniatura")) if (rows.getFirst().get(k) != null) Files.deleteIfExists(resolver((String) rows.getFirst().get(k)));
        return Map.of("apagado", true);
    }

    /** Miniatura de um modelo do cliente (só o dono): o render do 3D ou o próprio arquivo 2D. SVG vai isolado (sandbox). */
    @GetMapping("/api/v1/dashboard/acervo/modelos/{id}/miniatura")
    ResponseEntity<byte[]> miniatura(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws IOException {
        var rows = db.queryForList("SELECT formato,caminho,miniatura FROM modelo_cliente WHERE id=? AND user_id=?", id, who.exigirUsuario());
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var m = rows.getFirst();
        String formato = (String) m.get("formato");
        String rel = formato.equals("glb") ? (String) m.get("miniatura") : (String) m.get("caminho");
        if (rel == null) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        MediaType tipo = switch (formato) { case "png" -> MediaType.IMAGE_PNG; case "svg" -> MediaType.parseMediaType("image/svg+xml"); default -> MediaType.parseMediaType("image/webp"); };
        return ResponseEntity.ok().contentType(tipo).cacheControl(CacheControl.maxAge(Duration.ofHours(1)).cachePrivate())
            .header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; img-src data:; sandbox")
            .header("X-Content-Type-Options", "nosniff")
            .body(Files.readAllBytes(resolver(rel)));
    }

    // ------------------------------------------------------------------ serviço de miniaturas (host, Blender)
    @GetMapping("/api/v1/acervo/pendentes")
    Map<String, Object> pendentes(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        servico(who);
        return Map.of("items", db.queryForList("""
            SELECT id,bytes,sha256,dims FROM modelo_cliente WHERE status='ANALISANDO' AND tipo='3d' ORDER BY criado_em LIMIT 5"""));
    }

    @GetMapping("/api/v1/acervo/modelos/{id}/arquivo")
    ResponseEntity<byte[]> arquivo(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws IOException {
        servico(who);
        var rows = db.queryForList("SELECT caminho FROM modelo_cliente WHERE id=? AND tipo='3d'", id);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return ResponseEntity.ok().contentType(MediaType.parseMediaType("model/gltf-binary")).body(Files.readAllBytes(resolver((String) rows.getFirst().get("caminho"))));
    }

    @PutMapping(value = "/api/v1/acervo/modelos/{id}/miniatura", consumes = "image/webp")
    Map<String, Object> receberMiniatura(@PathVariable UUID id, @RequestBody byte[] corpo, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws IOException {
        servico(who);
        if (corpo.length == 0 || corpo.length > MAX_MINIATURA || corpo.length < 12 || !new String(corpo, 0, 4, java.nio.charset.StandardCharsets.US_ASCII).equals("RIFF")
            || !new String(corpo, 8, 4, java.nio.charset.StandardCharsets.US_ASCII).equals("WEBP"))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Miniatura precisa ser WebP até 1 MB");
        var rows = db.queryForList("SELECT user_id,status FROM modelo_cliente WHERE id=? AND tipo='3d'", id);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        if (!"ANALISANDO".equals(rows.getFirst().get("status"))) return Map.of("replayed", true);
        String rel = "modelos/" + rows.getFirst().get("user_id") + "/" + id + "-mini.webp";
        Path destino = resolver(rel);
        Files.createDirectories(destino.getParent());
        Files.write(destino, corpo);
        db.update("UPDATE modelo_cliente SET status='PRONTO',miniatura=?,atualizado_em=now() WHERE id=? AND status='ANALISANDO'", rel, id);
        return Map.of("status", "PRONTO");
    }

    @PostMapping("/api/v1/acervo/modelos/{id}/recusar")
    Map<String, Object> recusar(@PathVariable UUID id, @Valid @RequestBody Recusa r, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        servico(who);
        if (db.update("UPDATE modelo_cliente SET status='RECUSADO',erro=?,atualizado_em=now() WHERE id=? AND status='ANALISANDO'", r.erro(), id) == 0)
            throw new ResponseStatusException(HttpStatus.CONFLICT, "O modelo não está em análise");
        return Map.of("status", "RECUSADO");
    }

    // ------------------------------------------------------------------ auxiliares
    private ObjectNode modelo(Map<String, Object> m) {
        ObjectNode o = json.createObjectNode();
        String id = m.get("id").toString(), tipo = (String) m.get("tipo"), status = (String) m.get("status");
        o.put("id", id).put("slug", (String) m.get("slug")).put("nome", (String) m.get("nome")).put("categoria", (String) m.get("categoria"));
        o.put("descricao", "Enviado por você (" + ((String) m.get("formato")).toUpperCase(Locale.ROOT) + ")" +
            (m.get("triangulos") == null ? "" : String.format(Locale.ROOT, ", %,d triângulos", ((Number) m.get("triangulos")).intValue()).replace(',', '.')));
        o.put("tipo", tipo).put("origem", "meu").put("status", status);
        ArrayNode mot = o.putArray("motores");
        (tipo.equals("3d") ? MOTORES_3D : List.of("2d_papel")).forEach(mot::add);
        boolean temMini = "PRONTO".equals(status) && (tipo.equals("2d") || m.get("miniatura") != null);
        if (temMini) o.put("thumb", "/api/v1/dashboard/acervo/modelos/" + id + "/miniatura"); else o.putNull("thumb");
        if (m.get("dims") != null) {
            try { o.set("dims", json.readTree(m.get("dims").toString())); } catch (IOException e) { /* sem medidas */ }
        }
        if (m.get("erro") != null) o.put("erro", (String) m.get("erro"));
        o.put("criadoEm", ((Timestamp) m.get("criado_em")).toInstant().toString());
        return o;
    }

    static String slug(String nome) {
        String s = Normalizer.normalize(nome, Normalizer.Form.NFD).replaceAll("\\p{M}+", "").toLowerCase(Locale.ROOT)
            .replaceAll("[^a-z0-9]+", "_").replaceAll("^_+|_+$", "");
        if (s.length() > 56) s = s.substring(0, 56).replaceAll("_+$", "");
        return s.isEmpty() ? "modelo" : s;
    }

    private static void servico(Principal who) { if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN); }

    private Path resolver(String rel) {
        Path p = base.resolve(rel).normalize();
        if (!p.startsWith(base)) throw new IllegalStateException("Caminho fora da pasta de arquivos");
        return p;
    }

    /** Saída que para de aceitar bytes acima do limite (o Content-Length pode faltar ou mentir). */
    static final class LimiteSaida extends java.io.FilterOutputStream {
        static final class Excedido extends IOException { Excedido() { super("limite"); } }
        private final long max; private long n;
        LimiteSaida(java.io.OutputStream o, long max) { super(o); this.max = max; }
        @Override public void write(int b) throws IOException { if (++n > max) throw new Excedido(); out.write(b); }
        @Override public void write(byte[] b, int off, int len) throws IOException { n += len; if (n > max) throw new Excedido(); out.write(b, off, len); }
    }
}
