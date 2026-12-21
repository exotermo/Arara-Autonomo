package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * HTTP dos conectores (OAuth, afiliados, métricas). Corpos de resposta nunca vão a log (podem trazer tokens);
 * quem chama decide o que fazer com o status. Só HTTPS, salvo 127.0.0.1/localhost nos testes.
 */
final class ClienteHttp {
    record Resposta(int status, JsonNode corpo) {
        boolean ok() { return status >= 200 && status < 300; }
    }

    private static final HttpClient HTTP = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(8)).build();
    private static final ObjectMapper JSON = new ObjectMapper();

    private ClienteHttp() {}

    static void exigirHttps(String... urls) {
        for (String u : urls) {
            var uri = URI.create(u);
            boolean local = "127.0.0.1".equals(uri.getHost()) || "localhost".equals(uri.getHost());
            if (!"https".equals(uri.getScheme()) && !local) throw new IllegalArgumentException("URL de provedor precisa ser HTTPS: " + uri.getHost());
        }
    }

    static String enc(String s) { return URLEncoder.encode(s, StandardCharsets.UTF_8); }

    static String form(Map<String, String> m) {
        return m.entrySet().stream().map(e -> enc(e.getKey()) + "=" + enc(e.getValue())).collect(Collectors.joining("&"));
    }

    static String comQuery(String url, Map<String, String> q) { return url + (url.contains("?") ? "&" : "?") + form(q); }

    static Resposta postForm(String url, Map<String, String> campos, Map<String, String> cab, String quem) {
        return enviar(base(url, cab).header("Content-Type", "application/x-www-form-urlencoded").POST(HttpRequest.BodyPublishers.ofString(form(campos))), quem);
    }

    static Resposta postJson(String url, String corpo, Map<String, String> cab, String quem) {
        return enviar(base(url, cab).header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(corpo)), quem);
    }

    static Resposta get(String url, Map<String, String> cab, String quem) { return enviar(base(url, cab).GET(), quem); }

    static Resposta delete(String url, Map<String, String> cab, String quem) { return enviar(base(url, cab).DELETE(), quem); }

    /** Sobe um MP4 inteiro em um bloco só (upload_url do TikTok). Devolve o status HTTP. */
    static int putVideo(String url, java.nio.file.Path arquivo, String quem) {
        try {
            exigirHttps(url);
            long n = java.nio.file.Files.size(arquivo);
            var req = HttpRequest.newBuilder(URI.create(url)).timeout(Duration.ofSeconds(40)).header("Content-Type", "video/mp4")
                .header("Content-Range", "bytes 0-" + (n - 1) + "/" + n).PUT(HttpRequest.BodyPublishers.ofFile(arquivo)).build();
            return HTTP.send(req, HttpResponse.BodyHandlers.discarding()).statusCode();
        } catch (IOException | IllegalArgumentException e) {
            throw falha(quem);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw falha(quem);
        }
    }

    static Map<String, String> bearer(String token) { return Map.of("Authorization", "Bearer " + token); }

    private static HttpRequest.Builder base(String url, Map<String, String> cab) {
        var b = HttpRequest.newBuilder(URI.create(url)).timeout(Duration.ofSeconds(20)).header("Accept", "application/json");
        if (cab != null) cab.forEach(b::header);
        return b;
    }

    private static Resposta enviar(HttpRequest.Builder b, String quem) {
        try {
            var r = HTTP.send(b.build(), HttpResponse.BodyHandlers.ofString());
            JsonNode corpo;
            try { corpo = r.body() == null || r.body().isBlank() ? JSON.createObjectNode() : JSON.readTree(r.body()); }
            catch (IOException e) { corpo = JSON.createObjectNode(); }
            return new Resposta(r.statusCode(), corpo);
        } catch (IOException e) {
            throw falha(quem);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw falha(quem);
        }
    }

    static ResponseStatusException falha(String quem) {
        return new ResponseStatusException(HttpStatus.BAD_GATEWAY, "Não consegui falar com " + quem + " agora. Tente de novo em instantes");
    }
}
