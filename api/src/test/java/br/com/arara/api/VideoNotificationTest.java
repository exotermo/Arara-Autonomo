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
    @Test void finalDeliveryNamesThePathAndNeverAsksForDecision() throws Exception {
        var mapper=new ObjectMapper();
        var pkg=mapper.readTree("{\"roteiro\":{\"titulo\":\"Cabos em fuga\"}}");
        var meta=mapper.readTree("{\"duracao_s\":15.68,\"resolucao\":[720,1280]}");
        String text=PomboNotificationWorker.finalText(pkg,3,meta,"/home/x/arara-producao/p-v3/saida/p.mp4",true,4_957_943);
        assertTrue(text.startsWith("✅ Vídeo final aprovado (v3): Cabos em fuga"));
        assertTrue(text.contains("720×1280 · 15.7 s · 5.0 MB"));
        assertTrue(text.contains("original fica em: /home/x/arara-producao/p-v3/saida/p.mp4"));
        assertFalse(text.contains("APROVAR") || text.contains("REJEITAR"));
        assertTrue(PomboNotificationWorker.finalText(pkg,3,null,"/x.mp4",false,20_000_000).contains("Grande demais"));
    }
    @Test void publicationRequestShowsExactTextDestinationAndVisibility() throws Exception {
        var meta=new ObjectMapper().readTree("{\"titulo\":\"Cabos em fuga\",\"texto\":\"Organizador que salva sua mesa. Link de afiliado: posso receber comissão. #publi\"}");
        String text=PomboNotificationWorker.publicationText("YOUTUBE_SHORTS","PRIVATE",3,meta);
        assertTrue(text.startsWith("📣 Publicar o vídeo v3 em YouTube Shorts? Visibilidade: privado."));
        assertTrue(text.contains("Título: Cabos em fuga") && text.contains("Link de afiliado"));
        assertTrue(PomboNotificationWorker.publicationText("TIKTOK","PUBLIC",3,meta).contains("PÚBLICO"));
        assertEquals("📣 Publicado em TikTok (não listado): https://x/1",PublicationController.publishedText("TikTok","UNLISTED","https://x/1"));
    }
    @Test void kitMetadataNeedsEveryDestinationAndDisclosure() throws Exception {
        var mapper=new ObjectMapper();
        var ok=mapper.createObjectNode();
        for(String d:PublicationController.DESTINATIONS) ok.putObject(d).put("titulo","Título").put("texto","Texto. Link de afiliado.");
        PublicationController.validateMetadata(ok);
        var semDivulgacao=ok.deepCopy(); ((com.fasterxml.jackson.databind.node.ObjectNode)semDivulgacao.path("KWAI")).put("texto","Compre já");
        assertThrows(Exception.class,()->PublicationController.validateMetadata(semDivulgacao));
        var semDestino=ok.deepCopy(); semDestino.remove("IG_STORY");
        assertThrows(Exception.class,()->PublicationController.validateMetadata(semDestino));
    }
}
