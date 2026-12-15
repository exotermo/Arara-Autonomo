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
        assertFalse(reais.isEmpty());
        assertEquals(reais, documentadas);
    }
}
