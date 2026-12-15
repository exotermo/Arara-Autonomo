package br.com.arara.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/** Administração de contas pelo painel (só administrador): quem tem acesso a quais frentes. */
@RestController
@RequestMapping("/api/v1/dashboard/admin")
class UsuariosAdminController {
    private final JdbcTemplate db;
    private final AdminController convites;
    UsuariosAdminController(JdbcTemplate db, AdminController convites) { this.db = db; this.convites = convites; }

    private static void exigirAdmin(Principal p) {
        if (!p.isAdmin()) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Só o administrador gerencia contas");
    }

    @GetMapping("/users")
    Map<String, Object> usuarios(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        exigirAdmin(who);
        return Map.of("items", db.queryForList("""
            SELECT id,email,nome,role,created_at AS "criadoEm",disabled_at AS "desativadoEm",
              CASE WHEN role='ADMIN' THEN ARRAY['VIDEO3D','LINK','RADAR'] ELSE frentes END AS frentes
            FROM app_user ORDER BY created_at""").stream().map(UsuariosAdminController::lista).toList());
    }

    /** O driver devolve text[] como java.sql.Array; o painel recebe uma lista simples. */
    private static Map<String, Object> lista(Map<String, Object> linha) {
        var m = new java.util.LinkedHashMap<>(linha);
        try { m.put("frentes", java.util.Arrays.asList((Object[]) ((java.sql.Array) linha.get("frentes")).getArray())); }
        catch (java.sql.SQLException e) { throw new IllegalStateException(e); }
        return m;
    }

    record FrentesIn(@NotNull @Size(max = 3) List<@Pattern(regexp = "VIDEO3D|LINK|RADAR") String> frentes) {}

    @PutMapping("/users/{id}/frentes") @Transactional
    Map<String, Object> frentes(@PathVariable UUID id, @Valid @RequestBody FrentesIn in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        exigirAdmin(who);
        var role = db.queryForList("SELECT role FROM app_user WHERE id=?", String.class, id);
        if (role.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        if ("ADMIN".equals(role.getFirst())) throw new ResponseStatusException(HttpStatus.CONFLICT, "Administrador sempre tem todas as frentes");
        var f = in.frentes().stream().distinct().toList();
        db.update("UPDATE app_user SET frentes=string_to_array(?,',') WHERE id=?", String.join(",", f), id);
        return Map.of("id", id, "frentes", f);
    }

    @PostMapping("/invites") @ResponseStatus(HttpStatus.CREATED)
    Map<String, Object> convidar(@Valid @RequestBody AdminController.Convite in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        exigirAdmin(who);
        if ("ADMIN".equals(in.role())) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Convite de administrador só pelo token de serviço");
        return convites.convidar(in);
    }
}
