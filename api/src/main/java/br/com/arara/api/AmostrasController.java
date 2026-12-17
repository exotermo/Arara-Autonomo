package br.com.arara.api;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.constraints.Pattern;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.*;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.util.*;

/**
 * Amostras de áudio para a prévia do editor (marco 101): trecho curto e leve de cada música liberada e de cada efeito.
 * O worker envia (só serviço); o painel toca. O disco só recebe nomes montados aqui a partir de ids validados por regex.
 */
@RestController
class AmostrasController {
    static final long MAX_BYTES = 3L << 20;
    private static final String ID = "[a-z0-9][a-z0-9_-]{0,59}";
    private final Path pasta;

    AmostrasController(@Value("${ARARA_FILES_DIR:./arquivos}") String dir) throws IOException {
        this.pasta = Path.of(dir).toAbsolutePath().normalize().resolve("amostras");
        Files.createDirectories(pasta.resolve(".tmp"));
    }

    private static String extensao(String tipo) { return tipo.equals("musica") ? "mp3" : "wav"; }

    private Path arquivo(String tipo, String id) {
        Path p = pasta.resolve(tipo + "-" + id + "." + extensao(tipo)).normalize();
        if (!p.startsWith(pasta)) throw new IllegalStateException("Caminho fora da pasta de amostras");
        return p;
    }

    @PutMapping(value = "/api/v1/editor/amostras/{tipo}/{id}", consumes = {"audio/mpeg", "audio/wav"})
    Map<String, Object> receber(@PathVariable @Pattern(regexp = "musica|efeito") String tipo, @PathVariable @Pattern(regexp = ID) String id,
                                @RequestParam @Pattern(regexp = "[a-f0-9]{64}") String sha256,
                                @RequestAttribute(Principal.ATRIBUTO) Principal who, HttpServletRequest req) throws Exception {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        long bytes = req.getContentLengthLong();
        if (bytes <= 0 || bytes > MAX_BYTES) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Tamanho da amostra inválido");
        Path tmp = Files.createTempFile(pasta.resolve(".tmp"), "am-", ".part");
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            long lidos;
            try (InputStream in = new DigestInputStream(req.getInputStream(), md); var out = Files.newOutputStream(tmp)) { lidos = in.transferTo(out); }
            if (lidos != bytes || !HexFormat.of().formatHex(md.digest()).equals(sha256))
                throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY, "Conteúdo não confere com o tamanho e o SHA-256 informados");
            Files.move(tmp, arquivo(tipo, id), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
            return Map.of("bytes", bytes);
        } finally {
            Files.deleteIfExists(tmp);
        }
    }

    private ResponseEntity<Resource> servir(String tipo, String id) {
        Path p = arquivo(tipo, id);
        if (!Files.isRegularFile(p)) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        // Resource: o Spring atende Range (o player do navegador busca trechos) sozinho.
        return ResponseEntity.ok().contentType(MediaType.parseMediaType(tipo.equals("musica") ? "audio/mpeg" : "audio/wav"))
            .header("X-Content-Type-Options", "nosniff").header(HttpHeaders.CACHE_CONTROL, "private, max-age=86400")
            .body(new FileSystemResource(p));
    }

    @GetMapping("/api/v1/dashboard/musicas/{id}/amostra")
    ResponseEntity<Resource> musica(@PathVariable @Pattern(regexp = ID) String id) { return servir("musica", id); }

    @GetMapping("/api/v1/dashboard/efeitos/{id}/amostra")
    ResponseEntity<Resource> efeito(@PathVariable @Pattern(regexp = ID) String id) { return servir("efeito", id); }
}
