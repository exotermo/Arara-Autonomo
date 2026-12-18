package br.com.arara.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.sql.Timestamp;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;

/**
 * Integrações plug and play de cada usuário (marco 110).
 * - OAuth (Google, TikTok, Meta): o usuário clica em Conectar, autoriza no provedor e volta; a API guarda o segredo
 *   cifrado e a esteira pede um token curto da conta dele. Desconectar revoga no provedor e apaga aqui.
 * - Afiliados (Shopee, Mercado Livre, Magalu, Amazon, Hotmart, Kiwify): o usuário cola as credenciais, testamos e guardamos cifrado.
 * - Avisos: resumo do dia por WhatsApp e e-mail e entrega no Drive.
 * Kwai não tem API: aparece como "assistido".
 */
@RestController
class IntegracoesController {
    record Credenciais(@NotNull @Size(max = 6) Map<@Size(max = 40) String, @Size(max = 500) String> campos) {}
    record Avisos(Boolean resumoWhatsapp, Boolean resumoEmail, @Min(6) @Max(23) Integer hora, Boolean driveEntrega) {}
    record EscolhaPagina(@NotNull @Size(min = 1, max = 40) String paginaId) {}

    private static final SecureRandom RNG = new SecureRandom();
    private final JdbcTemplate db;
    private final Map<String, ProvedorOAuth> provedores = new LinkedHashMap<>();
    private final Cofre cofre;
    private final Acesso acesso;
    private final Afiliados afiliados;
    private final String publicUrl;

    IntegracoesController(JdbcTemplate db, List<ProvedorOAuth> lista, Cofre cofre, Acesso acesso, Afiliados afiliados,
                          @Value("${ARARA_PUBLIC_URL:}") String publicUrl) {
        this.db = db; this.cofre = cofre; this.acesso = acesso; this.afiliados = afiliados; this.publicUrl = publicUrl.replaceAll("/+$", "");
        for (String c : List.of("GOOGLE", "TIKTOK", "META"))   // ordem da tela; o Google primeiro (a tela antiga lia items[0])
            lista.stream().filter(p -> p.codigo().equals(c)).findFirst().ifPresent(p -> provedores.put(c.toLowerCase(Locale.ROOT), p));
    }

    /** Precisa de credenciais do app, de endereço público HTTPS (o provedor só devolve o usuário para um endereço cadastrado) e do cofre. */
    private boolean pronto(ProvedorOAuth p) { return p.configurado() && publicUrl.startsWith("https://") && cofre.disponivel(); }

    private String redirectUri(ProvedorOAuth p) { return publicUrl + "/api/v1/public/integracoes/" + p.codigo().toLowerCase(Locale.ROOT) + "/retorno"; }

    private ProvedorOAuth provedor(String slug) {
        var p = provedores.get(slug.toLowerCase(Locale.ROOT));
        if (p == null) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Integração desconhecida");
        return p;
    }

    // ================================================================== listagem

