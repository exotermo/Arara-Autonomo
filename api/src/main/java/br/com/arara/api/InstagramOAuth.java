package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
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
 * Instagram pelo login do próprio Instagram (marco 119): conta profissional, sem Página do Facebook. O app da Meta
 * usa o ID e a chave do "Instagram app" (não os do app do Facebook). O token longo (60 dias) é o segredo guardado
 * e é renovado a cada uso. Não há endpoint de revogação: desconectar apaga o token aqui.
 */
@Component
class InstagramOAuth implements ProvedorOAuth {
    static final List<String> ESCOPOS = List.of("instagram_business_basic", "instagram_business_content_publish", "instagram_business_manage_insights");
    private static final Logger log = LoggerFactory.getLogger(InstagramOAuth.class);
    private final String appId, segredo, authUrl, tokenUrl, graph;
    private final boolean revisado;

    InstagramOAuth(@Value("${ARARA_INSTAGRAM_APP_ID:}") String appId, @Value("${ARARA_INSTAGRAM_APP_SECRET:}") String segredo,
                   @Value("${ARARA_INSTAGRAM_AUTH_URL:https://www.instagram.com/oauth/authorize}") String authUrl,
                   @Value("${ARARA_INSTAGRAM_TOKEN_URL:https://api.instagram.com/oauth/access_token}") String tokenUrl,
                   @Value("${ARARA_INSTAGRAM_GRAPH_URL:https://graph.instagram.com}") String graph,
                   @Value("${ARARA_META_REVISADO:false}") boolean revisado) {
        this.appId = appId.strip(); this.segredo = segredo.strip(); this.authUrl = authUrl; this.tokenUrl = tokenUrl;
        this.graph = graph.replaceAll("/+$", ""); this.revisado = revisado;
        ClienteHttp.exigirHttps(authUrl, tokenUrl, this.graph);
    }

    @Override public String codigo() { return "INSTAGRAM"; }
    @Override public String nome() { return "Instagram"; }
    @Override public boolean configurado() { return !appId.isEmpty() && !segredo.isEmpty(); }
    @Override public List<String> escoposObrigatorios() { return List.of("instagram_business_content_publish"); }
    @Override public List<String> escoposDesejados() { return ESCOPOS; }

    @Override public String limite() {
        String base = "Precisa de Instagram profissional (Criador ou Empresa). Não precisa de Página do Facebook.";
        return revisado ? base : base + " No beta, só contas convidadas como testadoras do app conectam.";
    }

    @Override public String urlAutorizacao(String state, String desafio, String redirectUri) {
        var p = new LinkedHashMap<String, String>();
        p.put("client_id", appId); p.put("redirect_uri", redirectUri); p.put("response_type", "code"); p.put("state", state);
        p.put("scope", String.join(",", ESCOPOS));
        return ClienteHttp.comQuery(authUrl, p);
    }

    @Override public Conexao concluir(String codigo, String verificador, String redirectUri) {
        var r = ClienteHttp.postForm(tokenUrl, Map.of("client_id", appId, "client_secret", segredo, "grant_type", "authorization_code",
            "redirect_uri", redirectUri, "code", codigo.replace("#_", "")), null, "o Instagram");
        var curto = exigir(r, "trocar o código");
        var t = curto.path("data").isArray() && !curto.path("data").isEmpty() ? curto.path("data").get(0) : curto;   // a Meta devolve nos dois formatos
        String acessoCurto = t.path("access_token").asText("");
        if (acessoCurto.isEmpty()) throw ClienteHttp.falha("o Instagram");
        var longo = exigir(ClienteHttp.get(ClienteHttp.comQuery(graph + "/access_token", Map.of("grant_type", "ig_exchange_token",
            "client_secret", segredo, "access_token", acessoCurto)), null, "o Instagram"), "pedir o token longo");
        String token = longo.path("access_token").asText("");
        if (token.isEmpty()) throw ClienteHttp.falha("o Instagram");
        var eu = exigir(ClienteHttp.get(graph + "/v23.0/me?fields=user_id,username", ClienteHttp.bearer(token), "o Instagram"), "ler o perfil");
        String igId = eu.path("user_id").asText(t.path("user_id").asText("")), usuario = eu.path("username").asText("");
        var det = new LinkedHashMap<String, Object>();
        det.put("ig_id", igId); det.put("ig_usuario", usuario);
        String escopos = t.path("permissions").asText("").replace(',', ' ');
        return new Conexao(usuario.isEmpty() ? "conta Instagram" : "@" + usuario, escopos.isBlank() ? String.join(" ", ESCOPOS) : escopos, token,
            Instant.now().plusSeconds(longo.path("expires_in").asLong(5_184_000)), det);
    }

    /** O token longo é o acesso; a cada uso tentamos renová-lo (só vale depois de 24 h de vida: antes disso seguimos com o atual). */
    @Override public Token acesso(String longo) {
        var r = ClienteHttp.get(ClienteHttp.comQuery(graph + "/refresh_access_token", Map.of("grant_type", "ig_refresh_token", "access_token", longo)), null, "o Instagram");
        if (r.status() == 400 || r.status() == 401) {
            if (r.corpo().path("error").path("code").asInt() == 190) throw new ResponseStatusException(HttpStatus.CONFLICT, "invalid_grant");
            return new Token(longo, 3600, null, null);
        }
        if (!r.ok()) { log.warn("Instagram respondeu {} ao renovar", r.status()); throw ClienteHttp.falha("o Instagram"); }
        String novo = r.corpo().path("access_token").asText(longo);
        return new Token(novo, r.corpo().path("expires_in").asInt(5_184_000), novo.equals(longo) ? null : novo,
            Instant.now().plusSeconds(r.corpo().path("expires_in").asLong(5_184_000)));
    }

    @Override public boolean revogar(String longo) { return false; }   // o Instagram não tem endpoint de revogação: o usuário revoga em Configurações → Apps e sites

    private static JsonNode exigir(ClienteHttp.Resposta r, String oque) {
        if (!r.ok()) { log.warn("Instagram respondeu {} ao {}", r.status(), oque); throw ClienteHttp.falha("o Instagram"); }
        return r.corpo();
    }
}
