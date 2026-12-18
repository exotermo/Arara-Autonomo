package br.com.arara.api;

import org.junit.jupiter.api.Test;
import org.springframework.web.bind.annotation.*;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.regex.Pattern;
import static org.junit.jupiter.api.Assertions.*;

/** A especificação escrita à mão tem que descrever exatamente as rotas que existem (nem a mais, nem a menos). */
class OpenApiEspecificacaoTest {
    @Test void rotasDocumentadasSaoAsRotasDoControlador() throws Exception {
        String yaml;
        try (var in = getClass().getResourceAsStream("/static/openapi.yaml")) { yaml = new String(in.readAllBytes(), StandardCharsets.UTF_8); }
        var documentadas = new TreeSet<String>();
        String caminho = null;
        var rota = Pattern.compile("^  (/[^:]*):\\s*$"); var metodo = Pattern.compile("^    (get|post|put|patch|delete):\\s*$");
        for (String linha : yaml.split("\n")) {
            if (!linha.isEmpty() && !linha.startsWith(" ")) caminho = null;   // nova seção de topo (webhooks, components)
            var r = rota.matcher(linha); if (r.matches()) { caminho = r.group(1); continue; }
            var m = metodo.matcher(linha); if (m.matches() && caminho != null) documentadas.add(m.group(1).toUpperCase() + " " + caminho);
        }
        var reais = new TreeSet<String>();
        for (Method m : OpenApiController.class.getDeclaredMethods()) {
            String http = null, p = null;
            if (m.isAnnotationPresent(GetMapping.class)) { http = "GET"; p = m.getAnnotation(GetMapping.class).value()[0]; }
            else if (m.isAnnotationPresent(PostMapping.class)) { http = "POST"; p = m.getAnnotation(PostMapping.class).value()[0]; }
            if (http != null) reais.add(http + " " + p);
        }
        // presets (marco 106): o PresetController atende o painel e a API aberta (/api/v1/open/presets)
        for (Method m : PresetController.class.getDeclaredMethods()) {
            String http = null; String[] v = null;
            if (m.isAnnotationPresent(GetMapping.class)) { http = "GET"; v = m.getAnnotation(GetMapping.class).value(); }
            else if (m.isAnnotationPresent(PostMapping.class)) { http = "POST"; v = m.getAnnotation(PostMapping.class).value(); }
            else if (m.isAnnotationPresent(PutMapping.class)) { http = "PUT"; v = m.getAnnotation(PutMapping.class).value(); }
            else if (m.isAnnotationPresent(DeleteMapping.class)) { http = "DELETE"; v = m.getAnnotation(DeleteMapping.class).value(); }
            if (http != null) reais.add(http + " /presets" + (v.length == 0 ? "" : v[0]));
        }
        assertFalse(reais.isEmpty());
        assertEquals(reais, documentadas);
    }

    /** Cada evento que o painel deixa assinar está na seção webhooks (OpenAPI 3.1), e nada além deles e do teste. */
    @Test void webhooksDocumentadosSaoOsEventosAssinaveis() throws Exception {
        String yaml;
        try (var in = getClass().getResourceAsStream("/static/openapi.yaml")) { yaml = new String(in.readAllBytes(), StandardCharsets.UTF_8); }
        var documentados = new TreeSet<String>();
        boolean dentro = false;
        var nome = Pattern.compile("^  ([a-z][a-z._]+):\\s*$");
        for (String linha : yaml.split("\n")) {
            if (!linha.isEmpty() && !linha.startsWith(" ")) { dentro = linha.startsWith("webhooks:"); continue; }
            var m = nome.matcher(linha);
            if (dentro && m.matches()) documentados.add(m.group(1));
        }
        var esperados = new TreeSet<>(WebhooksController.EVENTOS);
        esperados.add("webhook.test");
        assertEquals(esperados, documentados);
    }
}