    @GetMapping("/api/v1/me/integracoes")
    Map<String, Object> listar(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        UUID usuario = who.exigirUsuario();
        var itens = new ArrayList<Map<String, Object>>();
        var conexoes = new LinkedHashMap<String, Map<String, Object>>();
        for (var r : db.queryForList("SELECT provider,conta,created_at,status,escopos,detalhes::text AS detalhes FROM social_connection WHERE user_id=?", usuario))
            conexoes.put((String) r.get("provider"), r);
        for (var e : provedores.entrySet()) {
            var p = e.getValue();
            var c = conexoes.get(p.codigo());
            var g = new LinkedHashMap<String, Object>();
            g.put("provider", p.codigo()); g.put("slug", e.getKey()); g.put("nome", p.nome()); g.put("tipo", "oauth");
            g.put("configurado", pronto(p)); g.put("limite", p.limite());
            boolean ativa = c != null && "ATIVA".equals(c.get("status"));
            g.put("conectado", ativa);
            if (c != null) {
                g.put("conta", c.get("conta")); g.put("desde", c.get("created_at")); g.put("status", c.get("status"));
                var tem = new HashSet<>(Arrays.asList(((String) c.get("escopos")).split("[ ,]+")));
                g.put("faltando", p.escoposDesejados().stream().filter(s -> !tem.contains(s)).map(IntegracoesController::rotuloEscopo).toList());
                if ("META".equals(p.codigo())) g.put("paginas", paginas((String) c.get("detalhes")));
            }
            itens.add(g);
        }
        var kwai = new LinkedHashMap<String, Object>();
        kwai.put("provider", "KWAI"); kwai.put("slug", "kwai"); kwai.put("nome", "Kwai"); kwai.put("tipo", "assistido");
        kwai.put("configurado", true); kwai.put("conectado", false);
        kwai.put("limite", "O Kwai não tem API de postagem. No pedido de publicação, você baixa o vídeo, copia a legenda pronta, posta no app e cola aqui o link do post.");
        itens.add(kwai);
        var creds = new LinkedHashMap<String, Map<String, Object>>();
        for (var r : db.queryForList("SELECT provedor,conta,validado_em,ultimo_erro FROM credencial_cliente WHERE user_id=?", usuario)) creds.put((String) r.get("provedor"), r);
        for (var p : Afiliados.PROGRAMAS.values()) {
            var g = new LinkedHashMap<String, Object>();
            var c = creds.get(p.codigo());
            g.put("provider", p.codigo()); g.put("slug", p.codigo().toLowerCase(Locale.ROOT)); g.put("nome", p.nome()); g.put("tipo", "credencial");
            g.put("configurado", cofre.disponivel()); g.put("conectado", c != null);
            g.put("descricao", p.descricao()); if (p.limite() != null) g.put("limite", p.limite());
            g.put("geraLink", p.link()); g.put("leVendas", p.vendas());
            g.put("campos", p.campos().stream().map(f -> {
                var m = new LinkedHashMap<String, Object>(); m.put("nome", f.nome()); m.put("rotulo", f.rotulo()); m.put("segredo", f.segredo());
                if (f.dica() != null) m.put("dica", f.dica());
                return m;
            }).toList());
            if (c != null) { g.put("conta", c.get("conta")); g.put("desde", c.get("validado_em")); if (c.get("ultimo_erro") != null) g.put("erro", c.get("ultimo_erro")); }
            itens.add(g);
        }
        return Map.of("items", itens, "avisos", avisos(usuario));
    }

    private static String rotuloEscopo(String s) {
        return switch (s) {
            case GoogleOAuth.ESCOPO_UPLOAD -> "postar no YouTube";
            case GoogleOAuth.ESCOPO_DRIVE -> "entregar no Drive";
            case GoogleOAuth.ESCOPO_ANALYTICS -> "ler o desempenho (YouTube Analytics)";
            case "video.publish" -> "postar direto";
            case "video.upload" -> "enviar rascunhos";
            case "video.list" -> "ler as métricas dos vídeos";
            case "instagram_content_publish" -> "postar no Instagram";
            case "pages_manage_posts" -> "postar na Página";
            case "instagram_manage_insights", "read_insights" -> "ler as métricas";
            default -> s;
        };
    }

    private static Object paginas(String detalhes) {
        try {
            var n = new com.fasterxml.jackson.databind.ObjectMapper().readTree(detalhes == null ? "{}" : detalhes);
            var out = new ArrayList<Map<String, Object>>();
            for (var p : n.path("paginas")) {
                var m = new LinkedHashMap<String, Object>();
                m.put("id", p.path("id").asText()); m.put("nome", p.path("nome").asText());
                if (p.has("ig_usuario")) m.put("instagram", "@" + p.path("ig_usuario").asText());
                m.put("escolhida", p.path("id").asText().equals(n.path("pagina_id").asText()));
                out.add(m);
            }
            return out;
        } catch (java.io.IOException e) { return List.of(); }
    }

    // ================================================================== OAuth

