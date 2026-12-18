package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import java.nio.charset.StandardCharsets;
import java.sql.Timestamp;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * Token curto da conta ligada de um usuário, para a esteira (publicador) e os workers da API (Drive, métricas).
 * Grava o refresh girado e marca REVOGADA quando o provedor diz que o acesso acabou.
 */
@Component
class Conexoes {
    record Acesso(String token, int expiraEm, Set<String> escopos, JsonNode detalhes) {}

    private final JdbcTemplate db;
    private final Cofre cofre;
    private final Map<String, ProvedorOAuth> provedores = new java.util.HashMap<>();
    private final ObjectMapper json = new ObjectMapper();

    Conexoes(JdbcTemplate db, Cofre cofre, List<ProvedorOAuth> lista) {
        this.db = db; this.cofre = cofre;
        for (var p : lista) provedores.put(p.codigo(), p);
    }

    ProvedorOAuth provedor(String codigo) { return provedores.get(codigo); }

    /** 404 sem conexão ativa; 409 quando o provedor revogou (e a conexão vira REVOGADA). */
    Acesso acesso(UUID usuario, String codigo) {
        var p = provedores.get(codigo);
        if (p == null) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var rows = db.queryForList("SELECT refresh_cifrado,escopos,detalhes::text AS detalhes FROM social_connection WHERE user_id=? AND provider=? AND status='ATIVA'",
            usuario, codigo);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Esta conta não ligou " + p.nome());
        try {
            var t = p.acesso(new String(cofre.decifrar((byte[]) rows.getFirst().get("refresh_cifrado")), StandardCharsets.UTF_8));
            if (t.novoSegredo() != null)
                db.update("UPDATE social_connection SET refresh_cifrado=?,segredo_expira_em=? WHERE user_id=? AND provider=?",
                    cofre.cifrar(t.novoSegredo().getBytes(StandardCharsets.UTF_8)), t.novoSegredoExpira() == null ? null : Timestamp.from(t.novoSegredoExpira()), usuario, codigo);
            db.update("UPDATE social_connection SET last_used_at=now() WHERE user_id=? AND provider=?", usuario, codigo);
            var escopos = new HashSet<>(Arrays.asList(((String) rows.getFirst().get("escopos")).split("[ ,]+")));
            return new Acesso(t.acesso(), t.expiraEm(), escopos, json.readTree((String) rows.getFirst().get("detalhes")));
        } catch (ResponseStatusException e) {
            if (e.getStatusCode() == HttpStatus.CONFLICT) {   // o usuário revogou no provedor: pede para ligar de novo
                db.update("UPDATE social_connection SET status='REVOGADA' WHERE user_id=? AND provider=?", usuario, codigo);
                throw new ResponseStatusException(HttpStatus.CONFLICT, "O acesso foi revogado em " + p.nome() + "; o usuário precisa conectar de novo");
            }
            throw e;
        } catch (java.io.IOException e) { throw new IllegalStateException(e); }
    }

    /** Guarda um dado público na conexão (ex.: id da pasta Arara no Drive). */
    void anotar(UUID usuario, String codigo, String chave, String valor) {
        db.update("UPDATE social_connection SET detalhes=jsonb_set(detalhes,?::text[],to_jsonb(?::text)) WHERE user_id=? AND provider=?",
            "{" + chave + "}", valor, usuario, codigo);
    }
}
