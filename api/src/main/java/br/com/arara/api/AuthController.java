package br.com.arara.api;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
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

/** Entrada: login em duas etapas (senha, depois TOTP) e aceite de convite (senha, depois ativação do TOTP). */
@RestController
@RequestMapping("/api/v1/auth")
class AuthController {
    private final JdbcTemplate db;
    private final Cofre cofre;
    private final Sessoes sessoes;
    private final Autenticacao auth;

    AuthController(JdbcTemplate db, Cofre cofre, Sessoes sessoes, Autenticacao auth) {
        this.db = db; this.cofre = cofre; this.sessoes = sessoes; this.auth = auth;
    }

    record Login(@NotBlank @Size(max = 200) String email, @NotBlank @Size(max = 200) String senha) {}
    record Totp2(@NotBlank @Size(max = 100) String mfaToken, @NotBlank @Size(max = 20) String codigo) {}

    private static ResponseStatusException invalido(String msg) { return new ResponseStatusException(HttpStatus.UNAUTHORIZED, msg); }

    @PostMapping("/login")
    Map<String, Object> login(@Valid @RequestBody Login in, HttpServletRequest req) {
        auth.exigirCsrf(req);
        String eh = Autenticacao.hashEmail(in.email()), ip = Autenticacao.ip(req);
        auth.exigirNaoBloqueado(eh, ip);
        var rows = db.queryForList("SELECT id,password_hash FROM app_user WHERE lower(email)=? AND disabled_at IS NULL", Autenticacao.normalizarEmail(in.email()));
        // Mesmo custo de tempo exista a conta ou não: sem revelar quais e-mails têm conta.
        boolean ok;
        if (rows.isEmpty()) { Senhas.confere(in.senha(), Senhas.FALSO); ok = false; }
        else ok = Senhas.confere(in.senha(), (String) rows.getFirst().get("password_hash"));
        if (!ok) { auth.registrar(eh, ip, false); throw invalido("E-mail ou senha incorretos."); }
        UUID user = (UUID) rows.getFirst().get("id");
        String token = Sessoes.novoToken();
        db.update("INSERT INTO mfa_challenge(token_hash,user_id,expires_at) VALUES(?,?,now()+interval '5 minutes')", Sessoes.sha256(token), user);
        return Map.of("etapa", "totp", "mfaToken", token);
    }

    @PostMapping("/totp") @Transactional(noRollbackFor = ResponseStatusException.class)   // a falha precisa ficar registrada para o limite valer
    Map<String, Object> segundaEtapa(@Valid @RequestBody Totp2 in, HttpServletRequest req, HttpServletResponse res) {
        auth.exigirCsrf(req);
        String ip = Autenticacao.ip(req);
        var rows = db.queryForList("""
            SELECT c.user_id,c.attempts,u.nome,u.email,u.role,u.quota_bytes FROM mfa_challenge c JOIN app_user u ON u.id=c.user_id
            WHERE c.token_hash=? AND c.used_at IS NULL AND c.expires_at>now() FOR UPDATE OF c""", Sessoes.sha256(in.mfaToken()));
        if (rows.isEmpty()) throw invalido("Sessão de login expirada. Entre de novo.");
        var u = rows.getFirst();
        UUID user = (UUID) u.get("user_id");
        String eh = Autenticacao.hashEmail((String) u.get("email"));
        auth.exigirNaoBloqueado(eh, ip);
        if (((Number) u.get("attempts")).intValue() >= 5) throw invalido("Sessão de login expirada. Entre de novo.");
        db.update("UPDATE mfa_challenge SET attempts=attempts+1 WHERE token_hash=?", Sessoes.sha256(in.mfaToken()));
        if (!auth.confirmarSegundaEtapa(user, in.codigo())) { auth.registrar(eh, ip, false); throw invalido("Código inválido."); }
        db.update("UPDATE mfa_challenge SET used_at=now() WHERE token_hash=?", Sessoes.sha256(in.mfaToken()));
        auth.registrar(eh, ip, true);
        String sessao = sessoes.criar(user, ip, req.getHeader(HttpHeaders.USER_AGENT));
        res.addHeader(HttpHeaders.SET_COOKIE, auth.cookie(sessao, Autenticacao.https(req)));
        int restantes = db.queryForObject("SELECT cardinality(recovery_hashes) FROM app_user WHERE id=?", Integer.class, user);
        return Map.of("id", user, "nome", u.get("nome"), "email", u.get("email"), "role", u.get("role"), "recuperacaoRestantes", restantes);
    }

    @PostMapping("/logout")
    Map<String, Object> logout(HttpServletRequest req, HttpServletResponse res) {
        auth.exigirCsrf(req);
        sessoes.revogar(AuthFilter.cookie(req));
        res.addHeader(HttpHeaders.SET_COOKIE, auth.cookie("", Autenticacao.https(req)));
        return Map.of("ok", true);
    }

    // ---- convite ----

