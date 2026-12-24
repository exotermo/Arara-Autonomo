package br.com.arara.api;

import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.pdmodel.PDPage;
import org.apache.pdfbox.pdmodel.PDPageContentStream;
import org.apache.pdfbox.pdmodel.common.PDRectangle;
import org.apache.pdfbox.pdmodel.font.PDType1Font;
import org.apache.pdfbox.pdmodel.font.Standard14Fonts;

import java.awt.Color;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * Relatório de desempenho em PDF (A4), montado só com o que a API de desempenho devolve. Usa as fontes padrão do PDF
 * (Helvetica), então não depende de fonte instalada no servidor; texto fora do alfabeto latino vira "?".
 */
final class RelatorioPdf {
    private static final float M = 42, L = PDRectangle.A4.getWidth(), A = PDRectangle.A4.getHeight();
    private static final Color TINTA = new Color(0x1F, 0x24, 0x33), SUAVE = new Color(0x6B, 0x72, 0x85), ROXO = new Color(0x6D, 0x4A, 0xF0),
        LINHA = new Color(0xE3, 0xE5, 0xEC), FUNDO = new Color(0xF4, 0xF2, 0xFE);
    private static final Locale BR = Locale.forLanguageTag("pt-BR");

    private final PDDocument doc = new PDDocument();
    private final PDType1Font normal = new PDType1Font(Standard14Fonts.FontName.HELVETICA);
    private final PDType1Font negrito = new PDType1Font(Standard14Fonts.FontName.HELVETICA_BOLD);
    private final String nome;
    private PDPageContentStream cs;
    private float y;
    private int pagina;

    private RelatorioPdf(String nome) { this.nome = nome; }

    /** Só caracteres que a codificação WinAnsi do PDF aceita. */
    static String limpo(Object o) {
        if (o == null) return "";
        var sb = new StringBuilder();
        for (char c : o.toString().toCharArray()) {
            if (c == '–' || c == '—') sb.append('-');
            else if (c == '‘' || c == '’') sb.append('\'');
            else if (c == '“' || c == '”') sb.append('"');
            else if (c == '•') sb.append('·');
            else if (c >= 0x20 && c < 0x7F || c >= 0xA0 && c <= 0xFF) sb.append(c);
            else if (c == '\n' || c == '\t') sb.append(' ');
            else if (!Character.isLowSurrogate(c) && !Character.isISOControl(c) && !Character.isHighSurrogate(c) && c != 0xFE0F && c != 0x200D) sb.append('?');
            else if (Character.isHighSurrogate(c)) sb.append('?');
        }
        return sb.toString();
    }

    static String numero(Object o) {
        if (o == null) return "-";
        long v = ((Number) o).longValue();
        return NumberFormat.getIntegerInstance(BR).format(v);
    }

    static String reais(Object o) {
        BigDecimal v = o == null ? BigDecimal.ZERO : new BigDecimal(o.toString());
        return NumberFormat.getCurrencyInstance(BR).format(v).replace('\u00a0', ' ');
    }

    static String pct(Object o) {
        return o == null ? "-" : String.format(BR, "%.1f%%", ((Number) o).doubleValue());
    }

    @SuppressWarnings("unchecked")
    static byte[] gerar(String nome, Map<String, Object> d) throws IOException {
        var r = new RelatorioPdf(nome);
        try { return r.montar(d); } finally { r.doc.close(); }
    }

