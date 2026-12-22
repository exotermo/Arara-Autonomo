package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Cliente HTTP do Pombo: token da integração (reaproveitado por alguns minutos), envio de mensagem e cadastro do destinatário.
 * Os avisos ao operador e as mensagens ao cliente (comprovante, convite) passam por aqui. Nunca registra texto nem destinatário.
 */
@Component
@ConditionalOnProperty(name = "arara.pombo.outbound-enabled", havingValue = "true")
class PomboCliente {
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
    private final ObjectMapper mapper;
    private final String base, clientId, clientSecret;
    private final CloudflareAccess cloudflare;
    private String token; private Instant tokenAte = Instant.EPOCH;

    PomboCliente(ObjectMapper mapper, @Value("${POMBO_BASE_URL}") String base, @Value("${POMBO_CLIENT_ID}") String clientId,
                 @Value("${POMBO_CLIENT_SECRET}") String clientSecret,
                 @Value("${POMBO_CF_ACCESS_CLIENT_ID:}") String cfId, @Value("${POMBO_CF_ACCESS_CLIENT_SECRET:}") String cfSecret) {
        this.mapper = mapper; this.base = base.replaceAll("/+$", ""); this.clientId = clientId; this.clientSecret = clientSecret;
        URI uri = URI.create(this.base);
        if (!"http".equals(uri.getScheme()) && !"https".equals(uri.getScheme())) throw new IllegalArgumentException("URL Pombo inválida");
        if (clientId.isBlank() || clientSecret.isBlank()) throw new IllegalArgumentException("Configuração Pombo incompleta");
        this.cloudflare = new CloudflareAccess(uri, cfId, cfSecret);
    }

    private HttpRequest.Builder req(String caminho, int segundos) {
        return cloudflare.addHeaders(HttpRequest.newBuilder(URI.create(base + caminho))).header("User-Agent", "Arara-Autonomo/1.0").timeout(Duration.ofSeconds(segundos));
    }

    /** O token da integração dura 15 min no Pombo; reaproveita por 10. */
    synchronized String token() throws Exception {
        if (token != null && Instant.now().isBefore(tokenAte)) return token;
        String basic = Base64.getEncoder().encodeToString((clientId + ":" + clientSecret).getBytes(StandardCharsets.UTF_8));
        var r = http.send(req("/oauth/token", 10).header("Authorization", "Basic " + basic).header("Content-Type", "application/x-www-form-urlencoded")
            .POST(HttpRequest.BodyPublishers.ofString("grant_type=client_credentials")).build(),
            HttpResponse.BodyHandlers.ofString());
        if (r.statusCode() != 200) throw new IllegalStateException("Falha ao autenticar no Pombo: HTTP " + r.statusCode());
        String t = mapper.readTree(r.body()).path("access_token").asText();
        if (t.isBlank()) throw new IllegalStateException("Token Pombo ausente");
        token = t; tokenAte = Instant.now().plus(Duration.ofMinutes(10));
        return t;
    }

    private synchronized void esquecerToken() { token = null; }

    /** Envia uma mensagem; o anexo (vídeo da prévia) só no WhatsApp do operador, o assunto só no e-mail. Devolve o id no Pombo. */
    UUID enviar(String canal, String para, String texto, String assunto, String chaveIdempotente, Map<String, Object> anexo) throws Exception {
        var payload = new LinkedHashMap<String, Object>(Map.of("channelIdentityId", canal, "to", para, "text", texto));
        if (assunto != null && !assunto.isBlank()) payload.put("subject", assunto);
        if (anexo != null) payload.put("attachments", List.of(anexo));
        // Um vídeo de até 14 MB vira ~19 MB em base64: o envio precisa de mais tempo que um texto.
        var r = http.send(req("/api/v1/messages", anexo == null ? 10 : 120).header("Authorization", "Bearer " + token()).header("Content-Type", "application/json")
            .header("Idempotency-Key", chaveIdempotente).POST(HttpRequest.BodyPublishers.ofString(mapper.writeValueAsString(payload))).build(),
            HttpResponse.BodyHandlers.ofString());
        if (r.statusCode() == 401) esquecerToken();
        if (r.statusCode() != 202) throw new IllegalStateException("Pombo recusou envio: HTTP " + r.statusCode() + (r.statusCode() == 422 ? " " + erro(r.body()) : ""));
        return UUID.fromString(mapper.readTree(r.body()).path("id").asText());
    }

    /** Edita uma mensagem já enviada (janela de 15 min no Pombo). Devolve o status HTTP: 200 editou, 409 ainda na fila ou janela fechada, 404 sumiu. */
    int editar(UUID mensagem, String texto) throws Exception {
        var r = http.send(req("/api/v1/messages/" + mensagem, 10).header("Authorization", "Bearer " + token()).header("Content-Type", "application/json")
            .method("PATCH", HttpRequest.BodyPublishers.ofString(mapper.writeValueAsString(Map.of("text", texto)))).build(), HttpResponse.BodyHandlers.ofString());
        if (r.statusCode() == 401) esquecerToken();
        lastEditCode = r.statusCode() == 409 ? erro(r.body()) : "";
        return r.statusCode();
    }
    /** Motivo do último 409 do editar (not_sent_yet = ainda na fila; edit_window_closed = janela fechada). */
    volatile String lastEditCode = "";

    /** Apaga para todos uma mensagem enviada (até 48 h). Devolve o status HTTP. */
    int apagar(UUID mensagem) throws Exception {
        var r = http.send(req("/api/v1/messages/" + mensagem, 10).header("Authorization", "Bearer " + token()).DELETE().build(), HttpResponse.BodyHandlers.ofString());
        if (r.statusCode() == 401) esquecerToken();
        return r.statusCode();
    }

    /**
     * Cadastra e libera o destinatário de uma notificação (escopo contacts:notify no Pombo). Idempotente: contato já conhecido
     * volta 200 e é liberado de novo sem efeito. Sem isso o Pombo recusa o envio a quem nunca falou com o número (contact_not_allowed).
     */
    void liberarContato(String tipoCanal, String externalId) throws Exception {
        var r = http.send(req("/api/v1/contacts", 10).header("Authorization", "Bearer " + token()).header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(mapper.writeValueAsString(Map.of("channelType", tipoCanal, "externalId", externalId)))).build(),
            HttpResponse.BodyHandlers.ofString());
        if (r.statusCode() == 401) esquecerToken();
        if (r.statusCode() != 200 && r.statusCode() != 201)
            throw new IllegalStateException("Pombo recusou cadastrar o contato: HTTP " + r.statusCode() + (r.statusCode() == 403 ? " (falta o escopo contacts:notify na integração)" : ""));
        String id = mapper.readTree(r.body()).path("id").asText("");
        if (!id.matches("[0-9a-f-]{36}")) throw new IllegalStateException("Pombo devolveu contato sem id");
        var a = http.send(req("/api/v1/contacts/" + id + "/allow", 10).header("Authorization", "Bearer " + token()).POST(HttpRequest.BodyPublishers.noBody()).build(),
            HttpResponse.BodyHandlers.ofString());
        if (a.statusCode() != 200) throw new IllegalStateException("Pombo recusou liberar o contato: HTTP " + a.statusCode());
    }

    private String erro(String corpo) {
        try { var n = mapper.readTree(corpo); return n.path("code").asText(n.path("title").asText("")); } catch (Exception e) { return ""; }
    }
}
