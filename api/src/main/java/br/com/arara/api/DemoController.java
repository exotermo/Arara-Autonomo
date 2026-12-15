package br.com.arara.api;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.*;
import java.util.regex.Pattern;
import java.util.stream.Stream;

/**
 * Vitrine pública, de graça e sem conta: vídeos de exemplo (arquivos que o operador coloca na pasta de demonstração) e uma amostra
 * do Radar (3 produtos reais de um nicho, sem link de afiliado e sem a lista completa, que ficam para quem paga).
 */
@RestController
@RequestMapping("/api/v1/public/demo")
class DemoController {
    private static final Pattern VIDEO = Pattern.compile("[a-z0-9][a-z0-9-]{0,59}\\.mp4");
    private static final Pattern SLUG = Pattern.compile("[a-z0-9-]{2,60}");
    private final JdbcTemplate db;
    private final Path dir;

    DemoController(JdbcTemplate db, @Value("${ARARA_DEMO_DIR:/data/demo}") String dir) { this.db = db; this.dir = Path.of(dir); }

    @GetMapping("/videos")
    Map<String, Object> videos() throws IOException {
        if (!Files.isDirectory(dir)) return Map.of("items", List.of());
        try (Stream<Path> s = Files.list(dir)) {
            var itens = s.filter(Files::isRegularFile).filter(p -> !Files.isSymbolicLink(p)).map(p -> p.getFileName().toString()).filter(n -> VIDEO.matcher(n).matches()).sorted()
                .map(n -> Map.of("arquivo", n, "titulo", titulo(n))).toList();
            return Map.of("items", itens);
        }
    }

    static String titulo(String arquivo) {
        String t = arquivo.substring(0, arquivo.length() - 4).replace('-', ' ');
        return t.substring(0, 1).toUpperCase() + t.substring(1);
    }

    @GetMapping("/videos/{arquivo}")
    ResponseEntity<Resource> video(@PathVariable String arquivo) throws IOException {
        if (!VIDEO.matcher(arquivo).matches()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        Path p = dir.resolve(arquivo).normalize();
        if (!Files.isDirectory(dir) || !Files.isRegularFile(p) || !p.toRealPath().startsWith(dir.toRealPath()))   // nada fora da pasta, nem por link simbólico
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return ResponseEntity.ok().contentType(MediaType.parseMediaType("video/mp4")).header("X-Content-Type-Options", "nosniff")
            .cacheControl(CacheControl.maxAge(Duration.ofHours(1)).cachePublic()).body(new FileSystemResource(p));   // o Spring atende Range sozinho
    }

    @GetMapping("/nichos")
    Map<String, Object> nichos() {
        return Map.of("items", db.queryForList("""
            SELECT n.slug,n.nome FROM radar_niche n
            WHERE n.origem='SEED' AND n.ativo AND (SELECT count(*) FROM radar_product p WHERE p.nicho_id=n.id AND p.score>0)>=3
            ORDER BY n.nome"""));
    }

    /** Três produtos bem pontuados do nicho, com o porquê da nota. Sem URL, sem comissão e sem identificador interno. */
    @GetMapping("/radar")
    Map<String, Object> radar(@RequestParam String nicho) {
        if (!SLUG.matcher(nicho).matches()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Nicho inválido");
        var rows = db.queryForList("""
            SELECT p.nome,p.marketplace,p.preco,p.avaliacao,p.imagem_url AS "imagemUrl",p.score,
                   p.score_detalhe->>'demanda' AS demanda,p.score_detalhe->>'prova_social' AS "provaSocial",p.score_detalhe->>'preco' AS "precoNota",
                   p.score_detalhe->>'video' AS video
            FROM radar_product p JOIN radar_niche n ON n.id=p.nicho_id
            WHERE n.slug=? AND n.origem='SEED' AND n.ativo AND p.score>0
            ORDER BY (p.imagem_url IS NOT NULL) DESC,p.score DESC,p.id LIMIT 3""", nicho);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Nicho sem amostra");
        var itens = rows.stream().map(r -> {
            var m = new LinkedHashMap<String, Object>(r);
            m.put("partes", Map.of("demanda", num(m.remove("demanda")), "provaSocial", num(m.remove("provaSocial")),
                "preco", num(m.remove("precoNota")), "video", num(m.remove("video"))));
            return m;
        }).toList();
        return Map.of("nicho", nicho, "items", itens, "total", db.queryForObject(
            "SELECT count(*) FROM radar_product p JOIN radar_niche n ON n.id=p.nicho_id WHERE n.slug=? AND p.score>0", Long.class, nicho));
    }

    private static double num(Object o) { try { return o == null ? 0 : Double.parseDouble(o.toString()); } catch (NumberFormatException e) { return 0; } }
}
