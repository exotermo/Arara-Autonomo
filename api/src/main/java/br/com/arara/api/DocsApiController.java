package br.com.arara.api;

import org.springframework.core.io.ClassPathResource;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import java.io.IOException;
import java.time.Duration;
import java.util.Map;

/**
 * Swagger da API aberta e dos webhooks (marco 110), público e sem chave: só a página e os arquivos do Swagger UI
 * (webjar fixo, servido daqui, sem CDN). Lista fechada de arquivos: nada do classpath além deles sai por aqui.
 */
@RestController
class DocsApiController {
    private static final String WEBJAR = "META-INF/resources/webjars/swagger-ui/5.20.1/";
    private static final Map<String, String[]> ARQUIVOS = Map.of(
        "swagger-ui-bundle.js", new String[]{WEBJAR + "swagger-ui-bundle.js", "application/javascript"},
        "swagger-ui.css", new String[]{WEBJAR + "swagger-ui.css", "text/css"},
        "favicon-32x32.png", new String[]{WEBJAR + "favicon-32x32.png", "image/png"},
        "iniciar.js", new String[]{"docs-api/iniciar.js", "application/javascript"});

    @GetMapping(value = "/api/v1/public/docs", produces = MediaType.TEXT_HTML_VALUE)
    ResponseEntity<byte[]> pagina() throws IOException {
        return ResponseEntity.ok().cacheControl(CacheControl.maxAge(Duration.ofMinutes(10))).contentType(MediaType.TEXT_HTML)
            .body(new ClassPathResource("docs-api/index.html").getContentAsByteArray());
    }

    @GetMapping("/api/v1/public/docs/{arquivo}")
    ResponseEntity<byte[]> arquivo(@PathVariable String arquivo) throws IOException {
        var a = ARQUIVOS.get(arquivo);
        if (a == null) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return ResponseEntity.ok().cacheControl(CacheControl.maxAge(Duration.ofDays(1))).contentType(MediaType.parseMediaType(a[1]))
            .body(new ClassPathResource(a[0]).getContentAsByteArray());
    }
}
