package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.io.IOException;
import java.util.*;

/**
 * Presets de animação do cliente (marco 106). O painel usa /api/v1/presets; automações (n8n, agentes) usam
 * /api/v1/open/presets com chave de API e os escopos presets:read / presets:write. O corpo de criar e editar é o
 * próprio preset (formato em preset-schema.json). Presets do sistema são só leitura, menos para o administrador.
 */
@RestController
@RequestMapping({"/api/v1/presets", "/api/v1/open/presets"})
class PresetController {
    private static final String COLUNAS = "id,slug,titulo,motor,dono_id,versao,spec::text AS spec,updated_at";
    private final JdbcTemplate db;
    private final ObjectMapper json;
    private final Presets presets;
    private final Acesso acesso;
    private final GeradorPreset gerador;

    PresetController(JdbcTemplate db, ObjectMapper json, Presets presets, Acesso acesso, GeradorPreset gerador) {
        this.gerador = gerador;
        this.db = db; this.json = json; this.presets = presets; this.acesso = acesso;
    }

    private static void escopo(Principal who, String e) {
        if (!who.temEscopo(e)) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "A chave não tem o escopo " + e);
    }

    private Map<String, Object> item(Map<String, Object> r) {
        JsonNode spec;
        try { spec = json.readTree((String) r.get("spec")); } catch (IOException e) { throw new IllegalStateException(e); }
        var out = new LinkedHashMap<String, Object>();
        out.put("id", r.get("id")); out.put("slug", r.get("slug")); out.put("titulo", r.get("titulo"));
        out.put("descricao", spec.path("descricao").asText("")); out.put("motor", r.get("motor"));
        out.put("sistema", r.get("dono_id") == null); out.put("versao", r.get("versao"));
        out.put("custo", Presets.custo(spec)); out.put("atualizadoEm", r.get("updated_at")); out.put("spec", spec);
        return out;
    }

    /** O preset visível para quem chama (sistema ou dele); 404 nos outros casos. */
    private Map<String, Object> visivel(Principal who, UUID id) {
        var rows = db.queryForList("SELECT " + COLUNAS + " FROM animation_preset WHERE id=? AND ativo AND (dono_id IS NULL OR dono_id=?)",
            id, who.isService() ? null : who.userId());
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Preset não encontrado");
        return rows.getFirst();
    }

    /** Só o dono edita; os do sistema, só o administrador com sessão. */
    private Map<String, Object> editavel(Principal who, UUID id) {
        var r = visivel(who, id);
        if (r.get("dono_id") == null && !who.isAdmin())
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Presets do sistema não podem ser editados. Use Duplicar para ter a sua cópia");
        return r;
    }

    private ObjectNode conferido(JsonNode corpo, String slug) {
        if (corpo == null || !corpo.isObject()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "O corpo precisa ser o preset em JSON");
        ObjectNode spec = ((ObjectNode) corpo).deepCopy();
        if (spec.path("titulo").asText("").isBlank()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "titulo: obrigatório");
        spec.put("versao", 2).put("nome", slug);
        if (!spec.has("motor")) spec.put("motor", "3d_cartoon");
        var erros = presets.validar(spec);
        if (!erros.isEmpty()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, String.join("; ", erros));
        return spec;
    }

    private String texto(JsonNode spec) {
        try { return json.writeValueAsString(spec); } catch (IOException e) { throw new IllegalStateException(e); }
    }

    @GetMapping
    Map<String, Object> listar(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        escopo(who, "presets:read");
        var itens = db.queryForList("SELECT " + COLUNAS + " FROM animation_preset WHERE ativo AND (dono_id IS NULL OR dono_id=?) "
            + "ORDER BY dono_id NULLS FIRST, titulo", who.isService() ? null : who.userId()).stream().map(this::item).toList();
        return Map.of("items", itens, "limite", Presets.MAX_POR_CLIENTE, "creditos", Objects.requireNonNullElse(acesso.creditosVideo(who), -1),
            "custoSobMedida", 1);
    }

    @GetMapping("/{id}")
    Map<String, Object> ver(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        escopo(who, "presets:read");
        return item(visivel(who, id));
    }

    record PedidoGerar(@NotBlank @Size(max = 500) String descricao, @Pattern(regexp = "3d_cartoon|2d_papel|25d_camadas|3d_explicativo|lowpoly_quiz") String motor) {}

    /** Gerador: descrição → spec (regras locais, sem IA e sem custo). Não grava; o painel abre o editor com o resultado. */
    @PostMapping("/gerar")
    Map<String, Object> gerar(@Valid @RequestBody PedidoGerar p, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        escopo(who, "presets:write");
        var r = gerador.gerar(p.descricao(), p.motor());
        return Map.of("spec", r.spec(), "notas", r.notas(), "custo", Presets.custo(r.spec()));
    }

    /** Confere sem gravar: o editor do painel chama a cada mudança no JSON avançado. */
    @PostMapping("/validar")
    Map<String, Object> validar(@RequestBody JsonNode corpo, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        escopo(who, "presets:read");
        var erros = presets.validar(corpo);
        return Map.of("ok", erros.isEmpty(), "erros", erros, "custo", Presets.custo(corpo));
    }

    @PostMapping @ResponseStatus(HttpStatus.CREATED) @Transactional
    Map<String, Object> criar(@RequestBody JsonNode corpo, @RequestParam(defaultValue = "false") boolean sistema,
                              @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        escopo(who, "presets:write");
        if (sistema && !who.isAdmin()) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Só o administrador cria presets do sistema");
        UUID dono = sistema ? null : who.exigirUsuario();
        String slug = corpo != null && corpo.hasNonNull("nome") ? corpo.get("nome").asText() : Presets.slug(corpo == null ? "" : corpo.path("titulo").asText());
        ObjectNode spec = conferido(corpo, slug);
        if (dono != null) {
            db.queryForList("SELECT id FROM app_user WHERE id=? FOR UPDATE", dono);   // contagem e slug sem corrida
            int n = db.queryForObject("SELECT count(*) FROM animation_preset WHERE dono_id=? AND ativo", Integer.class, dono);
            if (n >= Presets.MAX_POR_CLIENTE)
                throw new ResponseStatusException(HttpStatus.CONFLICT, "Você já tem " + n + " presets, o limite. Apague um para criar outro");
        }
        if (Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM animation_preset WHERE slug=? AND ativo AND (dono_id IS NULL OR dono_id IS NOT DISTINCT FROM ?))", Boolean.class, slug, dono)))
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Já existe um preset chamado '" + slug + "'. Escolha outro nome");
        UUID id = db.queryForObject("INSERT INTO animation_preset(dono_id,slug,titulo,motor,spec) VALUES(?,?,?,?,?::jsonb) RETURNING id",
            UUID.class, dono, slug, spec.get("titulo").asText(), spec.get("motor").asText(), texto(spec));
        return item(visivel(who, id));
    }

    @PutMapping("/{id}") @Transactional
    Map<String, Object> editar(@PathVariable UUID id, @RequestBody JsonNode corpo, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        escopo(who, "presets:write");
        var atual = editavel(who, id);
        ObjectNode spec = conferido(corpo, (String) atual.get("slug"));    // o slug não muda: vídeos e automações o usam
        db.update("UPDATE animation_preset SET titulo=?,motor=?,spec=?::jsonb,versao=versao+1,updated_at=now() WHERE id=?",
            spec.get("titulo").asText(), spec.get("motor").asText(), texto(spec), id);
        return item(visivel(who, id));
    }

    @DeleteMapping("/{id}") @Transactional
    Map<String, Object> apagar(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        escopo(who, "presets:write");
        editavel(who, id);
        db.update("UPDATE animation_preset SET ativo=false,updated_at=now() WHERE id=?", id);   // vídeos já pedidos têm a cópia
        return Map.of("id", id, "apagado", true);
    }

    /** Cópia editável (de um do sistema ou de um seu): "Título (cópia)", slug livre. */
    @PostMapping("/{id}/duplicar") @ResponseStatus(HttpStatus.CREATED) @Transactional
    Map<String, Object> duplicar(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws IOException {
        escopo(who, "presets:write");
        UUID dono = who.exigirUsuario();
        ObjectNode spec = (ObjectNode) json.readTree((String) visivel(who, id).get("spec"));
        String titulo = spec.path("titulo").asText("Preset");
        titulo = (titulo.length() > 70 ? titulo.substring(0, 70) : titulo) + " (cópia)";
        String base = Presets.slug(titulo), slug = base;
        for (int k = 2; Boolean.TRUE.equals(db.queryForObject(
                "SELECT EXISTS(SELECT 1 FROM animation_preset WHERE slug=? AND ativo AND (dono_id IS NULL OR dono_id=?))", Boolean.class, slug, dono)); k++)
            slug = (base.length() > 36 ? base.substring(0, 36) : base) + "-" + k;
        spec.put("titulo", titulo);
        spec.remove("nome");
        spec.put("nome", slug);
        return criar(spec, false, who);
    }
}

/** O formato dos presets (JSON Schema), público: o editor do painel, o n8n e quem escreve presets à mão leem daqui. */
@RestController
class PresetSchemaController {
    @GetMapping(value = "/api/v1/public/preset-schema.json", produces = "application/schema+json")
    org.springframework.http.ResponseEntity<org.springframework.core.io.Resource> schema() {
        return org.springframework.http.ResponseEntity.ok().header("Cache-Control", "public, max-age=300")
            .body(new org.springframework.core.io.ClassPathResource("preset-schema.json"));
    }
}