    @PostMapping("/api/v1/me/integracoes/{slug}/iniciar")
    Map<String, Object> iniciar(@PathVariable String slug, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        var p = provedor(slug);
        acesso.exigirFrente(who, "LINK");   // postar nas redes é da frente 2
        if (!pronto(p)) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "A conexão com " + p.nome() + " ainda não foi configurada neste ambiente");
        UUID usuario = who.exigirUsuario();
        db.update("DELETE FROM oauth_state WHERE expires_at<now()");
        if (db.queryForObject("SELECT count(*) FROM oauth_state WHERE user_id=?", Integer.class, usuario) >= 5)
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "Já há conexões em andamento; termine uma ou aguarde 10 minutos");
        String state = aleatorio(), verificador = aleatorio() + aleatorio();   // 86 caracteres: dentro dos 43 a 128 do PKCE
        db.update("INSERT INTO oauth_state(state_hash,user_id,provider,verifier_cifrado,expires_at) VALUES(?,?,?,?,now()+interval '10 minutes')",
            Sessoes.sha256(state), usuario, p.codigo(), cofre.cifrar(verificador.getBytes(StandardCharsets.UTF_8)));
        return Map.of("url", p.urlAutorizacao(state, desafio(verificador), redirectUri(p)));
    }

    /**
     * Volta do provedor no navegador do usuário. Fica fora do login de propósito: o cookie é SameSite=Strict e não vem num retorno de outro site.
     * Quem vale aqui é o state (uso único, 10 min, amarrado ao usuário que clicou e ao provedor) mais o PKCE quando o provedor usa.
     */
    @GetMapping("/api/v1/public/integracoes/{slug}/retorno")
    ResponseEntity<Void> retorno(@PathVariable String slug, @RequestParam(required = false) String code, @RequestParam(required = false) String state,
                                 @RequestParam(required = false) String error) {
        var p = provedores.get(slug.toLowerCase(Locale.ROOT));
        if (p == null) return voltar("erro=invalido");
        String s = slug.toLowerCase(Locale.ROOT);
        if (state == null || state.length() < 20 || state.length() > 100) return voltar("erro=invalido&provedor=" + s);
        var rows = db.queryForList("DELETE FROM oauth_state WHERE state_hash=? AND provider=? RETURNING user_id,verifier_cifrado,expires_at>now() AS vigente",
            Sessoes.sha256(state), p.codigo());
        if (rows.isEmpty() || !Boolean.TRUE.equals(rows.getFirst().get("vigente"))) return voltar("erro=expirado&provedor=" + s);
        if (error != null || code == null || code.isBlank() || code.length() > 2000) return voltar("erro=negado&provedor=" + s);
        UUID usuario = (UUID) rows.getFirst().get("user_id");
        try {
            var c = p.concluir(code, new String(cofre.decifrar((byte[]) rows.getFirst().get("verifier_cifrado")), StandardCharsets.UTF_8), redirectUri(p));
            var tem = new HashSet<>(Arrays.asList(c.escopos().split("[ ,]+")));
            if (!tem.containsAll(p.escoposObrigatorios())) {   // o usuário desmarcou a permissão de postar
                p.revogar(c.segredo());
                return voltar("erro=permissao&provedor=" + s);
            }
            String conta = c.conta().length() > 200 ? c.conta().substring(0, 200) : c.conta();
            String det = new com.fasterxml.jackson.databind.ObjectMapper().writeValueAsString(c.detalhes());
            db.update("""
                INSERT INTO social_connection(user_id,provider,conta,escopos,refresh_cifrado,segredo_expira_em,detalhes) VALUES(?,?,?,?,?,?,?::jsonb)
                ON CONFLICT (user_id,provider) DO UPDATE SET conta=EXCLUDED.conta,escopos=EXCLUDED.escopos,refresh_cifrado=EXCLUDED.refresh_cifrado,
                  segredo_expira_em=EXCLUDED.segredo_expira_em,detalhes=EXCLUDED.detalhes,access_cifrado=NULL,expira_em=NULL,status='ATIVA',created_at=now(),last_used_at=NULL""",
                usuario, p.codigo(), conta, String.join(" ", tem), cofre.cifrar(c.segredo().getBytes(StandardCharsets.UTF_8)),
                c.segredoExpira() == null ? null : Timestamp.from(c.segredoExpira()), det);
            db.update("INSERT INTO preferencia_aviso(user_id) VALUES(?) ON CONFLICT DO NOTHING", usuario);
            return voltar("conectado=" + s);
        } catch (ResponseStatusException e) {
            return voltar("erro=falha&provedor=" + s);
        } catch (com.fasterxml.jackson.core.JsonProcessingException e) {
            return voltar("erro=falha&provedor=" + s);
        }
    }

    /** Meta: o cliente com mais de uma Página escolhe em qual postar. */
    @PutMapping("/api/v1/me/integracoes/meta/pagina")
    Map<String, Object> escolherPagina(@Valid @RequestBody EscolhaPagina e, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        UUID usuario = who.exigirUsuario();
        var rows = db.queryForList("SELECT detalhes::text AS d FROM social_connection WHERE user_id=? AND provider='META'", usuario);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Conecte o Instagram e Facebook primeiro");
        try {
            var om = new com.fasterxml.jackson.databind.ObjectMapper();
            var n = (com.fasterxml.jackson.databind.node.ObjectNode) om.readTree((String) rows.getFirst().get("d"));
            com.fasterxml.jackson.databind.JsonNode alvo = null;
            for (var p : n.path("paginas")) if (p.path("id").asText().equals(e.paginaId())) alvo = p;
            if (alvo == null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Página não encontrada nesta conta");
            n.put("pagina_id", alvo.path("id").asText());
            if (alvo.has("ig_id")) n.put("ig_id", alvo.path("ig_id").asText()); else n.remove("ig_id");
            String conta = alvo.has("ig_usuario") ? "@" + alvo.path("ig_usuario").asText() : alvo.path("nome").asText();
            db.update("UPDATE social_connection SET detalhes=?::jsonb,conta=? WHERE user_id=? AND provider='META'", om.writeValueAsString(n), conta, usuario);
            return Map.of("paginaId", e.paginaId(), "conta", conta, "instagram", alvo.has("ig_id"));
        } catch (java.io.IOException ex) { throw new IllegalStateException(ex); }
    }

    @DeleteMapping("/api/v1/me/integracoes/{slug}")
    Map<String, Object> desconectar(@PathVariable String slug, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        UUID usuario = who.exigirUsuario();
        String cod = slug.toUpperCase(Locale.ROOT);
        if (Afiliados.PROGRAMAS.containsKey(cod)) {
            int n = db.update("DELETE FROM credencial_cliente WHERE user_id=? AND provedor=?", usuario, cod);
            return Map.of("desconectado", n > 0);
        }
        var p = provedor(slug);
        var rows = db.queryForList("DELETE FROM social_connection WHERE user_id=? AND provider=? RETURNING refresh_cifrado", usuario, p.codigo());
        boolean revogado = false;
        if (!rows.isEmpty() && cofre.disponivel()) {
            try { revogado = p.revogar(new String(cofre.decifrar((byte[]) rows.getFirst().get("refresh_cifrado")), StandardCharsets.UTF_8)); }
            catch (IllegalStateException e) { /* chave trocada: já foi apagado aqui */ }
        }
        var r = new LinkedHashMap<String, Object>();
        r.put("desconectado", !rows.isEmpty()); r.put("revogadoNoProvedor", revogado);
        if ("GOOGLE".equals(p.codigo())) r.put("revogadoNoGoogle", revogado);   // a tela antiga lê este nome
        return r;
    }

    /**
     * Só para a esteira (token de serviço, fora da borda): um token de acesso curto da conta do dono do vídeo, mais os IDs públicos
     * que a postagem precisa (Página e Instagram na Meta, open_id no TikTok). O segredo de longa duração nunca sai.
     */
    @GetMapping("/api/v1/integracoes/{usuario}/{slug}/token")
    Map<String, Object> token(@PathVariable UUID usuario, @PathVariable String slug, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        var p = provedor(slug);
        var rows = db.queryForList("SELECT refresh_cifrado,escopos,detalhes::text AS detalhes FROM social_connection WHERE user_id=? AND provider=? AND status='ATIVA'",
            usuario, p.codigo());
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Esta conta não ligou " + p.nome());
        try {
            var t = p.acesso(new String(cofre.decifrar((byte[]) rows.getFirst().get("refresh_cifrado")), StandardCharsets.UTF_8));
            if (t.novoSegredo() != null)
                db.update("UPDATE social_connection SET refresh_cifrado=?,segredo_expira_em=? WHERE user_id=? AND provider=?",
                    cofre.cifrar(t.novoSegredo().getBytes(StandardCharsets.UTF_8)), t.novoSegredoExpira() == null ? null : Timestamp.from(t.novoSegredoExpira()), usuario, p.codigo());
            db.update("UPDATE social_connection SET last_used_at=now() WHERE user_id=? AND provider=?", usuario, p.codigo());
            var r = new LinkedHashMap<String, Object>();
            r.put("accessToken", t.acesso()); r.put("expiresIn", t.expiraEm()); r.put("escopos", rows.getFirst().get("escopos"));
            var det = new com.fasterxml.jackson.databind.ObjectMapper().readTree((String) rows.getFirst().get("detalhes"));
            for (String k : List.of("pagina_id", "ig_id", "open_id")) if (det.hasNonNull(k)) r.put(k, det.path(k).asText());
            return r;
        } catch (ResponseStatusException e) {
            if (e.getStatusCode() == HttpStatus.CONFLICT) {   // o usuário revogou no provedor: pede para ligar de novo
                db.update("UPDATE social_connection SET status='REVOGADA' WHERE user_id=? AND provider=?", usuario, p.codigo());
                throw new ResponseStatusException(HttpStatus.CONFLICT, "O acesso foi revogado em " + p.nome() + "; o usuário precisa conectar de novo");
            }
            throw e;
        } catch (java.io.IOException e) { throw new IllegalStateException(e); }
    }

    // ================================================================== afiliados

    @PutMapping("/api/v1/me/integracoes/{slug}/credenciais")
    Map<String, Object> credenciais(@PathVariable String slug, @Valid @RequestBody Credenciais body, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        UUID usuario = who.exigirUsuario();
        String cod = slug.toUpperCase(Locale.ROOT);
        Afiliados.programa(cod);
        if (!cofre.disponivel()) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "O cofre de credenciais não está configurado neste ambiente");
        String conta = afiliados.validar(cod, body.campos());
        afiliados.salvar(usuario, cod, body.campos(), conta);
        return Map.of("provider", cod, "conectado", true, "conta", conta);
    }

    /** Mostra como fica um link com as credenciais salvas (sem gravar nada): o cliente confere antes do primeiro vídeo. */
    @PostMapping("/api/v1/me/integracoes/afiliados/converter")
    Map<String, Object> converter(@RequestBody Map<String, String> body, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        String url = body.getOrDefault("url", "");
        if (url.length() > 2000 || !url.startsWith("https://")) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Informe um link https da loja");
        String loja = Afiliados.lojaDaUrl(url);
        if (loja == null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Loja não reconhecida: Shopee, Mercado Livre, Magalu ou Amazon");
        var c = afiliados.converter(who.exigirUsuario(), url);
        var r = new LinkedHashMap<String, Object>();
        r.put("loja", loja); r.put("convertido", c != null); r.put("url", c == null ? url : c.url());
        return r;
    }

    // ================================================================== avisos

    private Map<String, Object> avisos(UUID usuario) {
        var rows = db.queryForList("SELECT resumo_whatsapp,resumo_email,hora,drive_entrega FROM preferencia_aviso WHERE user_id=?", usuario);
        var r = new LinkedHashMap<String, Object>();
        var a = rows.isEmpty() ? Map.<String, Object>of() : rows.getFirst();
        r.put("resumoWhatsapp", a.getOrDefault("resumo_whatsapp", true)); r.put("resumoEmail", a.getOrDefault("resumo_email", true));
        r.put("hora", a.getOrDefault("hora", 20)); r.put("driveEntrega", a.getOrDefault("drive_entrega", false));
        return r;
    }

    @PutMapping("/api/v1/me/integracoes/avisos")
    Map<String, Object> salvarAvisos(@Valid @RequestBody Avisos a, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        UUID usuario = who.exigirUsuario();
        db.update("INSERT INTO preferencia_aviso(user_id) VALUES(?) ON CONFLICT DO NOTHING", usuario);
        db.update("""
            UPDATE preferencia_aviso SET resumo_whatsapp=coalesce(?,resumo_whatsapp),resumo_email=coalesce(?,resumo_email),hora=coalesce(?,hora),
              drive_entrega=coalesce(?,drive_entrega),updated_at=now() WHERE user_id=?""",
            a.resumoWhatsapp(), a.resumoEmail(), a.hora() == null ? null : a.hora().shortValue(), a.driveEntrega(), usuario);
        return avisos(usuario);
    }

    // ================================================================== util

    private ResponseEntity<Void> voltar(String resultado) {
        return ResponseEntity.status(HttpStatus.FOUND).location(URI.create(publicUrl + "/#/integracoes?" + resultado)).header(HttpHeaders.CACHE_CONTROL, "no-store")
            .header("Referrer-Policy", "no-referrer").build();
    }

    private static String aleatorio() { byte[] b = new byte[32]; RNG.nextBytes(b); return Base64.getUrlEncoder().withoutPadding().encodeToString(b); }

    private static String desafio(String verificador) {
        try { return Base64.getUrlEncoder().withoutPadding().encodeToString(MessageDigest.getInstance("SHA-256").digest(verificador.getBytes(StandardCharsets.US_ASCII))); }
        catch (java.security.NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }
}
