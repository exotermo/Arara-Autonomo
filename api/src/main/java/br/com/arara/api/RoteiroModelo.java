package br.com.arara.api;

import java.text.Normalizer;
import java.util.*;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Roteiro escrito no modelo (Vídeo sobre…, Atores, Voz, Cenário, Problema, Cena N). Leitor tolerante: ignora maiúsculas e
 * acentos nos rótulos, aceita texto que continua na linha de baixo e devolve o que faltou. Não consulta nada: casar os
 * nomes com o elenco é com {@link Elenco}.
 */
final class RoteiroModelo {
    static final int MAX_TEXTO = 4000, MAX_ATORES = 6, MAX_CENAS = 12;
    static final String MODELO = """
        Vídeo sobre <assunto>

        Atores: <nome do ator> (<papel>); <outro ator> (<papel>)
        Voz: <ator>: <dublador>; <outro ator>: <dublador>
        Cenário: <onde se passa>
        Problema: <a dor que o produto resolve>

        Cena 1: <o que acontece: cenário, câmera, ações e falas>
        Cena 2: <próxima cena>""";

    record AtorRef(String nome, String papel) {}
    record Cena(int numero, String texto) {}
    record Modelo(String titulo, List<AtorRef> atores, Map<String, String> vozes, String cenario, String problema, String produto, List<Cena> cenas) {}
    record Resultado(Modelo modelo, List<String> erros) {}

    private static final Pattern ROTULO = Pattern.compile("^(atores?|voz|vozes|dublador|dubladores|cenario|problema|produto|video|tema)\\s*:\\s*(.*)$");
    private static final Pattern CENA = Pattern.compile("^cena\\s+(\\d{1,2})\\s*[:.\\-]?\\s*(.*)$");

    static String normalizar(String s) {
        if (s == null) return "";
        String n = Normalizer.normalize(s, Normalizer.Form.NFD).replaceAll("\\p{M}", "").toLowerCase(Locale.ROOT);
        return n.replaceAll("[^a-z0-9 ]+", " ").replaceAll("\\s+", " ").strip();
    }

    static Resultado ler(String texto) {
        var erros = new ArrayList<String>();
        if (texto == null || texto.isBlank()) return new Resultado(null, List.of("O roteiro veio vazio."));
        if (texto.length() > MAX_TEXTO) return new Resultado(null, List.of("O roteiro passou de " + MAX_TEXTO + " caracteres. Resuma as cenas."));
        String titulo = "", atores = "", voz = "", cenario = "", problema = "", produto = "";
        var cenas = new TreeMap<Integer, StringBuilder>();
        String atual = null; int cenaAtual = -1;
        for (String bruta : texto.split("\\R")) {
            String linha = bruta.strip();
            if (linha.isEmpty()) continue;
            String norm = normalizar(linha.length() > 40 ? linha.substring(0, 40) : linha);
            Matcher mc = CENA.matcher(norm);
            if (mc.matches()) {
                cenaAtual = Integer.parseInt(mc.group(1)); atual = "cena";
                int dois = linha.indexOf(':');
                String resto = dois >= 0 && dois < 12 ? linha.substring(dois + 1).strip() : linha.replaceFirst("(?i)^cena\\s+\\d+\\s*[.\\-]?\\s*", "").strip();
                cenas.computeIfAbsent(cenaAtual, k -> new StringBuilder()).append(resto);
                continue;
            }
            int dp = linha.indexOf(':');
            Matcher mr = dp > 0 && dp <= 14 ? ROTULO.matcher(normalizar(linha.substring(0, dp)) + ": x") : null;
            if (mr != null && mr.matches()) {
                String valor = linha.substring(dp + 1).strip();
                atual = mr.group(1);
                switch (atual) {
                    case "ator", "atores" -> atores = valor;
                    case "voz", "vozes", "dublador", "dubladores" -> voz = valor;
                    case "cenario" -> cenario = valor;
                    case "problema" -> problema = valor;
                    case "produto" -> produto = valor;
                    default -> titulo = valor;     // "Vídeo: …" / "Tema: …"
                }
                continue;
            }
            if (atual == null) { titulo = linha; atual = "titulo"; continue; }
            switch (atual) {   // continuação do campo anterior
                case "ator", "atores" -> atores += "; " + linha;
                case "voz", "vozes", "dublador", "dubladores" -> voz += "; " + linha;
                case "cenario" -> cenario += " " + linha;
                case "problema" -> problema += " " + linha;
                case "produto" -> produto += " " + linha;
                case "cena" -> cenas.get(cenaAtual).append(' ').append(linha);
                case "titulo", "video", "tema" -> titulo += " " + linha;
                default -> { }
            }
        }
        var listaAtores = new ArrayList<AtorRef>();
        for (String item : partir(atores)) {
            int p = item.indexOf('(');
            String nome = (p >= 0 ? item.substring(0, p) : item).strip();
            String papel = p >= 0 ? item.substring(p + 1).replaceAll("\\).*$", "").strip() : "";
            if (!nome.isEmpty() && listaAtores.size() < MAX_ATORES && listaAtores.stream().noneMatch(a -> normalizar(a.nome()).equals(normalizar(nome))))
                listaAtores.add(new AtorRef(cortar(nome, 60), cortar(papel, 60)));
        }
        var vozes = new LinkedHashMap<String, String>();
        for (String item : partir(voz)) {
            int p = indiceSeparador(item);
            if (p > 0) vozes.put(normalizar(item.substring(0, p)), item.substring(p + 1).strip());
            else if (!item.isBlank()) vozes.put("*", item.strip());
        }
        var listaCenas = new ArrayList<Cena>();
        for (var e : cenas.entrySet()) if (listaCenas.size() < MAX_CENAS && !e.getValue().toString().isBlank()) listaCenas.add(new Cena(e.getKey(), cortar(e.getValue().toString().strip(), 1200)));
        titulo = titulo.strip();
        if (titulo.isEmpty()) erros.add("Falta o assunto do vídeo (a primeira linha: Vídeo sobre …).");
        if (listaAtores.isEmpty()) erros.add("Falta a linha Atores: com pelo menos um ator.");
        if (listaCenas.isEmpty()) erros.add("Falta pelo menos uma cena (Cena 1: …).");
        return new Resultado(new Modelo(cortar(titulo, 300), listaAtores, vozes, cortar(cenario.strip(), 200), cortar(problema.strip(), 500), cortar(produto.strip(), 120), listaCenas), erros);
    }

    /** Separa por ';' ou por vírgula fora de parênteses. */
    private static List<String> partir(String s) {
        var out = new ArrayList<String>();
        int nivel = 0; var atual = new StringBuilder();
        for (char c : s.toCharArray()) {
            if (c == '(') nivel++;
            if (c == ')' && nivel > 0) nivel--;
            if ((c == ';' || (c == ',' && nivel == 0))) { if (!atual.toString().isBlank()) out.add(atual.toString().strip()); atual.setLength(0); }
            else atual.append(c);
        }
        if (!atual.toString().isBlank()) out.add(atual.toString().strip());
        return out;
    }

    private static int indiceSeparador(String s) {
        int a = s.indexOf(':'), b = s.indexOf('=');
        return a < 0 ? b : b < 0 ? a : Math.min(a, b);
    }

    private static String cortar(String s, int n) { return s.length() <= n ? s : s.substring(0, n - 1).strip() + "…"; }
}
