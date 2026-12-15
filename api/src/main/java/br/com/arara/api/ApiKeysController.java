package br.com.arara.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/** Gestão das chaves de API pelo painel (sessão + CSRF). A chave inteira só aparece na resposta da criação. */
@RestController
@RequestMapping("/api/v1/me/api-keys")
class ApiKeysController {
    private final JdbcTemplate db;
    private final ApiKeys chaves;
    private final Acesso acesso;

    ApiKeysController(JdbcTemplate db, ApiKeys chaves, Acesso acesso) { this.db = db; this.chaves = chaves; this.acesso = acesso; }

    @GetMapping
    Map<String, Object> listar(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        return Map.of("escopos", ApiKeys.ESCOPOS.keySet().stream().sorted().toList(), "items", db.queryForList("""
            SELECT id,nome,prefixo,array_to_string(escopos,',') AS escopos,criada_em AS "criadaEm",ultimo_uso_em AS "ultimoUsoEm",expira_em AS "expiraEm"
            FROM api_key WHERE user_id=? AND revogada_em IS NULL ORDER BY criada_em DESC""", who.exigirUsuario()));
    }

    record Nova(@NotBlank @Size(max = 60) String nome, @NotEmpty @Size(max = 6) List<String> escopos, @Min(1) @Max(730) Integer expiraDias) {}

    @PostMapping @ResponseStatus(HttpStatus.CREATED) @Transactional
    Map<String, Object> criar(@Valid @RequestBody Nova in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        UUID usuario = who.exigirUsuario();
        var frentes = acesso.frentesDe(who);
        if (frentes.isEmpty()) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "A API fica disponível a quem tem um plano ativo");
        var escopos = in.escopos().stream().distinct().sorted().toList();
        for (String e : escopos) {
            String frente = ApiKeys.ESCOPOS.get(e);
            if (frente == null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Escopo desconhecido: " + e);
            if (!frentes.contains(frente)) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "O seu plano não inclui o que o escopo " + e + " libera");
        }
        db.queryForObject("SELECT id FROM app_user WHERE id=? FOR UPDATE", UUID.class, usuario);   // duas criações ao mesmo tempo não passam do limite
        if (db.queryForObject("SELECT count(*) FROM api_key WHERE user_id=? AND revogada_em IS NULL", Integer.class, usuario) >= ApiKeys.MAXIMO)
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Limite de " + ApiKeys.MAXIMO + " chaves; revogue uma antes");
        var c = chaves.criar(usuario, in.nome().strip(), escopos, in.expiraDias());
        var r = new LinkedHashMap<String, Object>();
        r.put("id", c.id()); r.put("nome", in.nome().strip()); r.put("prefixo", c.prefixo()); r.put("escopos", escopos);
        r.put("chave", c.chave());   // única vez
        return r;
    }

    @DeleteMapping("/{id}")
    Map<String, Object> revogar(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        int n = db.update("UPDATE api_key SET revogada_em=now() WHERE id=? AND user_id=? AND revogada_em IS NULL", id, who.exigirUsuario());
        if (n == 0) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return Map.of("id", id, "revogada", true);
    }
}
