package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.stereotype.Component;
import java.text.Normalizer;
import java.util.*;
import java.util.regex.Pattern;

/**
 * Gerador de presets (marco 108): descrição em texto livre → spec v2 válido, por regras locais (sem IA, sem custo).
 * O spec volta ao editor do painel para a pessoa ajustar; nada é salvo aqui. As notas dizem o que foi entendido.
 */
@Component
class GeradorPreset {
    private final ObjectMapper json;
    private final Presets presets;

    GeradorPreset(ObjectMapper json, Presets presets) { this.json = json; this.presets = presets; }

    record Resultado(ObjectNode spec, List<String> notas) {}

    private static String norm(String s) {
        return Normalizer.normalize(s, Normalizer.Form.NFD).replaceAll("\\p{M}", "").toLowerCase(Locale.ROOT);
    }

    private static boolean tem(String t, String regex) { return Pattern.compile("\\b(" + regex + ")").matcher(t).find(); }

    private static final Map<String, String> MOTOR_NOME = Map.of("3d_cartoon", "3D cartoon", "2d_papel", "2D papel",
        "25d_camadas", "Ator 2.5D", "3d_explicativo", "Explicativo (massinha)", "lowpoly_quiz", "Quiz low-poly");
    private static final LinkedHashMap<String, String> REACOES = new LinkedHashMap<>();
    private static final LinkedHashMap<String, String> CORES = new LinkedHashMap<>();
    static {
        REACOES.put("susto", "susto|assust|grit|pul");
        REACOES.put("raiva", "raiva|brav|irrit|nervos|furios");
        REACOES.put("facepalm", "facepalm|vergonh|mao na testa|vacil|burr");
        REACOES.put("sei_la", "sei la|duvid|confus|ombro");
        REACOES.put("comemorar", "comemor|feliz|alegr|festa|vibr");
        REACOES.put("desmaiar", "desmai|cai duro|morr");
        REACOES.put("cochilar", "cochil|sono|dorm|preguic");
        CORES.put("vermelh", "#e04848"); CORES.put("laranja", "#f28c28"); CORES.put("amarel", "#ffd21f");
        CORES.put("verde", "#3bb26b"); CORES.put("azul", "#2f7de1"); CORES.put("roxo", "#8a4fd6");
        CORES.put("rosa", "#f06aa8"); CORES.put("branc", "#ffffff"); CORES.put("pret", "#1c1c1c");
        CORES.put("dourad", "#d9a521");
    }

