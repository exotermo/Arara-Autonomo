package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Meta (Facebook Login para empresas): Reels no Instagram profissional e na Página ligada, e as métricas (insights).
 * A Meta não tem refresh token: guardamos o token longo do usuário (~60 dias, renovado a cada uso pelo fb_exchange_token)
 * e os IDs da Página e do Instagram; o token da Página é pedido na hora pelo publicador.
 */
@Component
class MetaOAuth implements ProvedorOAuth {
    static final List<String> ESCOPOS = List.of("pages_show_list", "pages_read_engagement", "pages_manage_posts", "business_management",
        "instagram_basic", "instagram_content_publish", "instagram_manage_insights", "read_insights");
    private static final Logger log = LoggerFactory.getLogger(MetaOAuth.class);
    private final String appId, segredo, dialogUrl, graph, configId;
    private final boolean revisado;

    MetaOAuth(@Value("${ARARA_META_APP_ID:}") String appId, @Value("${ARARA_META_APP_SECRET:}") String segredo,
              @Value("${ARARA_META_DIALOG_URL:https://www.facebook.com/v23.0/dialog/oauth}") String dialogUrl,
              @Value("${ARARA_META_GRAPH_URL:https://graph.facebook.com/v23.0}") String graph,
              @Value("${ARARA_META_REVISADO:false}") boolean revisado,
              @Value("${ARARA_META_CONFIG_ID:}") String configId) {
        this.configId = configId.strip();
        this.appId = appId.strip(); this.segredo = segredo.strip(); this.dialogUrl = dialogUrl; this.graph = graph.replaceAll("/+$", ""); this.revisado = revisado;
        ClienteHttp.exigirHttps(dialogUrl, this.graph);
    }

    @Override public String codigo() { return "META"; }
    @Override public String nome() { return "Instagram e Facebook"; }
    @Override public boolean configurado() { return !appId.isEmpty() && !segredo.isEmpty(); }
    @Override public List<String> escoposObrigatorios() { return List.of("instagram_content_publish"); }
    @Override public List<String> escoposDesejados() {
        // com a configuração do Login para Empresas (Instagram sem Página), as permissões de Página não existem; as de métricas do Instagram precisam estar na configuração
        return configId.isEmpty() ? List.of("instagram_content_publish", "pages_manage_posts", "instagram_manage_insights", "read_insights")
            : List.of("instagram_content_publish", "instagram_basic", "instagram_manage_insights");
    }

    @Override public String limite() {
        String base = "Precisa de Instagram profissional (Criador ou Empresa) ligado a uma Página do Facebook.";
        return revisado ? base : base + " No beta, só contas cadastradas como testadoras do app conectam.";
    }

    @Override public String urlAutorizacao(String state, String desafio, String redirectUri) {
        var p = new LinkedHashMap<String, String>();
        p.put("client_id", appId); p.put("redirect_uri", redirectUri); p.put("state", state); p.put("response_type", "code");
        if (configId.isEmpty()) p.put("scope", String.join(",", ESCOPOS));
        else { p.put("config_id", configId); p.put("override_default_response_type", "true"); }   // Login do Facebook para Empresas: as permissões vêm da configuração do app
        return ClienteHttp.comQuery(dialogUrl, p);
    }

