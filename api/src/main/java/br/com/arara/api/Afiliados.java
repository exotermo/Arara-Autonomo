package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import java.math.BigDecimal;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;
import java.util.regex.Pattern;

/**
 * Programas de afiliado e lojas do cliente (marco 110). Cada cliente cola as próprias credenciais; elas são testadas
 * antes de salvar e ficam cifradas no cofre. Dois papéis:
 * - link: converter a URL do produto aprovado no link de afiliado do cliente (Shopee pela API; ML, Magalu e Amazon pelo ID);
 * - vendas: ler vendas e comissões (Shopee, Hotmart, Kiwify) para o resumo e para a nota do Radar.
 * Corpos de resposta e credenciais nunca vão a log.
 */
@Component
class Afiliados {
    record Campo(String nome, String rotulo, boolean segredo, Pattern formato, String dica) {}
    record Programa(String codigo, String nome, boolean link, boolean vendas, List<Campo> campos, String descricao, String limite) {}
    record Venda(String pedidoRef, String produto, String produtoRef, LocalDate dia, BigDecimal valor, BigDecimal comissao, String status) {}
    record Conversao(String url, String conversor) {}

    private static final Logger log = LoggerFactory.getLogger(Afiliados.class);
    private static final ZoneId SP = ZoneId.of("America/Sao_Paulo");
    private static final Pattern QUALQUER = Pattern.compile("^[\\x21-\\x7e]{4,300}$");

    static final Map<String, Programa> PROGRAMAS = new LinkedHashMap<>();
    static {
        PROGRAMAS.put("SHOPEE", new Programa("SHOPEE", "Shopee", true, true, List.of(
            new Campo("appId", "AppID", false, Pattern.compile("^\\d{5,20}$"), "Portal de afiliados → Ferramentas → API aberta"),
            new Campo("secret", "Secret", true, Pattern.compile("^[A-Za-z0-9]{16,128}$"), "Mostrado uma vez ao criar a credencial")),
            "Gera o link curto de afiliado do produto aprovado e lê comissões reais.",
            "A Shopee libera a API de afiliados por pedido no portal."));
        PROGRAMAS.put("MERCADO_LIVRE", new Programa("MERCADO_LIVRE", "Mercado Livre", true, false, List.of(
            new Campo("etiqueta", "Etiqueta de afiliado", false, Pattern.compile("^[A-Za-z0-9_-]{2,40}$"), "Aparece no link gerado pelo Programa de Afiliados")),
            "Aplica a sua etiqueta ao link do produto.",
            "O Mercado Livre não tem API pública de comissões para afiliados: as vendas ficam no painel deles."));
        PROGRAMAS.put("MAGALU", new Programa("MAGALU", "Magalu", true, false, List.of(
            new Campo("loja", "Nome da loja Parceiro Magalu", false, Pattern.compile("^[a-z0-9]{3,40}$"), "O que vem depois de magazinevoce.com.br/")),
            "Troca o link da Magalu pelo da sua loja Parceiro Magalu.",
            "Sem API pública de comissões: as vendas ficam no painel do Parceiro Magalu."));
        PROGRAMAS.put("AMAZON", new Programa("AMAZON", "Amazon", true, false, List.of(
            new Campo("tag", "Tag de associado", false, Pattern.compile("^[A-Za-z0-9-]{2,40}-2\\d$"), "Ex.: minhaloja-20, no topo do painel de Associados")),
            "Aplica a sua tag de associado ao link do produto.",
            "As comissões da Amazon só saem pela API de produtos, liberada depois de vendas mínimas."));
        PROGRAMAS.put("HOTMART", new Programa("HOTMART", "Hotmart", false, true, List.of(
            new Campo("clientId", "Client ID", false, QUALQUER, "Ferramentas → Credenciais Hotmart"),
            new Campo("clientSecret", "Client Secret", true, QUALQUER, null),
            new Campo("basic", "Basic", true, Pattern.compile("^(Basic )?[A-Za-z0-9+/=]{8,400}$"), "O campo Basic da mesma tela")),
            "Lê vendas e comissões dos seus produtos digitais.", null));
        PROGRAMAS.put("KIWIFY", new Programa("KIWIFY", "Kiwify", false, true, List.of(
            new Campo("clientId", "Client ID", false, QUALQUER, "Apps → API → Criar chave"),
            new Campo("clientSecret", "Client Secret", true, QUALQUER, null),
            new Campo("accountId", "Account ID", false, QUALQUER, null)),
            "Lê vendas e comissões dos seus produtos digitais.", null));
    }

