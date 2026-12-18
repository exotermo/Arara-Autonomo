package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Google num botão só (OAuth 2.0 com código + PKCE): postar no YouTube (youtube.upload), entregar no Drive numa pasta
 * criada pelo app (drive.file: não enxerga o resto do Drive) e ler o desempenho dos vídeos (yt-analytics.readonly).
 * Segredos só do ambiente; corpos de resposta nunca vão a log.
 */
@Component
class GoogleOAuth implements ProvedorOAuth {
    static final String ESCOPO_UPLOAD = "https://www.googleapis.com/auth/youtube.upload";
    static final String ESCOPO_DRIVE = "https://www.googleapis.com/auth/drive.file";
    static final String ESCOPO_ANALYTICS = "https://www.googleapis.com/auth/yt-analytics.readonly";
    static final String ESCOPOS = String.join(" ", "openid", "email", ESCOPO_UPLOAD, ESCOPO_DRIVE, ESCOPO_ANALYTICS);
    private static final Logger log = LoggerFactory.getLogger(GoogleOAuth.class);
    private final String clientId, segredo, authUrl, tokenUrl, revokeUrl, userinfoUrl;
    private final boolean auditado;

    GoogleOAuth(@Value("${ARARA_GOOGLE_CLIENT_ID:}") String clientId, @Value("${ARARA_GOOGLE_CLIENT_SECRET:}") String segredo,
                @Value("${ARARA_GOOGLE_AUTH_URL:https://accounts.google.com/o/oauth2/v2/auth}") String authUrl,
                @Value("${ARARA_GOOGLE_TOKEN_URL:https://oauth2.googleapis.com/token}") String tokenUrl,
                @Value("${ARARA_GOOGLE_REVOKE_URL:https://oauth2.googleapis.com/revoke}") String revokeUrl,
                @Value("${ARARA_GOOGLE_USERINFO_URL:https://openidconnect.googleapis.com/v1/userinfo}") String userinfoUrl,
                @Value("${YOUTUBE_AUDITADO:false}") boolean auditado) {
        this.clientId = clientId.strip(); this.segredo = segredo.strip();
        this.authUrl = authUrl; this.tokenUrl = tokenUrl; this.revokeUrl = revokeUrl; this.userinfoUrl = userinfoUrl; this.auditado = auditado;
        ClienteHttp.exigirHttps(authUrl, tokenUrl, revokeUrl, userinfoUrl);
    }

    @Override public String codigo() { return "GOOGLE"; }
    @Override public String nome() { return "Google"; }
    @Override public boolean configurado() { return !clientId.isEmpty() && !segredo.isEmpty(); }
    @Override public List<String> escoposObrigatorios() { return List.of(ESCOPO_UPLOAD); }
    @Override public List<String> escoposDesejados() { return List.of(ESCOPO_UPLOAD, ESCOPO_DRIVE, ESCOPO_ANALYTICS); }

    @Override public String limite() {
        return auditado ? "Posta Shorts no seu canal, entrega o vídeo na pasta Arara do seu Drive e lê o desempenho dos vídeos."
            : "Beta: só e-mails cadastrados como testadores conseguem conectar, e o Google mostra o aviso \"app não verificado\" (toque em Avançado → Continuar). Até a auditoria do YouTube, os envios ficam privados.";
    }

    @Override public String urlAutorizacao(String state, String desafio, String redirectUri) {
        var p = new LinkedHashMap<String, String>();
        p.put("client_id", clientId); p.put("redirect_uri", redirectUri); p.put("response_type", "code"); p.put("scope", ESCOPOS);
        p.put("access_type", "offline"); p.put("prompt", "consent"); p.put("include_granted_scopes", "true"); p.put("state", state);
        p.put("code_challenge", desafio); p.put("code_challenge_method", "S256");
        return ClienteHttp.comQuery(authUrl, p);
    }

    @Override public Conexao concluir(String codigo, String verificador, String redirectUri) {
        var t = post(Map.of("grant_type", "authorization_code", "code", codigo, "client_id", clientId, "client_secret", segredo,
            "redirect_uri", redirectUri, "code_verifier", verificador));
        String refresh = t.path("refresh_token").asText(""), acesso = t.path("access_token").asText("");
        if (refresh.isEmpty() || acesso.isEmpty()) throw ClienteHttp.falha("o Google");
        var u = ClienteHttp.get(userinfoUrl, ClienteHttp.bearer(acesso), "o Google");
        String conta = u.ok() ? u.corpo().path("email").asText("conta Google") : "conta Google";
        return new Conexao(conta, t.path("scope").asText(""), refresh, null, Map.of());
    }

    @Override public Token acesso(String refresh) {
        var t = post(Map.of("grant_type", "refresh_token", "refresh_token", refresh, "client_id", clientId, "client_secret", segredo));
        return new Token(t.path("access_token").asText(), t.path("expires_in").asInt(300), null, null);
    }

    /** Melhor esforço: se o Google estiver fora, o usuário ainda assim é desligado aqui e pode revogar em myaccount.google.com. */
    @Override public boolean revogar(String token) {
        try { return ClienteHttp.postForm(revokeUrl, Map.of("token", token), null, "o Google").status() == 200; } catch (RuntimeException e) { return false; }
    }

    private JsonNode post(Map<String, String> campos) {
        var r = ClienteHttp.postForm(tokenUrl, campos, null, "o Google");
        if (r.status() == 400 && "invalid_grant".equals(r.corpo().path("error").asText())) throw new ResponseStatusException(HttpStatus.CONFLICT, "invalid_grant");
        if (!r.ok()) { log.warn("Google respondeu {} ao trocar credenciais", r.status()); throw ClienteHttp.falha("o Google"); }
        return r.corpo();
    }
}