    private Map<String, Object> conviteValido(String codigo) {
        var rows = db.queryForList("SELECT email,role,pending_totp_enc FROM user_invite WHERE code_hash=? AND used_at IS NULL AND expires_at>now()", Sessoes.sha256(codigo));
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Convite inválido ou expirado");
        return rows.getFirst();
    }

    @GetMapping("/convite/{codigo}")
    Map<String, Object> convite(@PathVariable @Size(max = 100) String codigo) {
        var c = conviteValido(codigo);
        return Map.of("email", c.get("email"), "role", c.get("role"));
    }

    record Senha(@NotBlank @Size(max = 100) String nome, @NotBlank @Size(max = 200) String senha) {}

    /** Passo 1: guarda nome e hash da senha no convite e devolve o segredo TOTP para cadastrar no autenticador. */
    @PostMapping("/convite/{codigo}/senha") @Transactional
    Map<String, Object> definirSenha(@PathVariable @Size(max = 100) String codigo, @Valid @RequestBody Senha in, HttpServletRequest req) {
        auth.exigirCsrf(req);
        var c = conviteValido(codigo);
        String email = (String) c.get("email");
        auth.exigirNaoBloqueado(Autenticacao.hashEmail(email), Autenticacao.ip(req));
        String problema = Senhas.problema(in.senha(), email);
        if (problema != null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, problema);
        if (!cofre.disponivel()) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "O servidor não tem ARARA_VAULT_KEY configurada");
        byte[] segredo = Totp.novoSegredo();
        db.update("UPDATE user_invite SET pending_nome=?,pending_password_hash=?,pending_totp_enc=? WHERE code_hash=?",
            in.nome().trim(), Senhas.hash(in.senha()), cofre.cifrar(segredo), Sessoes.sha256(codigo));
        return Map.of("segredo", Totp.base32(segredo), "uri", Totp.uri("Arara", email, segredo));
    }

    record Ativar(@NotBlank @Size(max = 10) String codigo) {}

    /** Passo 2: o código do autenticador prova que o TOTP foi cadastrado; só então a conta nasce. */
    @PostMapping("/convite/{codigo}/ativar") @Transactional(noRollbackFor = ResponseStatusException.class)
    Map<String, Object> ativar(@PathVariable @Size(max = 100) String codigo, @Valid @RequestBody Ativar in, HttpServletRequest req, HttpServletResponse res) {
        auth.exigirCsrf(req);
        var rows = db.queryForList("""
            SELECT email,role,array_to_string(frentes,',') AS frentes,pending_nome,pending_password_hash,pending_totp_enc FROM user_invite
            WHERE code_hash=? AND used_at IS NULL AND expires_at>now() FOR UPDATE""", Sessoes.sha256(codigo));
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Convite inválido ou expirado");
        var c = rows.getFirst();
        if (c.get("pending_totp_enc") == null) throw new ResponseStatusException(HttpStatus.CONFLICT, "Defina a senha primeiro");
        String email = (String) c.get("email"), eh = Autenticacao.hashEmail(email), ip = Autenticacao.ip(req);
        auth.exigirNaoBloqueado(eh, ip);
        byte[] segredo = cofre.decifrar((byte[]) c.get("pending_totp_enc"));
        long passo = Totp.verificar(segredo, in.codigo(), System.currentTimeMillis() / 1000, 0);
        if (passo < 0) { auth.registrar(eh, ip, false); throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Código inválido. Confira o relógio do celular."); }
        UUID user = UUID.randomUUID();
        String role = (String) c.get("role");
        boolean primeiroAdmin = "ADMIN".equals(role) && db.queryForObject("SELECT count(*) FROM app_user WHERE role='ADMIN'", Integer.class) == 0;
        try {
            db.update("INSERT INTO app_user(id,email,nome,role,password_hash,totp_secret_enc,totp_last_step,frentes) VALUES(?,?,?,?,?,?,?,string_to_array(?,','))",
                user, Autenticacao.normalizarEmail(email), c.get("pending_nome"), role, c.get("pending_password_hash"), c.get("pending_totp_enc"), passo, c.get("frentes"));
        } catch (org.springframework.dao.DuplicateKeyException e) { throw new ResponseStatusException(HttpStatus.CONFLICT, "Já existe uma conta com esse e-mail"); }
        db.update("UPDATE user_invite SET used_at=now(),pending_password_hash=NULL,pending_totp_enc=NULL WHERE code_hash=?", Sessoes.sha256(codigo));
        // O primeiro administrador herda os projetos que existiam antes das contas (todos eram do operador).
        int herdados = primeiroAdmin ? db.update("UPDATE content_project SET owner_id=? WHERE owner_id IS NULL", user) : 0;
        List<String> recuperacao = auth.gerarCodigosDeRecuperacao(user);
        auth.registrar(eh, ip, true);
        res.addHeader(HttpHeaders.SET_COOKIE, auth.cookie(sessoes.criar(user, ip, req.getHeader(HttpHeaders.USER_AGENT)), Autenticacao.https(req)));
        return Map.of("id", user, "codigosDeRecuperacao", recuperacao, "projetosHerdados", herdados);
    }
}
