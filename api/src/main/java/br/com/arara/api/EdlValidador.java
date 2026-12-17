package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.*;
import java.util.regex.Pattern;

/** Espelho em Java do validador de EDL do worker (esteira/edl.py): a API recusa antes de enfileirar. Nada aqui vira filtro de ffmpeg. */
final class EdlValidador {
    private EdlValidador() {}
    static final int MAX_ITENS = 200;
    private static final Pattern ID = Pattern.compile("^[A-Za-z0-9_-]{1,40}$");
    private static final Pattern FAIXA = Pattern.compile("^[a-z0-9][a-z0-9_-]{0,59}$");
    private static final Set<String> EFEITOS = Set.of("impacto", "ploc", "bonk", "boing", "whoosh");
    private static final Set<String> POS = Set.of("topo", "centro", "base");
    private static final Map<String, Integer> LIMITE = Map.of("zoom", 30, "tremida", 20, "flash", 30, "sfx", 60, "texto", 20, "corte", 40, "velocidade", 20, "legenda_texto", 120);
    private static final Set<String> TIPOS = Set.of("corte", "velocidade", "zoom", "tremida", "flash", "musica", "sfx", "texto", "legenda_estilo", "legenda_texto");

    static List<String> validar(JsonNode edl, double duracao) {
        var p = new ArrayList<String>();
        if (edl == null || !edl.isObject() || edl.path("versao").asInt(0) != 1 || !edl.path("itens").isArray()) {
            return List.of("EDL precisa ser {versao: 1, itens: [...]}");
        }
        var itens = edl.get("itens");
        if (itens.size() > MAX_ITENS) return List.of("no máximo " + MAX_ITENS + " itens");
        var ids = new HashSet<String>();
        var cont = new HashMap<String, Integer>();
        var cortes = new ArrayList<double[]>();
        int musicas = 0, estilos = 0;
        var blocos = new HashSet<Integer>();
        double removido = 0;
        for (JsonNode it : itens) {
            if (!it.isObject()) { p.add("item não é objeto"); continue; }
            String id = it.path("id").asText(""), tipo = it.path("tipo").asText("");
            if (!ID.matcher(id).matches()) { p.add("id inválido"); continue; }
            if (!ids.add(id)) { p.add("id repetido: " + id); continue; }
            if (!TIPOS.contains(tipo)) { p.add(id + ": tipo desconhecido"); continue; }
            cont.merge(tipo, 1, Integer::sum);
            switch (tipo) {
                case "corte" -> { var iv = intervalo(it, id, duracao, 0.2, p); if (iv != null) { cortes.add(iv); removido += iv[1] - iv[0]; } }
                case "velocidade" -> { intervalo(it, id, duracao, 0.3, p); num(it, "fator", 0.5, 2.0, id, p, true); }
                case "zoom" -> { intervalo(it, id, duracao, 0.3, p); num(it, "intensidade", 1.05, 1.8, id, p, true); }
                case "tremida" -> {
                    var iv = intervalo(it, id, duracao, 0.1, p);
                    if (iv != null && iv[1] - iv[0] > 5) p.add(id + ": tremida no máximo 5 s");
                    num(it, "forca", 1, 10, id, p, true);
                }
                case "flash" -> { num(it, "em", 0, duracao, id, p, true); num(it, "dur", 0.04, 0.5, id, p, false); }
                case "sfx" -> {
                    num(it, "em", 0, duracao, id, p, true); num(it, "ganho_db", -30, 6, id, p, false);
                    if (!EFEITOS.contains(it.path("efeito").asText(""))) p.add(id + ": efeito desconhecido");
                }
                case "musica" -> {
                    musicas++;
                    if (!FAIXA.matcher(it.path("faixa").asText("")).matches()) p.add(id + ": faixa inválida");
                    num(it, "inicio", 0, duracao, id, p, false); num(it, "ganho_db", -40, 0, id, p, false);
                    if (it.hasNonNull("fim")) num(it, "fim", 0, duracao, id, p, true);
                    if (it.has("ducking") && !it.get("ducking").isBoolean()) p.add(id + ": ducking precisa ser verdadeiro ou falso");
                }
                case "texto" -> {
                    intervalo(it, id, duracao, 0.3, p);
                    String t = it.path("texto").asText("");
                    if (!it.path("texto").isTextual() || t.strip().isEmpty() || t.strip().length() > 60 || t.chars().anyMatch(Character::isISOControl)) p.add(id + ": texto de 1 a 60 caracteres imprimíveis");
                    if (it.has("pos") && !POS.contains(it.path("pos").asText(""))) p.add(id + ": posição desconhecida");
                    num(it, "tamanho", 30, 140, id, p, false);
                }
                case "legenda_estilo" -> { estilos++; if (!it.path("ligada").isBoolean()) p.add(id + ": 'ligada' precisa ser verdadeiro ou falso"); }
                case "legenda_texto" -> {
                    JsonNode b = it.path("bloco");
                    if (!b.isInt() || b.asInt() < 0 || b.asInt() >= 400) p.add(id + ": 'bloco' precisa ser um inteiro de 0 a 399");
                    else if (!blocos.add(b.asInt())) p.add(id + ": o bloco " + b.asInt() + " já tem texto trocado");
                    String t = it.path("texto").asText("");
                    if (!it.path("texto").isTextual() || t.strip().isEmpty() || t.strip().length() > 120 || t.chars().anyMatch(Character::isISOControl) || t.contains("{") || t.contains("}") || t.contains("\\"))
                        p.add(id + ": texto de 1 a 120 caracteres imprimíveis, sem chaves nem barra invertida");
                }
                default -> { }
            }
        }
        LIMITE.forEach((t, m) -> { if (cont.getOrDefault(t, 0) > m) p.add("no máximo " + m + " itens do tipo " + t); });
        if (musicas > 1) p.add("só uma música por vídeo");
        if (estilos > 1) p.add("só um item legenda_estilo");
        cortes.sort(Comparator.comparingDouble(a -> a[0]));
        for (int i = 1; i < cortes.size(); i++) if (cortes.get(i)[0] < cortes.get(i - 1)[1] - 1e-6) p.add("cortes se sobrepõem");
        if (duracao > 0 && removido > 0.6 * duracao) p.add("os cortes removem mais de 60% do vídeo");
        if (duracao > 0 && duracao - removido < 5) p.add("o vídeo editado precisa ter pelo menos 5 s");
        return p;
    }

    private static Double num(JsonNode it, String campo, double ini, double fim, String id, List<String> p, boolean obrig) {
        JsonNode v = it.get(campo);
        if (v == null || v.isNull()) { if (obrig) p.add(id + ": falta '" + campo + "'"); return null; }
        if (!v.isNumber()) { p.add(id + ": '" + campo + "' precisa ser número"); return null; }
        double d = v.asDouble();
        if (Double.isNaN(d) || d < ini || d > fim) { p.add(id + ": '" + campo + "' fora de " + ini + ".." + fim); return null; }
        return d;
    }

    private static double[] intervalo(JsonNode it, String id, double dur, double minimo, List<String> p) {
        Double a = num(it, "de", 0, dur, id, p, true), b = num(it, "ate", 0, dur, id, p, true);
        if (a == null || b == null) return null;
        if (b - a < minimo) { p.add(id + ": intervalo menor que " + minimo + "s"); return null; }
        return new double[]{a, b};
    }
}
