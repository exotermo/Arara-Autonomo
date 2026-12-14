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

    @Test void twoVoiceScriptShowsWhoSpeaksAndTheProduct() throws Exception {
        var pkg=new ObjectMapper().readTree("""
            {"roteiro":{"texto_narracao":"x","premissa":"Cabos viram ninho; a fita resolve.",
             "apelido":{"nome":"Sete Peles do Paulinho","artigo":"o"},"cenario":"escritorio",
             "beats":[{"quem":"narrador","trecho":"Esse é o Sete Peles do Paulinho.","mostra_produto":false},
                      {"quem":"personagem","trecho":"Agora vai na fita!","mostra_produto":true}],
             "revisao":{"nota":4,"motivo":"coerente"}},
             "produto":{"visual":"Rolo de velcro preto."}}""");
        String message=PomboNotificationWorker.scriptText(pkg,2,"NEEDS_SCENE");
        assertTrue(message.contains("Premissa: Cabos viram ninho; a fita resolve."));
        assertTrue(message.contains("🎙️ Narrador: Esse é o Sete Peles do Paulinho."));
        assertTrue(message.contains("🗣️ Personagem: \"Agora vai na fita!\"  [mostra o produto]"));
        assertTrue(message.contains("Produto na tela: Rolo de velcro preto."));
        assertTrue(message.contains("Nota de coerência do revisor: 4/5 — coerente"));
        assertFalse(message.contains("Texto exato da narração"));
    }
}
