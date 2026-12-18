package br.com.arara.api;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import java.security.SecureRandom;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Chaves de API de usuário. Formato {@code ak_<8 letras>_<43 caracteres>}; só o SHA-256 vai ao banco (a chave tem 256 bits de acaso, então
 * um hash simples basta) e a chave inteira aparece uma única vez. Vale só na API aberta (/api/v1/open), limitada aos escopos escolhidos.
 */
@Component
class ApiKeys {
    static final String PREFIXO = "ak_";
    static final int MAXIMO = 10, LIMITE_POR_MINUTO = 60;
    /** Escopo → frente que o plano precisa ter (null: qualquer frente). */
    static final Map<String, String> ESCOPOS = Map.of("projects:read", "VIDEO3D", "projects:write", "VIDEO3D", "radar:read", "RADAR", "radar:write", "RADAR",
        "files:read", "VIDEO3D", "events:read", "VIDEO3D", "presets:read", "VIDEO3D", "presets:write", "VIDEO3D");
    private static final String ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
    private static final SecureRandom RNG = new SecureRandom();
    private final JdbcTemplate db;
    private final ConcurrentHashMap<UUID, long[]> janelas = new ConcurrentHashMap<>();   // chave → {início da janela, contagem}

    ApiKeys(JdbcTemplate db) { this.db = db; }

    record Resolvida(Principal principal, UUID chaveId) {}
    record Criada(UUID id, String chave, String prefixo) {}

    static String hash(String chave) { return Sessoes.sha256(chave); }

    Criada criar(UUID usuario, String nome, List<String> escopos, Integer expiraDias) {
        String prefixo = aleatorio(8), chave = PREFIXO + prefixo + "_" + Sessoes.novoToken();
        UUID id = db.queryForObject("""
            INSERT INTO api_key(user_id,nome,prefixo,key_hash,escopos,expira_em) VALUES(?,?,?,?,?::text[],CASE WHEN ?::int IS NULL THEN NULL ELSE now()+make_interval(days => ?::int) END) RETURNING id""",
            UUID.class, usuario, nome, prefixo, hash(chave), "{" + String.join(",", escopos) + "}", expiraDias, expiraDias);
        return new Criada(id, chave, prefixo);
    }

    Optional<Resolvida> autenticar(String chave) {
        if (chave == null || chave.length() < 40 || chave.length() > 100 || !chave.startsWith(PREFIXO)) return Optional.empty();
        var rows = db.queryForList("""
            SELECT k.id,k.user_id,k.escopos,u.role FROM api_key k JOIN app_user u ON u.id=k.user_id
            WHERE k.key_hash=? AND k.revogada_em IS NULL AND (k.expira_em IS NULL OR k.expira_em>now()) AND u.disabled_at IS NULL""", hash(chave));
        if (rows.isEmpty()) return Optional.empty();
        var r = rows.getFirst();
        UUID id = (UUID) r.get("id");
        db.update("UPDATE api_key SET ultimo_uso_em=now() WHERE id=? AND (ultimo_uso_em IS NULL OR ultimo_uso_em<now()-interval '1 minute')", id);
        Set<String> escopos;
        try { escopos = Set.of((String[]) ((java.sql.Array) r.get("escopos")).getArray()); } catch (java.sql.SQLException e) { return Optional.empty(); }
        return Optional.of(new Resolvida(new Principal(Principal.Tipo.USER, (UUID) r.get("user_id"), (String) r.get("role"), null, escopos), id));
    }

    /** 60 pedidos por minuto por chave (janela fixa, na memória: a API é uma instância só). */
    boolean dentroDoLimite(UUID chave) {
        long agora = System.currentTimeMillis();
        long[] j = janelas.compute(chave, (k, v) -> v == null || agora - v[0] >= 60_000 ? new long[]{agora, 1} : new long[]{v[0], v[1] + 1});
        if (janelas.size() > 10_000) janelas.entrySet().removeIf(e -> agora - e.getValue()[0] >= 60_000);
        return j[1] <= LIMITE_POR_MINUTO;
    }

    private static String aleatorio(int n) {
        var s = new StringBuilder();
        for (int i = 0; i < n; i++) s.append(ALFABETO.charAt(RNG.nextInt(ALFABETO.length())));
        return s.toString();
    }
}
