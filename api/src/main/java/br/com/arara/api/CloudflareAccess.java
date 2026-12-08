package br.com.arara.api;

import java.net.URI;
import java.net.http.HttpRequest;

/** Credenciais opcionais Access para a origem fixa do Pombo; nunca enviar por HTTP. */
final class CloudflareAccess {
    private final String clientId, clientSecret;

    CloudflareAccess(URI origin, String clientId, String clientSecret) {
        this.clientId = clientId;
        this.clientSecret = clientSecret;
        if (clientId.isBlank() != clientSecret.isBlank())
            throw new IllegalArgumentException("Configure ambos os campos Cloudflare Access");
        if (!clientId.isBlank() && (!"https".equalsIgnoreCase(origin.getScheme()) || origin.getHost() == null || origin.getUserInfo() != null))
            throw new IllegalArgumentException("Cloudflare Access requer origem HTTPS válida");
        if (clientId.chars().anyMatch(Character::isISOControl) || clientSecret.chars().anyMatch(Character::isISOControl))
            throw new IllegalArgumentException("Credenciais Cloudflare inválidas");
    }

    HttpRequest.Builder addHeaders(HttpRequest.Builder request) {
        if (!clientId.isBlank()) {
            request.header("CF-Access-Client-Id", clientId);
            request.header("CF-Access-Client-Secret", clientSecret);
        }
        return request;
    }
}
