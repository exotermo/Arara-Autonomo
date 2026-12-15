package br.com.arara.api;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.util.*;

/** A conta de quem está logado: perfil, troca de senha, códigos de recuperação e sessões. */
@RestController
@RequestMapping("/api/v1/me")
class MeController {
    private final JdbcTemplate db;
    private final Sessoes sessoes;
    private final Autenticacao auth;
    private final Acesso acesso;

    MeController(JdbcTemplate db, Sessoes sessoes, Autenticacao auth, Acesso acesso) { this.db = db; this.sessoes = sessoes; this.auth = auth; this.acesso = acesso; }

    @GetMapping
    Map<String, Object> eu(@RequestAttribute(Principal.ATRIBUTO) Principal p) {
        var r = db.queryForMap("SELECT id,email,nome,role,quota_bytes AS \"quotaBytes\",cardinality(recovery_hashes) AS \"recuperacaoRestantes\",created_at AS \"criadoEm\" FROM app_user WHERE id=?", p.exigirUsuario());
        var m = new java.util.LinkedHashMap<String, Object>(r);
        m.put("frentes", acesso.frentesDe(p));
        m.put("creditosVideo", acesso.creditosVideo(p));
        return m;
    }

    record Troca(@NotBlank @Size(max = 200) String atual, @NotBlank @Size(max = 200) String nova, @NotBlank @Size(max = 20) String codigo) {}

    /** Exige a senha atual E um código da 2ª etapa (quem roubou só a sessão não troca a senha). */
    @PostMapping("/senha") @Transactional(noRollbackFor = ResponseStatusException.class)
    Map<String, Object> trocarSenha(@RequestAttribute(Principal.ATRIBUTO) Principal p, @Valid @RequestBody Troca in, HttpServletRequest req) {
        // A regra da senha nova vem antes de gastar o código da 2ª etapa (que só vale uma vez).
        var u = db.queryForMap("SELECT email FROM app_user WHERE id=?", p.exigirUsuario());
        String problema = Senhas.problema(in.nova(), (String) u.get("email"));
        if (problema != null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, problema);
        UUID user = confirmar(p, in.atual(), in.codigo(), req);
        db.update("UPDATE app_user SET password_hash=? WHERE id=?", Senhas.hash(in.nova()), user);
        sessoes.revogarOutras(user, p.sessionId());
        return Map.of("ok", true, "outrasSessoesEncerradas", true);
    }

    record Reauth(@NotBlank @Size(max = 200) String senha, @NotBlank @Size(max = 20) String codigo) {}

    @PostMapping("/recuperacao") @Transactional(noRollbackFor = ResponseStatusException.class)
    Map<String, Object> novosCodigos(@RequestAttribute(Principal.ATRIBUTO) Principal p, @Valid @RequestBody Reauth in, HttpServletRequest req) {
        UUID user = confirmar(p, in.senha(), in.codigo(), req);
        return Map.of("codigosDeRecuperacao", auth.gerarCodigosDeRecuperacao(user));
    }

    @GetMapping("/sessoes")
    Map<String, Object> listar(@RequestAttribute(Principal.ATRIBUTO) Principal p) {
        var itens = db.queryForList("""
            SELECT id,created_at AS "criadaEm",last_seen AS "ultimoUso",ip,agent,(id=?) AS atual FROM user_session
            WHERE user_id=? AND revoked_at IS NULL AND expires_at>now() ORDER BY last_seen DESC""", p.sessionId(), p.exigirUsuario());
        return Map.of("items", itens);
    }

    @DeleteMapping("/sessoes/{id}")
    Map<String, Object> encerrar(@RequestAttribute(Principal.ATRIBUTO) Principal p, @PathVariable UUID id) {
        int n = db.update("UPDATE user_session SET revoked_at=now() WHERE id=? AND user_id=? AND revoked_at IS NULL", id, p.exigirUsuario());
        if (n == 0) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return Map.of("ok", true);
    }

    /** Reconfirma identidade para ações sensíveis: senha + código. Conta como tentativa para o limite. */
    private UUID confirmar(Principal p, String senha, String codigo, HttpServletRequest req) {
        UUID user = p.exigirUsuario();
        var u = db.queryForMap("SELECT email,password_hash FROM app_user WHERE id=?", user);
        String eh = Autenticacao.hashEmail((String) u.get("email")), ip = Autenticacao.ip(req);
        auth.exigirNaoBloqueado(eh, ip);
        if (!Senhas.confere(senha, (String) u.get("password_hash")) || !auth.confirmarSegundaEtapa(user, codigo)) {
            auth.registrar(eh, ip, false);
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Senha ou código incorretos");
        }
        return user;
    }
}
