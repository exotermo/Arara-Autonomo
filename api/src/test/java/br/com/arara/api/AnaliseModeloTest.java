package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import javax.imageio.ImageIO;
import java.awt.image.BufferedImage;
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;

class AnaliseModeloTest {
    private static final ObjectMapper J = new ObjectMapper();

    /** GLB mínimo: uma malha (caixa de min/max dada, `n` índices) num nó com o TRS dado. */
    static byte[] glb(Map<String, Object> no, double[] min, double[] max, long indices, Map<String, Object> extra) throws Exception {
        var g = new java.util.LinkedHashMap<String, Object>();
        g.put("asset", Map.of("version", "2.0"));
        g.put("scene", 0);
        g.put("scenes", java.util.List.of(Map.of("nodes", java.util.List.of(0))));
        var n = new java.util.LinkedHashMap<String, Object>(no); n.put("mesh", 0);
        g.put("nodes", java.util.List.of(n));
        g.put("meshes", java.util.List.of(Map.of("primitives", java.util.List.of(Map.of("attributes", Map.of("POSITION", 0), "indices", 1)))));
        g.put("accessors", java.util.List.of(
            Map.of("count", 8, "type", "VEC3", "componentType", 5126, "min", min, "max", max),
            Map.of("count", indices, "type", "SCALAR", "componentType", 5125)));
        g.put("buffers", java.util.List.of(Map.of("byteLength", 4)));
        g.putAll(extra);
        byte[] js = J.writeValueAsBytes(g);
        int pad = (4 - js.length % 4) % 4;
        byte[] bin = new byte[4];
        var bb = ByteBuffer.allocate(12 + 8 + js.length + pad + 8 + bin.length).order(ByteOrder.LITTLE_ENDIAN);
        bb.putInt(0x46546C67).putInt(2).putInt(bb.capacity());
        bb.putInt(js.length + pad).putInt(0x4E4F534A).put(js);
        for (int i = 0; i < pad; i++) bb.put((byte) ' ');
        bb.putInt(bin.length).putInt(0x004E4942).put(bin);
        return bb.array();
    }

    @Test void glbMedeComTransformacaoDoNoEConvertePara_ZParaCima() throws Exception {
        // 1 x 0,5 x 0,2 (x, y, z do glTF), escala 2 e girado 90° em Y: x vira z e z vira x
        double s = Math.sqrt(0.5);
        var r = AnaliseModelo.glb(glb(Map.of("scale", new double[]{2, 2, 2}, "rotation", new double[]{0, s, 0, s}),
            new double[]{-0.5, 0, -0.1}, new double[]{0.5, 0.5, 0.1}, 36, Map.of()));
        assertTrue(r.ok(), r.erro());
        assertArrayEquals(new double[]{0.4, 2.0, 1.0}, r.dims(), 1e-6);   // largura (x), profundidade (z do glTF), altura (y do glTF)
        assertEquals(12, r.triangulos());
    }

    @Test void glbRecusas() throws Exception {
        double[] lo = {0, 0, 0}, hi = {1, 1, 1};
        assertTrue(AnaliseModelo.glb(glb(Map.of(), lo, hi, 3L * 200_000, Map.of())).erro().contains("pesado demais"));
        assertTrue(AnaliseModelo.glb(glb(Map.of("scale", new double[]{100, 100, 100}), lo, hi, 36, Map.of())).erro().contains("exporte em metros"));
        assertTrue(AnaliseModelo.glb(glb(Map.of(), lo, new double[]{0.001, 0.001, 0.001}, 36, Map.of())).erro().contains("menos de 1 cm"));
        assertTrue(AnaliseModelo.glb(glb(Map.of(), lo, hi, 36, Map.of("images", java.util.List.of(Map.of("uri", "textura.png"))))).erro().contains("Textura fora"));
        assertTrue(AnaliseModelo.glb(glb(Map.of(), lo, hi, 36, Map.of("buffers", java.util.List.of(Map.of("uri", "https://x/y.bin", "byteLength", 4))))).erro().contains("externos"));
        assertTrue(AnaliseModelo.glb(glb(Map.of(), lo, hi, 36, Map.of("extensionsRequired", java.util.List.of("KHR_draco_mesh_compression")))).erro().contains("Draco"));
        byte[] cortado = glb(Map.of(), lo, hi, 36, Map.of());
        assertTrue(AnaliseModelo.glb(java.util.Arrays.copyOf(cortado, cortado.length - 4)).erro().contains("incompleto"));
        assertThrows(IllegalArgumentException.class, () -> AnaliseModelo.glb("isto nao e um glb de verdade".getBytes()));
    }

