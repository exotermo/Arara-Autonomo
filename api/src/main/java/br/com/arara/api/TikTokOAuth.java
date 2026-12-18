package br.com.arara.api;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * TikTok Login Kit v2 (app web, cliente confidencial): postar (video.upload = rascunho na caixa do app, video.publish =
 * postagem direta, liberada de verdade só depois da auditoria) e ler as métricas dos vídeos (video.list).
 * O TikTok gira o refresh token: o novo volta em Token.novoSegredo e o controller grava.
 */
@Component
class TikTokOAuth implements ProvedorOAuth {
    static final List<String> ESCOPOS = List.of("user.info.basic", "video.upload", "video.publish", "video.list");
    private static final Logger log = LoggerFactory.getLogger(TikTokOAuth.class);
    private final String chave, segredo, authUrl, tokenUrl, revokeUrl, userUrl;
    private final boolean auditado;

    TikTokOAuth(@Value("${ARARA_TIKTOK_CLIENT_KEY:}") String chave, @Value("${ARARA_TIKTOK_CLIENT_SECRET:}") String segredo,
                @Value("${ARARA_TIKTOK_AUTH_URL:https://www.tiktok.com/v2/auth/authorize/}") String authUrl,
                @Value("${ARARA_TIKTOK_API_URL:https://open.tiktokapis.com}") String api,
                @Value("${ARARA_TIKTOK_AUDITADO:false}") boolean auditado) {
        this.chave = chave.strip(); this.segredo = segredo.strip(); this.authUrl = authUrl; this.auditado = auditado;
        String base = api.replaceAll("/+$", "");
        this.tokenUrl = base + "/v2/oauth/token/"; this.revokeUrl = base + "/v2/oauth/revoke/"; this.userUrl = base + "/v2/user/info/?fields=open_id,display_name";
        ClienteHttp.exigirHttps(authUrl, base);
    }

    @Override public String codigo() { return "TIKTOK"; }
    @Override public String nome() { return "TikTok"; }
    @Override public boolean configurado() { return !chave.isEmpty() && !segredo.isEmpty(); }
    @Override public List<String> escoposObrigatorios() { return List.of("video.upload"); }
    @Override public List<String> escoposDesejados() { return ESCOPOS; }

    @Override public String limite() {
        return auditado ? "Posta direto no seu perfil e lê views, curtidas e compartilhamentos."
            : "Até o TikTok auditar o app, o vídeo chega como rascunho na caixa de entrada do app do TikTok: você abre, revisa e toca em publicar. No beta, só contas cadastradas no sandbox conectam.";
    }

    @Override public String urlAutorizacao(String state, String desafio, String redirectUri) {
        var p = new LinkedHashMap<String, String>();
        p.put("client_key", chave); p.put("scope", String.join(",", ESCOPOS)); p.put("response_type", "code");
        p.put("redirect_uri", redirectUri); p.put("state", state);
        return ClienteHttp.comQuery(authUrl, p);
    }

    @Override public Conexao concluir(String codigo, String verificador, String redirectUri) {
        var r = ClienteHttp.postForm(tokenUrl, Map.of("client_key", chave, "client_secret", segredo, "code", codigo,
            "grant_type", "authorization_code", "redirect_uri", redirectUri), null, "o TikTok");
        if (!r.ok() || r.corpo().hasNonNull("error") && !r.corpo().path("error").asText().isEmpty()) {
            log.warn("TikTok respondeu {} ao trocar o código", r.status());
            throw ClienteHttp.falha("o TikTok");
        }
        var t = r.corpo();
        String acesso = t.path("access_token").asText(""), refresh = t.path("refresh_token").asText("");
        if (acesso.isEmpty() || refresh.isEmpty()) throw ClienteHttp.falha("o TikTok");
        var u = ClienteHttp.get(userUrl, ClienteHttp.bearer(acesso), "o TikTok");
        String conta = u.ok() ? u.corpo().path("data").path("user").path("display_name").asText("perfil TikTok") : "perfil TikTok";
        if (conta.isBlank()) conta = "perfil TikTok";
        // escopos do TikTok vêm separados por vírgula; normaliza para espaço como os outros
        String escopos = t.path("scope").asText("").replace(',', ' ');
        return new Conexao(conta, escopos, refresh, Instant.now().plusSeconds(t.path("refresh_expires_in").asLong(31_536_000)),
            Map.of("open_id", t.path("open_id").asText("")));
    }

    @Override public Token acesso(String refresh) {
        var r = ClienteHttp.postForm(tokenUrl, Map.of("client_key", chave, "client_secret", segredo, "grant_type", "refresh_token",
            "refresh_token", refresh), null, "o TikTok");
        String erro = r.corpo().path("error").asText("");
        if ("invalid_grant".equals(erro) || r.status() == 401) throw new ResponseStatusException(HttpStatus.CONFLICT, "invalid_grant");
        if (!r.ok() || !erro.isEmpty()) { log.warn("TikTok respondeu {} ao renovar", r.status()); throw ClienteHttp.falha("o TikTok"); }
        var t = r.corpo();
        String novo = t.path("refresh_token").asText("");
        return new Token(t.path("access_token").asText(), t.path("expires_in").asInt(86_400), novo.isEmpty() || novo.equals(refresh) ? null : novo,
            novo.isEmpty() ? null : Instant.now().plusSeconds(t.path("refresh_expires_in").asLong(31_536_000)));
    }

    @Override public boolean revogar(String refresh) {
        try {
            String acesso = acesso(refresh).acesso();
            return ClienteHttp.postForm(revokeUrl, Map.of("client_key", chave, "client_secret", segredo, "token", acesso), null, "o TikTok").ok();
        } catch (RuntimeException e) { return false; }
    }
}
