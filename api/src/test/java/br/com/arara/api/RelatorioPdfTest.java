package br.com.arara.api;

import org.apache.pdfbox.Loader;
import org.apache.pdfbox.text.PDFTextStripper;
import org.junit.jupiter.api.Test;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;

import static org.junit.jupiter.api.Assertions.*;

class RelatorioPdfTest {
    private static Map<String, Object> dados(boolean vazio) {
        var serie = new ArrayList<Map<String, Object>>();
        for (int i = 0; i < 30; i++) serie.add(Map.of("dia", String.format("2026-12-%02d", i + 1), "views", vazio ? 0L : (long) (i * 37 % 200), "likes", 1L, "comentarios", 0L, "compartilhamentos", 0L));
        var videos = new ArrayList<Map<String, Object>>();
        var redes = new ArrayList<Map<String, Object>>();
        if (!vazio) {
            for (int i = 0; i < 20; i++) {
                var v = new LinkedHashMap<String, Object>();
                v.put("titulo", i == 0 ? "Organizador de cabos 🔥 “incrível” – ação" : "Vídeo " + i); v.put("rede", i % 2 == 0 ? "IG_REELS" : "TIKTOK");
                v.put("views", i == 3 ? null : 1000L * (20 - i)); v.put("engajamento", 4.5); v.put("novasViews", i == 1 ? null : 12L);
                videos.add(v);
            }
            redes.add(Map.of("rede", "TIKTOK", "nome", "TikTok", "videos", 10L, "views", 123456L, "likes", 5000L, "comentarios", 300L, "compartilhamentos", 20L, "engajamento", 4.3));
        }
        var d = new LinkedHashMap<String, Object>();
        d.put("periodo", Map.of("inicio", "2026-12-01", "fim", "2026-12-30", "dias", 30));
        d.put("totais", Map.of("videos", videos.size(), "views", vazio ? 0L : 123456L, "likes", 5000L, "comentarios", 300L, "compartilhamentos", 20L, "engajamento", vazio ? 0.0 : 4.3));
        d.put("porRede", redes); d.put("porVideo", videos); d.put("serie", serie);
        d.put("vendas", Map.of("pedidos", vazio ? 0L : 3L, "valor", new java.math.BigDecimal("259.90"), "comissao", new java.math.BigDecimal("18.5"),
            "porLoja", vazio ? List.of() : List.of(Map.of("loja", "SHOPEE", "pedidos", 3L, "comissao", new java.math.BigDecimal("18.5")))));
        d.put("avisos", List.of("Instagram: falta a permissão de métricas. Reconecte em Integrações depois de liberá-la no app da Meta, que é um texto bem comprido para quebrar linha."));
        d.put("observacao", "Views são o total acumulado até a última coleta.");
        return d;
    }

    private static String texto(byte[] pdf) throws Exception {
        try (var doc = Loader.loadPDF(pdf)) { return new PDFTextStripper().getText(doc); }
    }

    @Test void geraPdfComAcentosEEmoji() throws Exception {
        byte[] pdf = RelatorioPdf.gerar("João Conceição", dados(false));
        assertEquals("%PDF", new String(pdf, 0, 4));
        String t = texto(pdf);
        assertTrue(t.contains("Relatório de desempenho") && t.contains("João Conceição") && t.contains("Comissão") && t.contains("123.456"), t);
        assertTrue(t.contains("Organizador de cabos ? \"incrível\" - ação") || t.contains("Organizador de cabos"), t);
        assertTrue(t.contains("aguard."), "vídeo sem métrica não vira zero");
        assertTrue(t.contains("mais 5 vídeos"), "lista corta em 15");
        String saida = System.getenv("ARARA_PDF_AMOSTRA");
        if (saida != null) Files.write(Path.of(saida), pdf);
    }

    @Test void semDadosExplicaAColeta() throws Exception {
        String t = texto(RelatorioPdf.gerar("", dados(true)));
        assertTrue(t.contains("Ainda não há métricas") && t.contains("Nenhuma venda confirmada") && t.contains("Nenhum vídeo publicado"), t);
    }

    @Test void limpoNaoQuebraComCaracteresForaDoLatim() {
        assertEquals("a? b-c", RelatorioPdf.limpo("a\uD83D\uDD25 b–c").replace("??", "?"));
        assertEquals("", RelatorioPdf.limpo(null));
    }
}
