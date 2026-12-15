package br.com.arara.api;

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
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Redes ligadas por cada usuário, "clique e pronto": o usuário autoriza no Google, a API guarda o refresh token cifrado e a esteira de
 * postagem pede um token de acesso curto para a conta dele. Desconectar revoga no Google e apaga aqui.
 */
@RestController
class IntegracoesController {
    private static final SecureRandom RNG = new SecureRandom();
    private final JdbcTemplate db;
    private final GoogleOAuth google;
    private final Cofre cofre;
    private final Acesso acesso;
    private final Autenticacao auth;

    IntegracoesController(JdbcTemplate db, GoogleOAuth google, Cofre cofre, Acesso acesso, Autenticacao auth) { this.db = db; this.google = google; this.cofre = cofre; this.acesso = acesso; this.auth = auth; }

    @GetMapping("/api/v1/me/integracoes")
    Map<String, Object> listar(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        var c = db.queryForList("SELECT conta,created_at AS \"desde\",status FROM social_connection WHERE user_id=? AND provider='GOOGLE'", who.exigirUsuario());
        var g = new LinkedHashMap<String, Object>();
        g.put("provider", "GOOGLE"); g.put("configurado", google.configurado() && cofre.disponivel());
        g.put("conectado", !c.isEmpty() && "ATIVA".equals(c.getFirst().get("status")));
        if (!c.isEmpty()) { g.put("conta", c.getFirst().get("conta")); g.put("desde", c.getFirst().get("desde")); g.put("status", c.getFirst().get("status")); }
        return Map.of("items", java.util.List.of(g));
    }