    private final JdbcTemplate db;
    private final Cofre cofre;
    private final ObjectMapper json;
    private final String shopeeUrl, hotmartAuth, hotmartApi, kiwifyApi;

    Afiliados(JdbcTemplate db, Cofre cofre, ObjectMapper json,
              @Value("${ARARA_SHOPEE_AFILIADO_URL:https://open-api.affiliate.shopee.com.br/graphql}") String shopeeUrl,
              @Value("${ARARA_HOTMART_AUTH_URL:https://api-sec-vlc.hotmart.com/security/oauth/token}") String hotmartAuth,
              @Value("${ARARA_HOTMART_API_URL:https://developers.hotmart.com}") String hotmartApi,
              @Value("${ARARA_KIWIFY_API_URL:https://public-api.kiwify.com}") String kiwifyApi) {
        this.db = db; this.cofre = cofre; this.json = json;
        this.shopeeUrl = shopeeUrl; this.hotmartAuth = hotmartAuth; this.hotmartApi = hotmartApi.replaceAll("/+$", ""); this.kiwifyApi = kiwifyApi.replaceAll("/+$", "");
        ClienteHttp.exigirHttps(shopeeUrl, hotmartAuth, this.hotmartApi, this.kiwifyApi);
    }

    // ------------------------------------------------------------------ credenciais

