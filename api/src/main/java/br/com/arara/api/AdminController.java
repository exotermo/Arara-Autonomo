package br.com.arara.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.util.Map;

/** Só o token de serviço (o filtro nega a sessão de usuário nestas rotas). */
@RestController
@RequestMapping("/api/v1/admin")
class AdminController {
    private final JdbcTemplate db;
    AdminController(JdbcTemplate db) { this.db = db; }

    record Convite(@NotBlank @Email @Size(max = 200) String email, @Pattern(regexp = "ADMIN|USER") String role,
                   @Size(max = 3) java.util.List<@Pattern(regexp = "VIDEO3D|LINK|RADAR") String> frentes) {}

    /** Gera um convite de uso único (48 h). O código aparece só nesta resposta; no banco fica o hash. */
    @PostMapping("/invites") @ResponseStatus(HttpStatus.CREATED)
    Map<String, Object> convidar(@Valid @RequestBody Convite in) {
        String email = Autenticacao.normalizarEmail(in.email());
        if (Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM app_user WHERE lower(email)=?)", Boolean.class, email)))
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Já existe uma conta com esse e-mail");
        String codigo = Sessoes.novoToken();
        var frentes = in.frentes() == null ? java.util.List.of("VIDEO3D") : in.frentes().stream().distinct().toList();
        db.update("INSERT INTO user_invite(code_hash,email,role,frentes,expires_at) VALUES(?,?,?,string_to_array(?,','),now()+interval '48 hours')",
            Sessoes.sha256(codigo), email, in.role() == null ? "USER" : in.role(), String.join(",", frentes));
        return Map.of("codigo", codigo, "email", email, "caminho", "#/convite/" + codigo, "expiraEmHoras", 48, "frentes", frentes);
    }
}
