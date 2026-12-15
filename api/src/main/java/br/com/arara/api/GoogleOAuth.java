package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * Login com Google para postar no YouTube do usuário (OAuth 2.0 com código + PKCE). O pedido de permissão é o mínimo:
 * enviar vídeos (youtube.upload) e saber qual conta foi ligada (openid email). Segredos só do ambiente; corpos de resposta nunca vão a log.
 */
@Component
class GoogleOAuth {
    static final String ESCOPO_UPLOAD = "https://www.googleapis.com/auth/youtube.upload";
    static final String ESCOPOS = "openid email " + ESCOPO_UPLOAD;
    private static final Logger log = LoggerFactory.getLogger(GoogleOAuth.class);
    private final String clientId, segredo, publicUrl, authUrl, tokenUrl, revokeUrl, userinfoUrl;
    private final ObjectMapper json;
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(8)).build();

    GoogleOAuth(@Value("${ARARA_GOOGLE_CLIENT_ID:}") String clientId, @Value("${ARARA_GOOGLE_CLIENT_SECRET:}") String segredo,
                @Value("${ARARA_PUBLIC_URL:}") String publicUrl,
                @Value("${ARARA_GOOGLE_AUTH_URL:https://accounts.google.com/o/oauth2/v2/auth}") String authUrl,
                @Value("${ARARA_GOOGLE_TOKEN_URL:https://oauth2.googleapis.com/token}") String tokenUrl,
                @Value("${ARARA_GOOGLE_REVOKE_URL:https://oauth2.googleapis.com/revoke}") String revokeUrl,
                @Value("${ARARA_GOOGLE_USERINFO_URL:https://openidconnect.googleapis.com/v1/userinfo}") String userinfoUrl, ObjectMapper json) {
        this.clientId = clientId.strip(); this.segredo = segredo.strip(); this.publicUrl = publicUrl.replaceAll("/+$", "");
        this.authUrl = authUrl; this.tokenUrl = tokenUrl; this.revokeUrl = revokeUrl; this.userinfoUrl = userinfoUrl; this.json = json;
        for (String u : new String[]{authUrl, tokenUrl, revokeUrl, userinfoUrl}) {
            var uri = URI.create(u); boolean local = "127.0.0.1".equals(uri.getHost()) || "localhost".equals(uri.getHost());
            if (!"https".equals(uri.getScheme()) && !local) throw new IllegalArgumentException("URLs do Google precisam ser HTTPS");
        }
    }

    /** Precisa de credenciais e de endereço público HTTPS (o Google só devolve o usuário para um endereço cadastrado). */
    boolean configurado() { return !clientId.isEmpty() && !segredo.isEmpty() && publicUrl.startsWith("https://"); }
    String publicUrl() { return publicUrl; }
    String redirectUri() { return publicUrl + "/api/v1/public/integracoes/google/retorno"; }

    private static String enc(String s) { return URLEncoder.encode(s, StandardCharsets.UTF_8); }
    private static String form(Map<String, String> m) { return m.entrySet().stream().map(e -> enc(e.getKey()) + "=" + enc(e.getValue())).collect(Collectors.joining("&")); }

    String urlAutorizacao(String state, String desafio) {
        var p = new LinkedHashMap<String, String>();
        p.put("client_id", clientId); p.put("redirect_uri", redirectUri()); p.put("response_type", "code"); p.put("scope", ESCOPOS);
        p.put("access_type", "offline"); p.put("prompt", "consent"); p.put("state", state);
        p.put("code_challenge", desafio); p.put("code_challenge_method", "S256");
        return authUrl + (authUrl.contains("?") ? "&" : "?") + form(p);
    }

    JsonNode trocarCodigo(String codigo, String verificador) {
        return post(tokenUrl, Map.of("grant_type", "authorization_code", "code", codigo, "client_id", clientId, "client_secret", segredo,
            "redirect_uri", redirectUri(), "code_verifier", verificador));
    }

    JsonNode renovar(String refresh) { return post(tokenUrl, Map.of("grant_type", "refresh_token", "refresh_token", refresh, "client_id", clientId, "client_secret", segredo)); }

    /** Melhor esforço: se o Google estiver fora, o usuário ainda assim é desligado aqui e pode revogar em myaccount.google.com. */
    boolean revogar(String token) {
        try { return enviar(revokeUrl, form(Map.of("token", token))).statusCode() == 200; } catch (RuntimeException e) { return false; }
    }

    JsonNode usuario(String acesso) {
        try {
            var r = http.send(HttpRequest.newBuilder(URI.create(userinfoUrl)).timeout(Duration.ofSeconds(15)).header("Authorization", "Bearer " + acesso).GET().build(), HttpResponse.BodyHandlers.ofString());
            if (r.statusCode() != 200) throw falha();
            return json.readTree(r.body());
        } catch (java.io.IOException e) { throw falha(); } catch (InterruptedException e) { Thread.currentThread().interrupt(); throw falha(); }
    }

    private JsonNode post(String url, Map<String, String> campos) {
        var r = enviar(url, form(campos));
        try {
            var corpo = json.readTree(r.body());
            if (r.statusCode() == 400 && "invalid_grant".equals(corpo.path("error").asText())) throw new ResponseStatusException(HttpStatus.CONFLICT, "invalid_grant");
            if (r.statusCode() != 200) { log.warn("Google respondeu {} ao trocar credenciais", r.statusCode()); throw falha(); }
            return corpo;
        } catch (java.io.IOException e) { throw falha(); }
    }

    private HttpResponse<String> enviar(String url, String corpo) {
        try {
            return http.send(HttpRequest.newBuilder(URI.create(url)).timeout(Duration.ofSeconds(15)).header("Content-Type", "application/x-www-form-urlencoded")
                .POST(HttpRequest.BodyPublishers.ofString(corpo)).build(), HttpResponse.BodyHandlers.ofString());
        } catch (java.io.IOException e) { throw falha(); } catch (InterruptedException e) { Thread.currentThread().interrupt(); throw falha(); }
    }

    private static ResponseStatusException falha() { return new ResponseStatusException(HttpStatus.BAD_GATEWAY, "Não consegui falar com o Google agora. Tente de novo em instantes"); }
}