    Resultado gerar(String descricao, String motorPedido) {
        String t = norm(descricao);
        var notas = new ArrayList<String>();
        ObjectNode s = json.createObjectNode();
        s.put("versao", 2);
        // motor
        String motor = motorPedido;
        if (motor == null || motor.isBlank()) {
            if (tem(t, "2d|papel|desenho|recort|cartoon plano|chapad")) motor = "2d_papel";
            else if (tem(t, "quiz|pergunta|low.?poly|bloc|cubo|alternativ")) motor = "lowpoly_quiz";
            else if (tem(t, "massinha|explica|didat|passo a passo|natal|educativ")) motor = "3d_explicativo";
            else motor = "3d_cartoon";
            notas.add("Estilo " + MOTOR_NOME.get(motor) + (motor.equals("3d_cartoon") ? " (padrão)" : " (pedido na descrição)"));
        } else notas.add("Estilo " + MOTOR_NOME.getOrDefault(motor, motor) + " (escolhido)");
        if (!presets.pronto(motor)) {
            notas.add(MOTOR_NOME.getOrDefault(motor, motor) + " ainda está em construção; usei o 3D cartoon");
            motor = "3d_cartoon";
        }
        s.put("motor", motor);
        // título
        String titulo = descricao.strip().replaceAll("\\s+", " ");
        int corte = titulo.indexOf(','); if (corte > 8) titulo = titulo.substring(0, corte);
        if (titulo.length() > 40) titulo = titulo.substring(0, 40).replaceAll("\\s+\\S*$", "");
        titulo = titulo.isEmpty() ? "Meu preset" : Character.toUpperCase(titulo.charAt(0)) + titulo.substring(1);
        s.put("titulo", titulo);
        s.put("descricao", descricao.strip().length() > 200 ? descricao.strip().substring(0, 197) + "..." : descricao.strip());
        // ritmo e câmera
        ObjectNode camera = json.createObjectNode();
        ObjectNode gags = json.createObjectNode();
        if (tem(t, "rapid|frenetic|caot|aceler|insan|doid|loucur|agitad")) {
            camera.put("corte_s", motor.equals("3d_cartoon") ? 1.6 : 1.0);
            ObjectNode tremor = json.createObjectNode().put("ativo", true).put("intensidade", 0.02).put("velocidade", 4.0);
            gags.set("tremor", tremor);
            notas.add("Ritmo rápido: corte a cada " + camera.get("corte_s").asDouble() + " s e câmera tremendo");
        } else if (tem(t, "calm|lent|tranquil|suave|relax")) {
            camera.put("corte_s", 2.8);
            gags.set("tremor", json.createObjectNode().put("ativo", false).put("intensidade", 0.0).put("velocidade", 3.0));
            notas.add("Ritmo calmo: corte a cada 2,8 s, câmera firme");
        }
        if (tem(t, "zoom")) { camera.put("zoom_lento", 0.08); notas.add("Zoom lento mais marcado"); }
        if (!camera.isEmpty()) s.set("camera", camera);
        // reações
        ArrayNode reacoes = json.createArrayNode();
        REACOES.forEach((r, rx) -> { if (tem(t, rx)) reacoes.add(r); });
        if (!reacoes.isEmpty()) {
            gags.set("reacoes", reacoes);
            notas.add("Reações: " + String.join(", ", json.convertValue(reacoes, String[].class)));
        }
        if (!gags.isEmpty()) s.set("gags", gags);
        if (tem(t, "termin\\w* comemor|final comemor|fecha comemor")) { s.put("final", "comemorar"); notas.add("Final comemorando"); }
        else if (tem(t, "olha\\w* pra camera|olha\\w* para a camera|joinha")) { s.put("final", "olhar_camera"); notas.add("Final olhando para a câmera"); }
        // cenário e figurino
        for (JsonNode c : presets.cenarios(motor)) {
            String nome = c.asText();
            if (tem(t, nome.replace("escritorio", "escritorio|home office").replace("fachada", "fachada|casa por fora|telhado"))) {
                s.put("cenario", nome); notas.add("Cenário: " + nome); break;
            }
        }
        for (var f : List.of(List.of("pijama", "pijama"), List.of("social", "social|terno|camisa social"),
                             List.of("moletom", "moletom|blusa de frio"), List.of("camiseta_bermuda", "bermuda|camiseta"))) {
            if (tem(t, f.get(1))) { s.put("figurino", f.get(0)); notas.add("Figurino: " + f.get(0).replace('_', ' ')); break; }
        }
        // produto
        if (tem(t, "produto (bem )?grande|produto em destaque|mostra\\w* bastante|mais tempo (o|no) produto")) {
            s.set("produto", json.createObjectNode().put("baixa_apos_s", 3.0).put("ocupacao_close", 0.48));
            notas.add("Produto mais tempo em close");
        }
        // legendas
        ObjectNode leg = json.createObjectNode();
        if (tem(t, "legenda\\w* (no |em )?(topo|cima|alto)")) leg.put("posicao", "topo");
        else if (tem(t, "legenda\\w* (no |em )?(meio|centro)")) leg.put("posicao", "meio");
        else if (tem(t, "legenda\\w* (em )?(baixo|embaixo|rodape)")) leg.put("posicao", "baixo");
        if (tem(t, "uma palavra|palavra por palavra")) leg.put("palavras_por_bloco", 1);
        if (tem(t, "palavra.?chave|destaque|caixa")) leg.put("caixa_palavra_chave", true);
        String corDestaque = null;
        for (var e : CORES.entrySet()) if (tem(t, e.getKey())) { corDestaque = e.getValue(); break; }
        if (corDestaque != null) {
            leg.put("cor_destaque", corDestaque);
            s.set("visual", json.createObjectNode().set("paleta", json.createObjectNode()
                .put("fundo", "#f3ead8").put("primaria", corDestaque).put("destaque", corDestaque).put("contorno", "#2b2622")));
            notas.add("Cor de destaque " + corDestaque);
        }
        if (!leg.isEmpty()) {
            s.set("legendas", leg);
            if (leg.has("posicao")) notas.add("Legenda " + (leg.get("posicao").asText().equals("topo") ? "no topo" : leg.get("posicao").asText().equals("meio") ? "no meio" : "embaixo"));
        }
        // voz
        ObjectNode narr = json.createObjectNode();
        if (tem(t, "voz feminin|narradora|voz de mulher|mulher narr")) { narr.put("voz", "pf_dora"); notas.add("Voz feminina (Dora)"); }
        else if (tem(t, "voz grave|voz masculin|narrador homem")) { narr.put("voz", "pm_alex"); notas.add("Voz masculina (Alex)"); }
        if (tem(t, "fala rapid|narr\\w* rapid|acelerad")) { narr.put("velocidade", 1.15); notas.add("Narração mais rápida"); }
        else if (tem(t, "fala devagar|narr\\w* lent|pausad")) { narr.put("velocidade", 0.9); notas.add("Narração mais pausada"); }
        if (!narr.isEmpty()) s.set("narracao", narr);
        // gráficos por motor
        if (motor.equals("lowpoly_quiz") || tem(t, "quiz|pergunta")) {
            if (motor.equals("lowpoly_quiz")) {
                int seg = tem(t, "10 segundos|dez segundos") ? 10 : tem(t, "3 segundos|tres segundos") ? 3 : 5;
                s.set("graficos", json.createObjectNode().set("quiz", json.createObjectNode().put("ativo", true).put("contagem_s", seg)));
                notas.add("Quiz com contagem de " + seg + " s");
            }
        }
        // cena sob medida
        if (tem(t, "sob medida|personaliz|claude|do zero|exclusiv")) {
            s.put("claude", "sempre");
            String inst = descricao.strip();
            s.put("instrucoes_claude", inst.length() > 1500 ? inst.substring(0, 1500) : inst);
            notas.add("Cena sob medida: o Claude escreve a cena (2 créditos), com a sua descrição como pedido");
        }
        if (notas.size() == 1) notas.add("Não achei mais detalhes; o resto segue o padrão do estilo. Ajuste no editor");
        // garantia: o que sair daqui é válido (o que não valer é removido, com nota)
        var erros = presets.validar(s);
        for (String e : erros) {
            String campo = e.split(":")[0].split("[.\\[]")[0];
            if (!campo.equals("motor")) { s.remove(campo); notas.add("Descartei " + campo + " (" + e + ")"); }
        }
        return new Resultado(s, notas);
    }
}