    @Override public Conexao concluir(String codigo, String verificador, String redirectUri) {
        var curto = exigir(ClienteHttp.get(ClienteHttp.comQuery(graph + "/oauth/access_token", Map.of("client_id", appId, "client_secret", segredo,
            "redirect_uri", redirectUri, "code", codigo)), null, "a Meta"), "trocar o código");
        var longo = trocarLongo(curto.path("access_token").asText(""));
        String token = longo.path("access_token").asText("");
        var eu = exigir(ClienteHttp.get(graph + "/me?fields=id,name", ClienteHttp.bearer(token), "a Meta"), "ler o perfil");
        var perms = exigir(ClienteHttp.get(graph + "/me/permissions", ClienteHttp.bearer(token), "a Meta"), "ler as permissões");
        var concedidas = new ArrayList<String>();
        for (JsonNode p : perms.path("data")) if ("granted".equals(p.path("status").asText())) concedidas.add(p.path("permission").asText());
        var paginas = new ArrayList<Map<String, Object>>();
        var contas = ClienteHttp.get(graph + "/me/accounts?fields=id,name,instagram_business_account%7Bid,username%7D&limit=50", ClienteHttp.bearer(token), "a Meta");
        if (contas.ok()) for (JsonNode pg : contas.corpo().path("data")) {
            var m = new LinkedHashMap<String, Object>();
            m.put("id", pg.path("id").asText()); m.put("nome", pg.path("name").asText());
            var ig = pg.path("instagram_business_account");
            if (!ig.isMissingNode()) { m.put("ig_id", ig.path("id").asText()); m.put("ig_usuario", ig.path("username").asText()); }
            paginas.add(m);
        }
        // a Página escolhida é a primeira com Instagram ligado; o cliente troca depois, se tiver mais de uma
        var escolhida = paginas.stream().filter(p -> p.containsKey("ig_id")).findFirst().orElse(paginas.isEmpty() ? null : paginas.getFirst());
        var det = new LinkedHashMap<String, Object>();
        det.put("paginas", paginas);
        if (escolhida != null) { det.put("pagina_id", escolhida.get("id")); if (escolhida.containsKey("ig_id")) det.put("ig_id", escolhida.get("ig_id")); }
        String conta = escolhida != null && escolhida.containsKey("ig_usuario") ? "@" + escolhida.get("ig_usuario")
            : escolhida != null ? (String) escolhida.get("nome") : eu.path("name").asText("conta Meta");
        return new Conexao(conta, String.join(" ", concedidas), token, expira(longo), det);
    }

    /** O token longo serve de acesso; a cada uso pedimos outro longo para empurrar a validade (60 dias desde o último uso). */
    @Override public Token acesso(String longo) {
        var r = ClienteHttp.get(ClienteHttp.comQuery(graph + "/oauth/access_token", Map.of("grant_type", "fb_exchange_token", "client_id", appId,
            "client_secret", segredo, "fb_exchange_token", longo)), null, "a Meta");
        if (r.status() == 400 || r.status() == 401) {
            int cod = r.corpo().path("error").path("code").asInt();
            if (cod == 190 || cod == 102) throw new ResponseStatusException(HttpStatus.CONFLICT, "invalid_grant");
        }
        if (!r.ok()) { log.warn("Meta respondeu {} ao renovar", r.status()); throw ClienteHttp.falha("a Meta"); }
        String novo = r.corpo().path("access_token").asText(longo);
        return new Token(novo, r.corpo().path("expires_in").asInt(5_184_000), novo.equals(longo) ? null : novo, expira(r.corpo()));
    }

    @Override public boolean revogar(String longo) {
        try { return ClienteHttp.delete(graph + "/me/permissions", ClienteHttp.bearer(longo), "a Meta").ok(); } catch (RuntimeException e) { return false; }
    }

    private JsonNode trocarLongo(String curto) {
        if (curto.isEmpty()) throw ClienteHttp.falha("a Meta");
        return exigir(ClienteHttp.get(ClienteHttp.comQuery(graph + "/oauth/access_token", Map.of("grant_type", "fb_exchange_token", "client_id", appId,
            "client_secret", segredo, "fb_exchange_token", curto)), null, "a Meta"), "pedir o token longo");
    }

    private static Instant expira(JsonNode t) { return Instant.now().plusSeconds(t.path("expires_in").asLong(5_184_000)); }

    private static JsonNode exigir(ClienteHttp.Resposta r, String oque) {
        if (!r.ok()) { log.warn("Meta respondeu {} ao {}", r.status(), oque); throw ClienteHttp.falha("a Meta"); }
        return r.corpo();
    }
}