    @SuppressWarnings("unchecked")
    private byte[] montar(Map<String, Object> d) throws IOException {
        var periodo = (Map<String, Object>) d.get("periodo");
        var totais = (Map<String, Object>) d.get("totais");
        novaPagina();
        texto(M, y, "Relatório de desempenho", negrito, 20, TINTA); y -= 20;
        texto(M, y, "Arara · " + data(periodo.get("inicio")) + " a " + data(periodo.get("fim")) + " (" + periodo.get("dias") + " dias)", normal, 10, SUAVE); y -= 14;
        if (!nome.isBlank()) { texto(M, y, "Preparado para " + nome, normal, 10, SUAVE); y -= 14; }
        y -= 10;

        // cartões de totais
        String[][] cartoes = {{"Vídeos", numero(totais.get("videos"))}, {"Visualizações", numero(totais.get("views"))}, {"Curtidas", numero(totais.get("likes"))},
            {"Comentários", numero(totais.get("comentarios"))}, {"Engajamento", pct(totais.get("engajamento"))}};
        float w = (L - 2 * M - 4 * 8) / 5;
        for (int i = 0; i < cartoes.length; i++) {
            float x = M + i * (w + 8);
            cs.setNonStrokingColor(FUNDO); cs.addRect(x, y - 44, w, 44); cs.fill();
            texto(x + 8, y - 16, cartoes[i][0], normal, 8, SUAVE);
            texto(x + 8, y - 36, cartoes[i][1], negrito, 15, TINTA);
        }
        y -= 62;

        var serie = (List<Map<String, Object>>) d.get("serie");
        titulo("Evolução diária de visualizações");
        grafico(serie);

        var redes = (List<Map<String, Object>>) d.get("porRede");
        titulo("Por rede");
        if (redes.isEmpty()) vazio("Ainda não há métricas de redes. A coleta roda uma vez por dia, depois das 6h.");
        else {
            tabela(new String[]{"Rede", "Vídeos", "Views", "Curtidas", "Coment.", "Engaj."}, new float[]{170, 55, 70, 70, 70, 60},
                redes.stream().map(x -> new String[]{limpo(x.get("nome")), numero(x.get("videos")), numero(x.get("views")), numero(x.get("likes")),
                    numero(x.get("comentarios")), pct(x.get("engajamento"))}).toList());
        }

        var videos = (List<Map<String, Object>>) d.get("porVideo");
        titulo("Vídeos");
        if (videos.isEmpty()) vazio("Nenhum vídeo publicado no período.");
        else {
            tabela(new String[]{"Vídeo", "Rede", "Views", "Engaj.", "Novas"}, new float[]{225, 90, 60, 55, 65},
                videos.stream().limit(15).map(x -> new String[]{cortar(limpo(x.get("titulo")), 46), limpo(PublicationController.NAMES.getOrDefault((String) x.get("rede"), (String) x.get("rede"))).replaceAll(" \\(.*\\)", ""),
                    x.get("views") == null ? "aguard." : numero(x.get("views")), pct(x.get("engajamento")), x.get("novasViews") == null ? "-" : "+" + numero(x.get("novasViews"))}).toList());
            if (videos.size() > 15) vazio("... e mais " + (videos.size() - 15) + " vídeos.");
        }

        var vendas = (Map<String, Object>) d.get("vendas");
        titulo("Vendas e comissão");
        if (((Number) vendas.get("pedidos")).longValue() == 0) vazio("Nenhuma venda confirmada no período. A comissão aparece quando a loja confirma os pedidos.");
        else {
            linha("Pedidos: " + numero(vendas.get("pedidos")) + "    Valor vendido: " + reais(vendas.get("valor")) + "    Comissão: " + reais(vendas.get("comissao")), negrito, 10, TINTA);
            var lojas = (List<Map<String, Object>>) vendas.get("porLoja");
            tabela(new String[]{"Loja", "Pedidos", "Comissão"}, new float[]{200, 80, 100},
                lojas.stream().map(x -> new String[]{limpo(x.get("loja")), numero(x.get("pedidos")), reais(x.get("comissao"))}).toList());
        }

        var avisos = (List<String>) d.get("avisos");
        if (!avisos.isEmpty()) {
            titulo("Observações");
            for (var a : avisos) paragrafo("- " + limpo(a), normal, 9, SUAVE);
        }
        y -= 8;
        paragrafo(limpo(d.get("observacao")), normal, 8, SUAVE);
        fechar();
        var out = new ByteArrayOutputStream();
        doc.save(out);
        return out.toByteArray();
    }

    private static String data(Object iso) {
        var p = String.valueOf(iso).split("-");
        return p.length == 3 ? p[2] + "/" + p[1] + "/" + p[0] : String.valueOf(iso);
    }

    private static String cortar(String s, int n) { return s.length() <= n ? s : s.substring(0, n - 1) + "…".replace("…", "."); }

    private void novaPagina() throws IOException {
        fechar();
        var p = new PDPage(PDRectangle.A4);
        doc.addPage(p);
        cs = new PDPageContentStream(doc, p);
        pagina++;
        y = A - M;
    }

    private void fechar() throws IOException {
        if (cs == null) return;
        texto(M, 24, "Gerado pelo Arara · página " + pagina, normal, 8, SUAVE);
        cs.close(); cs = null;
    }

