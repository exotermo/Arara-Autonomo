package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class VideoNotificationTest {
    @Test void captionNamesTheVersionNicknameAndDuration() throws Exception {
        var mapper=new ObjectMapper();
        var pkg=mapper.readTree("""
            {"roteiro":{"titulo":"Cabos em fuga","apelido":{"nome":"Vulto do Banheiro Químico","artigo":"o"}}}""");
        var meta=mapper.readTree("""
            {"duracao_s":15.68,"resolucao":[720,1280]}""");
        String text=PomboNotificationWorker.videoText(pkg,3,meta);
        assertTrue(text.startsWith("Vídeo v3 pronto para aprovação"));
        assertTrue(text.contains("Título: Cabos em fuga"));
        assertTrue(text.contains("Apelido: o Vulto do Banheiro Químico"));
        assertTrue(text.contains("Duração: 15.7 s"));
        assertTrue(text.contains("Final: 720×1280"));
        // O texto não pode casar com o comando de aprovação, que só a resposta do operador traz.
        assertFalse(text.matches("(?s).*(APROVAR|REJEITAR) [0-9a-f-]{36}.*"));
        assertTrue(PomboNotificationWorker.videoText(pkg,3,null).contains("Música"));
    }
}
