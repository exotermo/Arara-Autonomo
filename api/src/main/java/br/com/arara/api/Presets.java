package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.networknt.schema.JsonSchema;
import com.networknt.schema.JsonSchemaFactory;
import com.networknt.schema.SpecVersion;
import com.networknt.schema.ValidationMessage;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import java.io.IOException;
import java.text.Normalizer;
import java.util.*;

/**
 * Presets de animação v2 (marco 106): o PROMPT_MESTRE.md em JSON, guardado no banco. Os do sistema têm dono NULL; cada
 * cliente cria os seus. O formato vem de preset-schema.json, cópia de producao-audiovisual/presets/schema.json (o teste
 * da esteira confere que são iguais), e as regras entre campos espelham presets.validar() da esteira.
 */
@Component
class Presets {
    static final int MAX_POR_CLIENTE = 20, MAX_BYTES = 16 * 1024;
    private final JdbcTemplate db;
    private final ObjectMapper json;
    private final JsonSchema schema;
    private final JsonNode motores;

    Presets(JdbcTemplate db, ObjectMapper json) throws IOException {
        this.db = db; this.json = json;
        try (var in = Presets.class.getResourceAsStream("/preset-schema.json")) {
            JsonNode bruto = json.readTree(Objects.requireNonNull(in, "preset-schema.json ausente"));
            this.motores = bruto.get("x-motores");
            this.schema = JsonSchemaFactory.getInstance(SpecVersion.VersionFlag.V202012).getSchema(bruto);
        }
    }

    /** Problemas do spec (vazio = válido), cada um começando pelo campo: "camera.corte_s: …". */
    List<String> validar(JsonNode spec) {
        var erros = new ArrayList<String>();
        if (spec == null || !spec.isObject()) return List.of("o preset precisa ser um objeto JSON");
        try {
            if (json.writeValueAsBytes(spec).length > MAX_BYTES) return List.of("preset: passa de 16 KB");
        } catch (IOException e) { return List.of("preset: JSON inválido"); }
        for (ValidationMessage m : schema.validate(spec)) {
            String campo = m.getInstanceLocation().toString().replaceFirst("^\\$\\.?", "");
            String texto = m.getMessage().replaceFirst("^\\$[^:]*:\\s*", "");
            erros.add((campo.isEmpty() ? "preset" : campo) + ": " + texto);
        }
        if (!erros.isEmpty()) { Collections.sort(erros); return erros; }
        String motor = spec.path("motor").asText("3d_cartoon");
        JsonNode regras = motores.path(motor);
        if (!regras.path("pronto").asBoolean(false)) {
            var prontos = new ArrayList<String>();
            motores.fields().forEachRemaining(e -> { if (e.getValue().path("pronto").asBoolean(false)) prontos.add(e.getKey()); });
            erros.add("motor: '" + motor + "' ainda em construção; use um de " + prontos);
        }
        JsonNode cen = spec.get("cenario");
        if (cen != null && !cen.isNull()) {
            boolean ok = false;
            for (JsonNode c : regras.path("cenarios")) ok |= c.asText().equals(cen.asText());
            if (!ok) erros.add("cenario: '" + cen.asText() + "' não existe no motor " + motor);
        }
        if (!spec.path("instrucoes_claude").asText("").isBlank() && !"sempre".equals(spec.path("claude").asText()))
            erros.add("instrucoes_claude: só vale com claude = 'sempre' (cena sob medida)");
        return erros;
    }

    boolean pronto(String motor) { return motores.path(motor).path("pronto").asBoolean(false); }

    JsonNode cenarios(String motor) { return motores.path(motor).path("cenarios"); }

    /** Créditos de um vídeo com este preset: o Claude escrevendo a cena sempre custa 2; o resto, 1 (igual a presets.custo). */
    static int custo(JsonNode spec) { return spec != null && "sempre".equals(spec.path("claude").asText()) ? 2 : 1; }

    /** Custo dos presets do sistema que não custam 1 (a página de compra mostra). */
    Map<String, Integer> custosDoSistema() {
        var r = new TreeMap<String, Integer>();
        db.query("SELECT slug, spec::text AS spec FROM animation_preset WHERE dono_id IS NULL AND ativo", rs -> {
            try { int c = custo(json.readTree(rs.getString("spec"))); if (c != 1) r.put(rs.getString("slug"), c); }
            catch (IOException e) { throw new IllegalStateException(e); }
        });
        return r;
    }

    /** "Minha Demonstração!" → "minha-demonstracao". */
    static String slug(String titulo) {
        String s = Normalizer.normalize(titulo == null ? "" : titulo, Normalizer.Form.NFD).replaceAll("\\p{M}", "")
            .toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]+", "-").replaceAll("^-+|-+$", "");
        if (s.length() > 40) s = s.substring(0, 40).replaceAll("-+$", "");
        return s.length() < 2 ? "preset" : s;
    }

    record Escolhido(UUID id, String slug, int versao, boolean sistema, ObjectNode spec) {}

    /** O preset que o vídeo vai usar: id (uuid) ou slug; o do próprio cliente vale mais que o do sistema. 400 se não houver ou não valer. */
    Escolhido resolver(Principal who, String ref) {
        UUID dono = who.isService() ? null : who.userId();
        UUID id = null;
        try { id = UUID.fromString(ref); } catch (IllegalArgumentException ignored) { }
        var rows = id != null
            ? db.queryForList("SELECT id,slug,versao,dono_id,spec::text AS spec FROM animation_preset WHERE id=? AND ativo AND (dono_id IS NULL OR dono_id=?)", id, dono)
            : db.queryForList("SELECT id,slug,versao,dono_id,spec::text AS spec FROM animation_preset WHERE slug=? AND ativo AND (dono_id IS NULL OR dono_id=?) ORDER BY dono_id NULLS LAST LIMIT 1", ref, dono);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Preset desconhecido: " + ref);
        var r = rows.getFirst();
        ObjectNode spec;
        try { spec = (ObjectNode) json.readTree((String) r.get("spec")); }
        catch (IOException e) { throw new IllegalStateException(e); }
        var erros = validar(spec);
        if (!erros.isEmpty()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "O preset " + r.get("slug") + " não vale mais: " + String.join("; ", erros));
        return new Escolhido((UUID) r.get("id"), (String) r.get("slug"), (Integer) r.get("versao"), r.get("dono_id") == null, spec);
    }
}