    private void garantir(float h) throws IOException { if (y - h < M + 14) novaPagina(); }

    private void texto(float x, float yy, String t, PDType1Font f, float tam, Color c) throws IOException {
        cs.beginText(); cs.setFont(f, tam); cs.setNonStrokingColor(c); cs.newLineAtOffset(x, yy); cs.showText(limpo(t)); cs.endText();
    }

    private void titulo(String t) throws IOException {
        garantir(60);
        y -= 8;
        texto(M, y, t, negrito, 12, ROXO); y -= 6;
        cs.setStrokingColor(LINHA); cs.moveTo(M, y); cs.lineTo(L - M, y); cs.stroke(); y -= 14;
    }

    private void vazio(String t) throws IOException { paragrafo(t, normal, 9, SUAVE); }

    private void linha(String t, PDType1Font f, float tam, Color c) throws IOException { garantir(16); texto(M, y, t, f, tam, c); y -= 16; }

    /** Quebra o texto na largura útil. */
    private void paragrafo(String t, PDType1Font f, float tam, Color c) throws IOException {
        var linha = new StringBuilder();
        float max = L - 2 * M;
        for (var palavra : t.split(" ")) {
            var teste = linha.isEmpty() ? palavra : linha + " " + palavra;
            if (f.getStringWidth(teste) / 1000 * tam > max && !linha.isEmpty()) { linha(linha.toString(), f, tam, c); linha.setLength(0); linha.append(palavra); }
            else { linha.setLength(0); linha.append(teste); }
        }
        if (!linha.isEmpty()) linha(linha.toString(), f, tam, c);
    }

    private void tabela(String[] cab, float[] larg, List<String[]> linhas) throws IOException {
        garantir(34);
        float x = M;
        cs.setNonStrokingColor(FUNDO); cs.addRect(M, y - 5, L - 2 * M, 17); cs.fill();
        for (int i = 0; i < cab.length; i++) { texto(i == 0 || i == 1 && cab[1].equals("Rede") ? x + 4 : x + larg[i] - 4 - negrito.getStringWidth(cab[i]) / 1000 * 8, y, cab[i], negrito, 8, TINTA); x += larg[i]; }
        y -= 18;
        for (var l : linhas) {
            garantir(18);
            x = M;
            for (int i = 0; i < l.length; i++) {
                String c = l[i];
                texto(i == 0 || i == 1 && cab[1].equals("Rede") ? x + 4 : x + larg[i] - 4 - normal.getStringWidth(limpo(c)) / 1000 * 9, y, c, normal, 9, TINTA);
                x += larg[i];
            }
            cs.setStrokingColor(LINHA); cs.moveTo(M, y - 5); cs.lineTo(L - M, y - 5); cs.stroke();
            y -= 17;
        }
        y -= 4;
    }

    /** Barras simples de visualizações novas por dia. */
    private void grafico(List<Map<String, Object>> serie) throws IOException {
        float h = 80, larg = L - 2 * M;
        garantir(h + 30);
        long max = 0;
        for (var s : serie) max = Math.max(max, ((Number) s.get("views")).longValue());
        if (max == 0) { vazio("Sem novas visualizações registradas no período. As métricas são coletadas uma vez por dia e a primeira coleta de cada vídeo não entra na evolução."); return; }
        float base = y - h, bw = larg / serie.size();
        cs.setNonStrokingColor(ROXO);
        for (int i = 0; i < serie.size(); i++) {
            long v = ((Number) serie.get(i).get("views")).longValue();
            float bh = Math.max(v > 0 ? 1.5f : 0, h * v / max);
            cs.addRect(M + i * bw + 0.5f, base, Math.max(1, bw - 1), bh); cs.fill();
        }
        cs.setStrokingColor(LINHA); cs.moveTo(M, base); cs.lineTo(L - M, base); cs.stroke();
        texto(M, base - 11, data(serie.getFirst().get("dia")), normal, 8, SUAVE);
        String fim = data(serie.getLast().get("dia"));
        texto(L - M - normal.getStringWidth(fim) / 1000 * 8, base - 11, fim, normal, 8, SUAVE);
        String maxTxt = "máx. " + numero(max) + "/dia";
        texto(M + (larg - normal.getStringWidth(maxTxt) / 1000 * 8) / 2, base - 11, maxTxt, normal, 8, SUAVE);
        y = base - 26;
    }
}
