package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Set;

/**
 * Checagem dos modelos enviados ao Acervo (marco 111), sem abrir nada externo nem executar nada do arquivo.
 * - .glb: glTF 2.0 binário, texturas embutidas, sem compressão que o Blender não abre, até {@link #MAX_TRIANGULOS}
 *   triângulos, medidas (com as transformações dos nós) entre 1 cm e 20 m.
 * - .png: até 4096 px e com canal de transparência.
 * - .svg: XML sem DTD, sem script, sem eventos e sem referência externa.
 * Formato errado (não é glb/png/svg de verdade) lança {@link IllegalArgumentException} (vira 400); o resto devolve
 * {@link Resultado} com o motivo da recusa em português, pronto para o painel.
 */
final class AnaliseModelo {
    static final int MAX_TRIANGULOS = 150_000, MAX_PX = 4096;
    private static final Set<String> EXT_RECUSADAS = Set.of("KHR_draco_mesh_compression", "EXT_meshopt_compression", "KHR_texture_basisu");
    private static final ObjectMapper JSON = new ObjectMapper();

    record Resultado(String erro, double[] dims, Integer triangulos) {
        static Resultado recusa(String erro) { return new Resultado(erro, null, null); }
        boolean ok() { return erro == null; }
    }

    private AnaliseModelo() {}

    static String formatoPeloTipo(String contentType) {
        String t = contentType == null ? "" : contentType.toLowerCase(Locale.ROOT).split(";")[0].strip();
        return switch (t) {
            case "model/gltf-binary" -> "glb";
            case "image/png" -> "png";
            case "image/svg+xml" -> "svg";
            default -> throw new IllegalArgumentException("Formato não aceito: envie .glb (3D), .png ou .svg (2D)");
        };
    }

    static Resultado analisar(String formato, Path arquivo) throws IOException {
        return switch (formato) {
            case "glb" -> glb(Files.readAllBytes(arquivo));
            case "png" -> png(arquivo);
            case "svg" -> svg(Files.readAllBytes(arquivo));
            default -> throw new IllegalArgumentException("formato");
        };
    }