    @Test void pngPrecisaDeTransparencia(@TempDir Path d) throws Exception {
        Path com = d.resolve("a.png"), sem = d.resolve("b.png"), mini = d.resolve("c.png");
        ImageIO.write(new BufferedImage(64, 64, BufferedImage.TYPE_INT_ARGB), "png", com.toFile());
        ImageIO.write(new BufferedImage(64, 64, BufferedImage.TYPE_INT_RGB), "png", sem.toFile());
        ImageIO.write(new BufferedImage(8, 8, BufferedImage.TYPE_INT_ARGB), "png", mini.toFile());
        assertTrue(AnaliseModelo.png(com).ok());
        assertTrue(AnaliseModelo.png(sem).erro().contains("transparente"));
        assertTrue(AnaliseModelo.png(mini).erro().contains("pequena"));
        Path falso = d.resolve("d.png"); Files.writeString(falso, "GIF89a...");
        assertThrows(IllegalArgumentException.class, () -> AnaliseModelo.png(falso));
    }

    @Test void svgSoDesenho() {
        String ok = "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 10'><defs><linearGradient id='g'/></defs><rect fill='url(#g)' width='10' height='10'/><use href='#g'/></svg>";
        assertTrue(AnaliseModelo.svg(ok.getBytes(StandardCharsets.UTF_8)).ok());
        for (String ruim : new String[]{
            "<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
            "<svg xmlns='http://www.w3.org/2000/svg' onload='alert(1)'/>",
            "<svg xmlns='http://www.w3.org/2000/svg' xmlns:x='http://www.w3.org/1999/xlink'><image x:href='https://evil/x.png'/></svg>",
            "<svg xmlns='http://www.w3.org/2000/svg'><foreignObject/></svg>",
            "<svg xmlns='http://www.w3.org/2000/svg'><style>@import url(https://evil/a.css);</style></svg>",
            "<svg xmlns='http://www.w3.org/2000/svg'><rect style='fill:url(https://evil/x)'/></svg>"})
            assertNotNull(AnaliseModelo.svg(ruim.getBytes(StandardCharsets.UTF_8)).erro(), ruim);
        assertThrows(IllegalArgumentException.class, () -> AnaliseModelo.svg("<!DOCTYPE svg [<!ENTITY x SYSTEM 'file:///etc/passwd'>]><svg>&x;</svg>".getBytes()));
        assertThrows(IllegalArgumentException.class, () -> AnaliseModelo.svg("<html/>".getBytes()));
    }

    @Test void slugSemAcento() {
        assertEquals("fone_de_ouvido_sem_fio", AcervoController.slug("  Fone de Ouvido — sem fio! "));
        assertEquals("modelo", AcervoController.slug("★★★"));
    }

    @Test void pngVazioNaoPassa(@TempDir Path d) throws Exception {
        var out = new ByteArrayOutputStream();
        out.write(new byte[]{(byte) 0x89, 'P', 'N', 'G', 13, 10, 26, 10});
        Path p = d.resolve("x.png"); Files.write(p, out.toByteArray());
        assertTrue(AnaliseModelo.png(p).erro().contains("corrompido"));
    }
}
