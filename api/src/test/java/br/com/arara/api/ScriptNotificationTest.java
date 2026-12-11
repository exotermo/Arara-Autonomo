package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ScriptNotificationTest {
    @Test void messageCarriesTheWholeNarrationAndTheNickname() throws Exception {
        String text="Três ".repeat(280).trim(); // 1.399 caracteres, perto do limite de 1.400
        var pkg=new ObjectMapper().readTree("""
            {"roteiro":{"texto_narracao":"%s","apelido":{"nome":"Encosto de Air Fryer","artigo":"o"},"cenario":"cozinha",
             "ressalvas":["Conferir a fonte"]},
             "produto":{"afirmacoes":[{"texto":"Cabe uma porção","fontes":["https://example.com/p"]}]},
             "geracao":{"modelo":"ceia-research/lumi-4b"}}""".formatted(text));
        String message=PomboNotificationWorker.scriptText(pkg,7,"NEEDS_SCENE");
        assertTrue(message.startsWith("Roteiro v7 para aprovação."));
        assertTrue(message.contains(text));
        assertTrue(message.contains("Apelido: o Encosto de Air Fryer"));
        assertTrue(message.contains("Cenário: cozinha"));
        assertTrue(message.contains("escrita pelo Claude"));
        assertTrue(message.contains("- Cabe uma porção (1 fonte(s))"));
        assertTrue(message.contains("sugestão, não aprovação"));
        assertTrue(message.length()<4000);
        assertFalse(PomboNotificationWorker.scriptText(pkg,7,"READY").contains("escrita pelo Claude"));
    }
}