    // ------------------------------------------------------------------ glb
    static Resultado glb(byte[] b) throws IOException {
        var bb = ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);
        if (b.length < 20 || bb.getInt(0) != 0x46546C67) throw new IllegalArgumentException("Este arquivo não é um .glb (glTF binário)");
        if (bb.getInt(4) != 2) return Resultado.recusa("Só glTF 2.0: exporte de novo como glTF Binary (.glb)");
        if (Integer.toUnsignedLong(bb.getInt(8)) != b.length) return Resultado.recusa("Arquivo .glb incompleto ou corrompido");
        long jsonLen = Integer.toUnsignedLong(bb.getInt(12));
        if (bb.getInt(16) != 0x4E4F534A || 20 + jsonLen > b.length) return Resultado.recusa("Arquivo .glb sem o bloco JSON");
        JsonNode g;
        try { g = JSON.readTree(new String(b, 20, (int) jsonLen, StandardCharsets.UTF_8)); }
        catch (IOException e) { return Resultado.recusa("O JSON interno do .glb está inválido"); }
        for (JsonNode e : g.path("extensionsRequired"))
            if (EXT_RECUSADAS.contains(e.asText())) return Resultado.recusa("Compressão " + e.asText() + " não é aceita: exporte sem compressão (Draco/Meshopt)");
        for (JsonNode buf : g.path("buffers"))
            if (buf.has("uri")) return Resultado.recusa("O .glb aponta para arquivos externos: exporte como glTF Binary com tudo embutido");
        for (JsonNode img : g.path("images"))
            if (img.has("uri")) return Resultado.recusa("Textura fora do arquivo: embuta as texturas (glTF Binary .glb)");
        JsonNode meshes = g.path("meshes"), acc = g.path("accessors");
        if (!meshes.isArray() || meshes.isEmpty()) return Resultado.recusa("O arquivo não tem nenhuma malha 3D");
        // triângulos por malha (cada instância conta) e caixa no espaço do mundo
        long[] tri = new long[meshes.size()];
        double[][] caixaMalha = new double[meshes.size()][];
        for (int m = 0; m < meshes.size(); m++) {
            for (JsonNode p : meshes.get(m).path("primitives")) {
                int modo = p.path("mode").asInt(4);
                JsonNode pos = acc.path(p.path("attributes").path("POSITION").asInt(-1));
                long n = p.has("indices") ? acc.path(p.path("indices").asInt()).path("count").asLong() : pos.path("count").asLong();
                tri[m] += modo == 4 ? n / 3 : (modo == 5 || modo == 6) ? Math.max(0, n - 2) : 0;
                JsonNode mn = pos.path("min"), mx = pos.path("max");
                if (mn.size() == 3 && mx.size() == 3) {
                    double[] c = caixaMalha[m] == null ? new double[]{Double.MAX_VALUE, Double.MAX_VALUE, Double.MAX_VALUE, -Double.MAX_VALUE, -Double.MAX_VALUE, -Double.MAX_VALUE} : caixaMalha[m];
                    for (int i = 0; i < 3; i++) { c[i] = Math.min(c[i], mn.get(i).asDouble()); c[i + 3] = Math.max(c[i + 3], mx.get(i).asDouble()); }
                    caixaMalha[m] = c;
                }
            }
        }
        double[] mundo = {Double.MAX_VALUE, Double.MAX_VALUE, Double.MAX_VALUE, -Double.MAX_VALUE, -Double.MAX_VALUE, -Double.MAX_VALUE};
        long[] total = {0};
        JsonNode nodes = g.path("nodes");
        JsonNode cena = g.path("scenes").path(g.path("scene").asInt(0));
        var raizes = cena.path("nodes");
        if (!raizes.isArray() || raizes.isEmpty()) {        // sem cena: todos os nós que não são filhos de ninguém
            var filhos = new java.util.HashSet<Integer>();
            for (JsonNode n : nodes) for (JsonNode c : n.path("children")) filhos.add(c.asInt());
            var lista = JSON.createArrayNode();
            for (int i = 0; i < nodes.size(); i++) if (!filhos.contains(i)) lista.add(i);
            raizes = lista;
        }
        for (JsonNode r : raizes) visitar(nodes, r.asInt(), identidade(), tri, caixaMalha, mundo, total, 0);
        if (total[0] == 0) return Resultado.recusa("O arquivo não tem triângulos visíveis na cena");
        if (total[0] > MAX_TRIANGULOS)
            return Resultado.recusa(String.format(Locale.ROOT, "Modelo pesado demais: %,d triângulos (máximo %,d). Simplifique (Decimate) e envie de novo", total[0], MAX_TRIANGULOS).replace(',', '.'));
        if (mundo[0] == Double.MAX_VALUE) return Resultado.recusa("O .glb não informa as medidas da malha (min/max)");
        // glTF é Y para cima; o acervo usa (largura x, profundidade y, altura z)
        double[] dims = {mundo[3] - mundo[0], mundo[5] - mundo[2], mundo[4] - mundo[1]};
        double maior = Math.max(dims[0], Math.max(dims[1], dims[2]));
        if (maior > 20) return Resultado.recusa(String.format(Locale.ROOT, "O modelo mede %.1f m: exporte em metros (escala 1 = 1 m)", maior).replace('.', ','));
        if (maior < 0.01) return Resultado.recusa("O modelo mede menos de 1 cm: exporte em metros (escala 1 = 1 m)");
        for (int i = 0; i < 3; i++) dims[i] = Math.round(dims[i] * 1000) / 1000.0;
        return new Resultado(null, dims, (int) total[0]);
    }

    private static void visitar(JsonNode nodes, int i, double[] pai, long[] tri, double[][] caixa, double[] mundo, long[] total, int prof) {
        if (prof > 64 || i < 0 || i >= nodes.size()) return;
        JsonNode n = nodes.get(i);
        double[] m = mult(pai, local(n));
        int malha = n.path("mesh").asInt(-1);
        if (malha >= 0 && malha < tri.length) {
            total[0] += tri[malha];
            double[] c = caixa[malha];
            if (c != null) for (int k = 0; k < 8; k++) {
                double x = (k & 1) == 0 ? c[0] : c[3], y = (k & 2) == 0 ? c[1] : c[4], z = (k & 4) == 0 ? c[2] : c[5];
                double wx = m[0] * x + m[4] * y + m[8] * z + m[12], wy = m[1] * x + m[5] * y + m[9] * z + m[13], wz = m[2] * x + m[6] * y + m[10] * z + m[14];
                mundo[0] = Math.min(mundo[0], wx); mundo[1] = Math.min(mundo[1], wy); mundo[2] = Math.min(mundo[2], wz);
                mundo[3] = Math.max(mundo[3], wx); mundo[4] = Math.max(mundo[4], wy); mundo[5] = Math.max(mundo[5], wz);
            }
        }
        for (JsonNode c : n.path("children")) visitar(nodes, c.asInt(), m, tri, caixa, mundo, total, prof + 1);
    }

    private static double[] identidade() { return new double[]{1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1}; }

    /** Matriz local (coluna maior, como no glTF): `matrix` ou T·R·S. */
    static double[] local(JsonNode n) {
        if (n.path("matrix").size() == 16) { double[] m = new double[16]; for (int i = 0; i < 16; i++) m[i] = n.get("matrix").get(i).asDouble(); return m; }
        JsonNode t = n.path("translation"), r = n.path("rotation"), s = n.path("scale");
        double tx = t.path(0).asDouble(0), ty = t.path(1).asDouble(0), tz = t.path(2).asDouble(0);
        double qx = r.path(0).asDouble(0), qy = r.path(1).asDouble(0), qz = r.path(2).asDouble(0), qw = r.path(3).asDouble(1);
        double sx = s.path(0).asDouble(1), sy = s.path(1).asDouble(1), sz = s.path(2).asDouble(1);
        return new double[]{
            (1 - 2 * (qy * qy + qz * qz)) * sx, (2 * (qx * qy + qz * qw)) * sx, (2 * (qx * qz - qy * qw)) * sx, 0,
            (2 * (qx * qy - qz * qw)) * sy, (1 - 2 * (qx * qx + qz * qz)) * sy, (2 * (qy * qz + qx * qw)) * sy, 0,
            (2 * (qx * qz + qy * qw)) * sz, (2 * (qy * qz - qx * qw)) * sz, (1 - 2 * (qx * qx + qy * qy)) * sz, 0,
            tx, ty, tz, 1};
    }

    static double[] mult(double[] a, double[] b) {
        double[] r = new double[16];
        for (int c = 0; c < 4; c++) for (int l = 0; l < 4; l++) {
            double v = 0;
            for (int k = 0; k < 4; k++) v += a[k * 4 + l] * b[c * 4 + k];
            r[c * 4 + l] = v;
        }
        return r;
    }

    // ------------------------------------------------------------------ png
    static Resultado png(Path arquivo) throws IOException {
        try (var in = Files.newInputStream(arquivo)) {
            byte[] cab = in.readNBytes(8);
            if (cab.length < 8 || (cab[0] & 0xff) != 0x89 || cab[1] != 'P' || cab[2] != 'N' || cab[3] != 'G')
                throw new IllegalArgumentException("Este arquivo não é um .png");
            boolean alfa = false, ihdr = false;
            while (true) {
                byte[] h = in.readNBytes(8);
                if (h.length < 8) break;
                long len = Integer.toUnsignedLong(ByteBuffer.wrap(h, 0, 4).getInt());
                String tipo = new String(h, 4, 4, StandardCharsets.US_ASCII);
                if (tipo.equals("IHDR")) {
                    byte[] d = in.readNBytes((int) Math.min(len, 13));
                    if (d.length < 13) return Resultado.recusa("PNG corrompido");
                    var bb = ByteBuffer.wrap(d);
                    long w = Integer.toUnsignedLong(bb.getInt(0)), hh = Integer.toUnsignedLong(bb.getInt(4));
                    int cor = d[9] & 0xff;
                    if (w > MAX_PX || hh > MAX_PX) return Resultado.recusa("Imagem grande demais: até " + MAX_PX + " × " + MAX_PX + " px");
                    if (w < 32 || hh < 32) return Resultado.recusa("Imagem pequena demais: pelo menos 32 × 32 px");
                    alfa = cor == 4 || cor == 6;
                    ihdr = true;
                    in.skipNBytes(len - 13 + 4);
                    continue;
                }
                if (!ihdr) return Resultado.recusa("PNG corrompido");
                if (tipo.equals("tRNS")) alfa = true;
                if (tipo.equals("IDAT") || tipo.equals("IEND")) break;
                in.skipNBytes(len + 4);
            }
            if (!ihdr) return Resultado.recusa("PNG corrompido");
            if (!alfa) return Resultado.recusa("O PNG precisa ter fundo transparente (recorte sem fundo)");
            return new Resultado(null, null, null);
        } catch (java.io.EOFException e) { return Resultado.recusa("PNG corrompido"); }
    }

    // ------------------------------------------------------------------ svg
    private static final Set<String> SVG_PROIBIDOS = Set.of("script", "foreignobject", "iframe", "embed", "object", "audio", "video", "animate",
        "set", "animatemotion", "animatetransform", "handler", "listener");

    static Resultado svg(byte[] b) {
        org.w3c.dom.Document doc;
        try {
            var f = DocumentBuilderFactory.newInstance();
            f.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
            f.setFeature("http://xml.org/sax/features/external-general-entities", false);
            f.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
            f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
            f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
            f.setXIncludeAware(false);
            f.setExpandEntityReferences(false);
            f.setNamespaceAware(true);
            var db = f.newDocumentBuilder();
            db.setErrorHandler(null);
            doc = db.parse(new ByteArrayInputStream(b));
        } catch (Exception e) {
            throw new IllegalArgumentException("Este arquivo não é um .svg válido (XML sem DTD)");
        }
        Element raiz = doc.getDocumentElement();
        if (raiz == null || !"svg".equals(raiz.getLocalName() == null ? raiz.getNodeName() : raiz.getLocalName()))
            throw new IllegalArgumentException("Este arquivo não é um .svg");
        String erro = varrer(raiz, 0);
        return erro == null ? new Resultado(null, null, null) : Resultado.recusa(erro);
    }

    private static String varrer(Element e, int prof) {
        if (prof > 200) return "SVG aninhado demais";
        String nome = (e.getLocalName() == null ? e.getNodeName() : e.getLocalName()).toLowerCase(Locale.ROOT);
        if (SVG_PROIBIDOS.contains(nome)) return "O SVG tem <" + nome + ">: envie só o desenho (sem scripts, animações ou conteúdo embutido)";
        var attrs = e.getAttributes();
        for (int i = 0; i < attrs.getLength(); i++) {
            var a = attrs.item(i);
            String an = (a.getLocalName() == null ? a.getNodeName() : a.getLocalName()).toLowerCase(Locale.ROOT), v = a.getNodeValue().strip().toLowerCase(Locale.ROOT);
            if (an.startsWith("on")) return "O SVG tem eventos (" + an + "): envie só o desenho";
            if ((an.equals("href") || an.equals("src")) && !v.startsWith("#") && !v.startsWith("data:image/png") && !v.startsWith("data:image/jpeg"))
                return "O SVG aponta para um endereço externo: deixe tudo dentro do arquivo";
            if (v.contains("javascript:") || v.contains("@import") || (v.contains("url(") && !v.matches("(?s).*url\\(\\s*['\"]?#.*")))
                return "O SVG tem referências externas em estilo: deixe tudo dentro do arquivo";
        }
        if (nome.equals("style") && e.getTextContent().toLowerCase(Locale.ROOT).matches("(?s).*(@import|url\\(\\s*['\"]?(?!#)).*"))
            return "O SVG tem referências externas em estilo: deixe tudo dentro do arquivo";
        for (Node c = e.getFirstChild(); c != null; c = c.getNextSibling())
            if (c instanceof Element filho) { String r = varrer(filho, prof + 1); if (r != null) return r; }
        return null;
    }
}