    @PostMapping("/api/v1/me/integracoes/google/iniciar")
    Map<String, Object> iniciar(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        acesso.exigirFrente(who, "LINK");   // postar nas redes é da frente 2
        if (!google.configurado() || !cofre.disponivel()) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "A conexão com o Google ainda não foi configurada neste ambiente");
        UUID usuario = who.exigirUsuario();
        db.update("DELETE FROM oauth_state WHERE expires_at<now()");
        if (db.queryForObject("SELECT count(*) FROM oauth_state WHERE user_id=?", Integer.class, usuario) >= 5) throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "Já há conexões em andamento; termine uma ou aguarde 10 minutos");
        String state = aleatorio(), verificador = aleatorio() + aleatorio();   // 86 caracteres: dentro dos 43 a 128 do PKCE
        db.update("INSERT INTO oauth_state(state_hash,user_id,provider,verifier_cifrado,expires_at) VALUES(?,?,'GOOGLE',?,now()+interval '10 minutes')",
            Sessoes.sha256(state), usuario, cofre.cifrar(verificador.getBytes(StandardCharsets.UTF_8)));
        return Map.of("url", google.urlAutorizacao(state, desafio(verificador)));
    }

    /**
     * Volta do Google no navegador do usuário. Fica fora do login de propósito: o cookie é SameSite=Strict e não vem num retorno de outro site.
     * Quem vale aqui é o state (uso único, 10 min, amarrado ao usuário que clicou) mais o PKCE.
     */
    @GetMapping("/api/v1/public/integracoes/google/retorno")
    ResponseEntity<Void> retorno(@RequestParam(required = false) String code, @RequestParam(required = false) String state, @RequestParam(required = false) String error) {
        if (state == null || state.length() < 20 || state.length() > 100) return voltar("erro=invalido");
        var rows = db.queryForList("DELETE FROM oauth_state WHERE state_hash=? AND provider='GOOGLE' RETURNING user_id,verifier_cifrado,expires_at>now() AS vigente", Sessoes.sha256(state));
        if (rows.isEmpty() || !Boolean.TRUE.equals(rows.getFirst().get("vigente"))) return voltar("erro=expirado");
        if (error != null || code == null || code.isBlank() || code.length() > 2000) return voltar("erro=negado");
        UUID usuario = (UUID) rows.getFirst().get("user_id");
        try {
            var t = google.trocarCodigo(code, new String(cofre.decifrar((byte[]) rows.getFirst().get("verifier_cifrado")), StandardCharsets.UTF_8));
            String refresh = t.path("refresh_token").asText(""), acessoTok = t.path("access_token").asText("");
            if (refresh.isEmpty() || acessoTok.isEmpty()) return voltar("erro=invalido");
            if (!(" " + t.path("scope").asText("") + " ").contains(" " + GoogleOAuth.ESCOPO_UPLOAD + " ")) {   // o usuário desmarcou a permissão de postar
                google.revogar(refresh);
                return voltar("erro=permissao");
            }
            String conta = google.usuario(acessoTok).path("email").asText("conta Google");
            if (conta.length() > 200) conta = conta.substring(0, 200);
            db.update("""
                INSERT INTO social_connection(user_id,provider,conta,escopos,refresh_cifrado) VALUES(?,'GOOGLE',?,?,?)
                ON CONFLICT (user_id,provider) DO UPDATE SET conta=EXCLUDED.conta,escopos=EXCLUDED.escopos,refresh_cifrado=EXCLUDED.refresh_cifrado,status='ATIVA',created_at=now(),last_used_at=NULL""",
                usuario, conta, t.path("scope").asText(""), cofre.cifrar(refresh.getBytes(StandardCharsets.UTF_8)));
            return voltar("conectado=google");
        } catch (ResponseStatusException e) { return voltar("erro=falha"); }
    }

    @DeleteMapping("/api/v1/me/integracoes/google")
    Map<String, Object> desconectar(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        var rows = db.queryForList("DELETE FROM social_connection WHERE user_id=? AND provider='GOOGLE' RETURNING refresh_cifrado", who.exigirUsuario());
        boolean revogado = false;
        if (!rows.isEmpty() && cofre.disponivel()) {
            try { revogado = google.revogar(new String(cofre.decifrar((byte[]) rows.getFirst().get("refresh_cifrado")), StandardCharsets.UTF_8)); } catch (IllegalStateException e) { /* chave trocada: já foi apagado aqui */ }
        }
        return Map.of("desconectado", !rows.isEmpty(), "revogadoNoGoogle", revogado);
    }

    /** Só para a esteira de postagem (token de serviço, fora da borda): um token de acesso curto da conta do dono do vídeo. O refresh token nunca sai. */
    @GetMapping("/api/v1/integracoes/{usuario}/google/token")
    Map<String, Object> token(@PathVariable UUID usuario, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        var rows = db.queryForList("SELECT refresh_cifrado FROM social_connection WHERE user_id=? AND provider='GOOGLE' AND status='ATIVA'", usuario);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Esta conta não ligou o Google");
        try {
            var t = google.renovar(new String(cofre.decifrar((byte[]) rows.getFirst().get("refresh_cifrado")), StandardCharsets.UTF_8));
            db.update("UPDATE social_connection SET last_used_at=now() WHERE user_id=? AND provider='GOOGLE'", usuario);
            return Map.of("accessToken", t.path("access_token").asText(), "expiresIn", t.path("expires_in").asInt(300));
        } catch (ResponseStatusException e) {
            if (e.getStatusCode() == HttpStatus.CONFLICT) {   // o usuário revogou no Google: pede para ligar de novo
                db.update("UPDATE social_connection SET status='REVOGADA' WHERE user_id=? AND provider='GOOGLE'", usuario);
                throw new ResponseStatusException(HttpStatus.CONFLICT, "O acesso foi revogado no Google; o usuário precisa conectar de novo");
            }
            throw e;
        }
    }

    private ResponseEntity<Void> voltar(String resultado) {
        String base = google.publicUrl().isEmpty() ? "" : google.publicUrl();
        return ResponseEntity.status(HttpStatus.FOUND).location(URI.create(base + "/#/integracoes?" + resultado)).header(HttpHeaders.CACHE_CONTROL, "no-store")
            .header("Referrer-Policy", "no-referrer").build();
    }

    private static String aleatorio() { byte[] b = new byte[32]; RNG.nextBytes(b); return Base64.getUrlEncoder().withoutPadding().encodeToString(b); }

    private static String desafio(String verificador) {
        try { return Base64.getUrlEncoder().withoutPadding().encodeToString(MessageDigest.getInstance("SHA-256").digest(verificador.getBytes(StandardCharsets.US_ASCII))); }
        catch (java.security.NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }
}