    /** Confere o formato, testa no programa e devolve o rótulo da conta. 400 com mensagem clara quando não serve. */
    String validar(String provedor, Map<String, String> campos) {
        var p = programa(provedor);
        for (Campo c : p.campos()) {
            String v = campos.getOrDefault(c.nome(), "").strip();
            if (v.isEmpty()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Preencha " + c.rotulo());
            if (!c.formato().matcher(v).matches()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, c.rotulo() + " não está no formato esperado");
        }
        return switch (provedor) {
            case "SHOPEE" -> {
                var r = shopee(campos, "{productOfferV2(limit:1){nodes{itemId}}}");
                if (r == null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "A Shopee recusou o AppID ou o Secret");
                yield "AppID " + campos.get("appId").strip();
            }
            case "MERCADO_LIVRE" -> "etiqueta " + campos.get("etiqueta").strip();
            case "MAGALU" -> "magazinevoce.com.br/" + loja(campos);
            case "AMAZON" -> "tag " + campos.get("tag").strip();
            case "HOTMART" -> { hotmartToken(campos); yield "Client ID …" + fim(campos.get("clientId")); }
            case "KIWIFY" -> { kiwifyToken(campos); yield "conta …" + fim(campos.get("accountId")); }
            default -> throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        };
    }

    void salvar(UUID usuario, String provedor, Map<String, String> campos, String conta) {
        var limpo = new LinkedHashMap<String, String>();
        for (Campo c : programa(provedor).campos()) limpo.put(c.nome(), campos.get(c.nome()).strip());
        byte[] cifrado;
        try { cifrado = cofre.cifrar(json.writeValueAsBytes(limpo)); } catch (com.fasterxml.jackson.core.JsonProcessingException e) { throw new IllegalStateException(e); }
        db.update("""
            INSERT INTO credencial_cliente(user_id,provedor,campos_cifrados,conta) VALUES(?,?,?,?)
            ON CONFLICT (user_id,provedor) DO UPDATE SET campos_cifrados=EXCLUDED.campos_cifrados,conta=EXCLUDED.conta,validado_em=now(),ultimo_erro=NULL""",
            usuario, provedor, cifrado, conta);
    }

    Map<String, String> campos(UUID usuario, String provedor) {
        var rows = db.queryForList("SELECT campos_cifrados FROM credencial_cliente WHERE user_id=? AND provedor=?", usuario, provedor);
        if (rows.isEmpty() || !cofre.disponivel()) return null;
        try {
            JsonNode n = json.readTree(cofre.decifrar((byte[]) rows.getFirst().get("campos_cifrados")));
            var m = new LinkedHashMap<String, String>();
            n.fields().forEachRemaining(e -> m.put(e.getKey(), e.getValue().asText()));
            return m;
        } catch (java.io.IOException | IllegalStateException e) { return null; }
    }

    // ------------------------------------------------------------------ links

    /** Loja da URL do produto (SHOPEE, MERCADO_LIVRE, MAGALU, AMAZON) ou null. */
    static String lojaDaUrl(String url) {
        String h;
        try { h = URI.create(url).getHost(); } catch (IllegalArgumentException e) { return null; }
        if (h == null) return null;
        h = h.toLowerCase(Locale.ROOT);
        if (h.endsWith("shopee.com.br") || h.equals("shope.ee") || h.equals("s.shopee.com.br")) return "SHOPEE";
        if (h.endsWith("mercadolivre.com.br") || h.endsWith("mercadolivre.com") || h.endsWith("mercadolibre.com")) return "MERCADO_LIVRE";
        if (h.endsWith("magazineluiza.com.br") || h.endsWith("magazinevoce.com.br") || h.endsWith("magalu.com")) return "MAGALU";
        if (h.endsWith("amazon.com.br") || h.equals("amzn.to")) return "AMAZON";
        return null;
    }

    private static final Pattern EXEMPLO = Pattern.compile("(?i)[?&=/-](su[ao]-?tag|seu-?(id|tag)|your-?(tag|id))");

    /** Link com tag ou ID de exemplo (o texto de ajuda copiado como se fosse o dado): não paga comissão a ninguém. */
    static boolean linkDeExemplo(String url) { return url != null && EXEMPLO.matcher(url).find(); }

    /** Converte a URL no link de afiliado do dono, se ele ligou o programa daquela loja. Null = fica a original. */
    Conversao converter(UUID usuario, String url) {
        String loja = lojaDaUrl(url);
        if (loja == null || usuario == null) return null;
        var c = campos(usuario, loja);
        if (c == null) return null;
        try {
            String novo = converterCom(loja, c, url);
            return novo == null || novo.equals(url) ? null : new Conversao(novo, loja);
        } catch (RuntimeException e) {
            db.update("UPDATE credencial_cliente SET ultimo_erro=? WHERE user_id=? AND provedor=?", "Não consegui gerar o link agora", usuario, loja);
            return null;
        }
    }

    String converterCom(String loja, Map<String, String> c, String url) {
        return switch (loja) {
            case "SHOPEE" -> {
                var r = shopee(c, "mutation{generateShortLink(input:{originUrl:" + json.valueToTree(url) + ",subIds:[\"arara\"]}){shortLink}}");
                String s = r == null ? "" : r.path("generateShortLink").path("shortLink").asText("");
                yield s.startsWith("https://") ? s : null;
            }
            case "MERCADO_LIVRE" -> comParametros(url, Map.of("matt_word", c.get("etiqueta"), "matt_tool", "arara"));
            case "AMAZON" -> {
                var m = Pattern.compile("/(?:dp|gp/product)/([A-Z0-9]{10})").matcher(url);
                yield m.find() ? "https://www.amazon.com.br/dp/" + m.group(1) + "?tag=" + ClienteHttp.enc(c.get("tag")) : comParametros(url, Map.of("tag", c.get("tag")));
            }
            case "MAGALU" -> {
                var u = URI.create(url);
                String caminho = u.getPath() == null ? "/" : u.getPath();
                if (u.getHost().toLowerCase(Locale.ROOT).endsWith("magazinevoce.com.br")) caminho = caminho.replaceFirst("^/[^/]+", "");
                yield "https://www.magazinevoce.com.br/" + loja(c) + caminho;
            }
            default -> null;
        };
    }

    private static String loja(Map<String, String> c) {
        String l = c.get("loja").strip();
        return l.startsWith("magazine") ? l : "magazine" + l;
    }

    private static String comParametros(String url, Map<String, String> q) {
        var u = URI.create(url);
        var b = new StringBuilder(u.getScheme() + "://" + u.getRawAuthority() + (u.getRawPath() == null ? "" : u.getRawPath()));
        String atual = u.getRawQuery() == null ? "" : u.getRawQuery();
        var partes = new ArrayList<String>();
        for (String p : atual.split("&")) if (!p.isEmpty() && q.keySet().stream().noneMatch(k -> p.startsWith(k + "="))) partes.add(p);
        q.forEach((k, v) -> partes.add(ClienteHttp.enc(k) + "=" + ClienteHttp.enc(v)));
        return b.append('?').append(String.join("&", partes)).toString();
    }

    // ------------------------------------------------------------------ vendas

    List<Venda> vendas(String provedor, Map<String, String> c, LocalDate de, LocalDate ate) {
        return switch (provedor) {
            case "SHOPEE" -> vendasShopee(c, de, ate);
            case "HOTMART" -> vendasHotmart(c, de, ate);
            case "KIWIFY" -> vendasKiwify(c, de, ate);
            default -> List.of();
        };
    }

    private List<Venda> vendasShopee(Map<String, String> c, LocalDate de, LocalDate ate) {
        long ini = de.atStartOfDay(SP).toEpochSecond(), fim = ate.plusDays(1).atStartOfDay(SP).toEpochSecond() - 1;
        var r = shopee(c, "{conversionReport(purchaseTimeStart:" + ini + ",purchaseTimeEnd:" + fim + ",limit:500){nodes{purchaseTime conversionId totalCommission "
            + "orders{orderId orderStatus items{itemId itemName itemPrice itemTotalCommission}}}}}");
        var out = new ArrayList<Venda>();
        if (r == null) return out;
        for (JsonNode n : r.path("conversionReport").path("nodes")) {
            LocalDate dia = java.time.Instant.ofEpochSecond(n.path("purchaseTime").asLong()).atZone(SP).toLocalDate();
            for (JsonNode o : n.path("orders")) for (JsonNode i : o.path("items")) {
                out.add(new Venda(o.path("orderId").asText() + ":" + i.path("itemId").asText(), i.path("itemName").asText(null), i.path("itemId").asText(null),
                    dia, num(i.path("itemPrice")), num(i.path("itemTotalCommission")), o.path("orderStatus").asText(null)));
            }
        }
        return out;
    }

    private List<Venda> vendasHotmart(Map<String, String> c, LocalDate de, LocalDate ate) {
        String token = hotmartToken(c);
        long ini = de.atStartOfDay(SP).toInstant().toEpochMilli(), fim = ate.plusDays(1).atStartOfDay(SP).toInstant().toEpochMilli() - 1;
        var r = ClienteHttp.get(hotmartApi + "/payments/api/v1/sales/commissions?start_date=" + ini + "&end_date=" + fim + "&max_results=500",
            ClienteHttp.bearer(token), "a Hotmart");
        var out = new ArrayList<Venda>();
        if (!r.ok()) { log.warn("Hotmart respondeu {} às comissões", r.status()); return out; }
        for (JsonNode it : r.corpo().path("items")) {
            String tx = it.path("transaction").asText();
            BigDecimal com = BigDecimal.ZERO;
            for (JsonNode cm : it.path("commissions")) com = com.add(num(cm.path("commission").path("value")));
            out.add(new Venda(tx, it.path("product").path("name").asText(null), it.path("product").path("id").asText(null),
                de, null, com, null));
        }
        return out;
    }

    private List<Venda> vendasKiwify(Map<String, String> c, LocalDate de, LocalDate ate) {
        String token = kiwifyToken(c);
        var r = ClienteHttp.get(kiwifyApi + "/v1/sales?start_date=" + de + "&end_date=" + ate + "&page_size=100",
            Map.of("Authorization", "Bearer " + token, "x-kiwify-account-id", c.get("accountId")), "a Kiwify");
        var out = new ArrayList<Venda>();
        if (!r.ok()) { log.warn("Kiwify respondeu {} às vendas", r.status()); return out; }
        for (JsonNode s : r.corpo().path("data")) {
            String criado = s.path("created_at").asText("");
            LocalDate dia = criado.length() >= 10 ? LocalDate.parse(criado.substring(0, 10)) : de;
            // valores da Kiwify vêm em centavos
            out.add(new Venda(s.path("id").asText(), s.path("product").path("name").asText(null), s.path("product").path("id").asText(null), dia,
                centavos(s.path("payment").path("charge_amount")), centavos(s.path("payment").path("net_amount")), s.path("status").asText(null)));
        }
        return out;
    }

    // ------------------------------------------------------------------ clientes HTTP

    /** GraphQL da Shopee com a assinatura SHA256(appId + timestamp + corpo + secret). Null quando recusa as credenciais. */
    private JsonNode shopee(Map<String, String> c, String query) {
        ObjectNode corpo = json.createObjectNode().put("query", query);
        String payload = corpo.toString(), app = c.get("appId").strip();
        for (int tentativa = 1; ; tentativa++) {
            String ts = String.valueOf(System.currentTimeMillis() / 1000);   // nova assinatura a cada tentativa
            String assinatura = sha256(app + ts + payload + c.get("secret").strip());
            var r = ClienteHttp.postJson(shopeeUrl, payload, Map.of("Authorization", "SHA256 Credential=" + app + ", Timestamp=" + ts + ", Signature=" + assinatura), "a Shopee");
            if (r.corpo().path("errors").size() > 0) {
                int cod = r.corpo().path("errors").get(0).path("extensions").path("code").asInt();
                if (cod == 10020 || cod == 10031 || cod == 10032 || cod == 10033 || cod == 10034 || cod == 10035 || r.status() == 401 || r.status() == 403) return null;
                // 10000 ("System Error") é intermitente na API da Shopee: a mesma consulta alterna entre erro e sucesso.
                if (cod == 10000 && tentativa < SHOPEE_TENTATIVAS) { esperar(tentativa); continue; }
                log.warn("Shopee devolveu erro {} na API de afiliados", cod);
                throw ClienteHttp.falha("a Shopee");
            }
            if (!r.ok()) { if (r.status() == 401 || r.status() == 403) return null; throw ClienteHttp.falha("a Shopee"); }
            return r.corpo().path("data");
        }
    }

    private static final int SHOPEE_TENTATIVAS = 5;

    private static void esperar(int tentativa) {
        try { Thread.sleep(700L * tentativa); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
    }

    private String hotmartToken(Map<String, String> c) {
        String basic = c.get("basic").strip();
        if (!basic.startsWith("Basic ")) basic = "Basic " + basic;
        var r = ClienteHttp.postForm(ClienteHttp.comQuery(hotmartAuth, Map.of("grant_type", "client_credentials", "client_id", c.get("clientId").strip(),
            "client_secret", c.get("clientSecret").strip())), Map.of(), Map.of("Authorization", basic), "a Hotmart");
        String t = r.corpo().path("access_token").asText("");
        if (r.status() == 401 || r.status() == 400 || r.status() == 403) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "A Hotmart recusou as credenciais");
        if (!r.ok() || t.isEmpty()) throw ClienteHttp.falha("a Hotmart");
        return t;
    }

    private String kiwifyToken(Map<String, String> c) {
        var r = ClienteHttp.postForm(kiwifyApi + "/v1/oauth/token", Map.of("client_id", c.get("clientId").strip(), "client_secret", c.get("clientSecret").strip()),
            null, "a Kiwify");
        String t = r.corpo().path("access_token").asText("");
        if (r.status() == 401 || r.status() == 400 || r.status() == 403) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "A Kiwify recusou as credenciais");
        if (!r.ok() || t.isEmpty()) throw ClienteHttp.falha("a Kiwify");
        return t;
    }

    // ------------------------------------------------------------------ util

    static Programa programa(String provedor) {
        var p = PROGRAMAS.get(provedor);
        if (p == null) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Programa desconhecido");
        return p;
    }

    private static String fim(String s) { s = s.strip(); return s.length() <= 4 ? s : s.substring(s.length() - 4); }

    private static BigDecimal num(JsonNode n) {
        if (n == null || n.isMissingNode() || n.isNull()) return null;
        try { return new BigDecimal(n.asText()); } catch (NumberFormatException e) { return null; }
    }

    private static BigDecimal centavos(JsonNode n) { var v = num(n); return v == null ? null : v.movePointLeft(2); }

    static String sha256(String s) {
        try {
            var h = MessageDigest.getInstance("SHA-256").digest(s.getBytes(StandardCharsets.UTF_8));
            var sb = new StringBuilder();
            for (byte b : h) sb.append(String.format("%02x", b));
            return sb.toString();
        } catch (java.security.NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }

    static String base64(String s) { return Base64.getEncoder().encodeToString(s.getBytes(StandardCharsets.UTF_8)); }
}
