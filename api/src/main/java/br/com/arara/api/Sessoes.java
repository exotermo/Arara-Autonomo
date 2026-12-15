package br.com.arara.api;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Optional;
import java.util.UUID;

/** Sessões de usuário: o token vai só no cookie; no banco fica o SHA-256 (um vazamento do banco não dá sessão). */
@Component
class Sessoes {
    static final String COOKIE = "arara_sessao";
    static final int ABSOLUTA_S = 7 * 24 * 3600;
    private static final SecureRandom RNG = new SecureRandom();
    private final JdbcTemplate db;

    Sessoes(JdbcTemplate db) { this.db = db; }

    static String novoToken() { byte[] b = new byte[32]; RNG.nextBytes(b); return Base64.getUrlEncoder().withoutPadding().encodeToString(b); }

    static String sha256(String texto) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(texto.getBytes(StandardCharsets.UTF_8))); }
        catch (java.security.NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }

    String criar(UUID userId, String ip, String agent) {
        String token = novoToken();
        db.update("INSERT INTO user_session(id,token_hash,user_id,expires_at,ip,agent) VALUES(?,?,?,now()+make_interval(secs => ?),?,?)",
            UUID.randomUUID(), sha256(token), userId, ABSOLUTA_S, ip, agent == null ? null : agent.substring(0, Math.min(200, agent.length())));
        return token;
    }

    Optional<Principal> resolver(String token) {
        if (token == null || token.length() < 20 || token.length() > 100) return Optional.empty();
        var rows = db.queryForList("""
            SELECT s.id,s.user_id,u.role FROM user_session s JOIN app_user u ON u.id=s.user_id
            WHERE s.token_hash=? AND s.revoked_at IS NULL AND s.expires_at>now() AND s.last_seen>now()-interval '12 hours'
              AND u.disabled_at IS NULL""", sha256(token));
        if (rows.isEmpty()) return Optional.empty();
        var r = rows.getFirst();
        db.update("UPDATE user_session SET last_seen=now() WHERE id=? AND last_seen<now()-interval '1 minute'", r.get("id"));
        return Optional.of(new Principal(Principal.Tipo.USER, (UUID) r.get("user_id"), (String) r.get("role"), (UUID) r.get("id")));
    }

    void revogar(String token) {
        if (token != null) db.update("UPDATE user_session SET revoked_at=now() WHERE token_hash=? AND revoked_at IS NULL", sha256(token));
    }

    void revogarOutras(UUID userId, UUID manter) {
        db.update("UPDATE user_session SET revoked_at=now() WHERE user_id=? AND revoked_at IS NULL AND id<>?", userId, manter);
    }
}
