package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

import java.util.*;

/**
 * Roteiro em modelo, catálogos e criação de ator pelo WhatsApp (marco 120). Cada método devolve o texto da resposta.
 * O menu do CRIAR ATOR guarda o passo em conversa_whatsapp (30 minutos) e recebe as respostas como texto livre do operador.
 */
@Component
class ElencoWhatsapp {
    private static final int LIMITE = 1450;   // o alerta do Pombo corta em 1500
    private static final List<String> PASSOS = List.of("nome", "descricao", "aparencia", "personalidade", "voz", "tipo");
    private final JdbcTemplate db;
    private final ObjectMapper json;
    private final Elenco elenco;

    ElencoWhatsapp(JdbcTemplate db, ObjectMapper json, Elenco elenco) { this.db = db; this.json = json; this.elenco = elenco; }

    static String cortar(String s) { return s.length() <= LIMITE ? s : s.substring(0, LIMITE - 1) + "…"; }

    /** ROTEIRO sozinho devolve o modelo; com texto, lê, mostra o que entendeu e, sem bloqueio, abre o projeto. */
    String roteiro(UUID user, String texto) {
        if (texto == null || texto.isBlank())
            return "Copie o modelo, preencha e mande de volta com ROTEIRO na primeira linha:\n\n" + RoteiroModelo.MODELO
                + "\n\nAtores e vozes: BUSCAR ATORES, BUSCAR DUBLADORES, BUSCAR CENARIOS, BUSCAR ESTILOS. Ator novo: CRIAR ATOR.";
        String corpo = texto.strip().replaceFirst("(?is)^roteiro\\s*[:\\-]?\\s*", "");
        Map<String, Object> r;
        // ROTEIRO <código do projeto> + texto: troca as falas de um projeto que já existe
        var troca = java.util.regex.Pattern.compile("(?s)^([0-9a-fA-F]{8}(?:-[0-9a-fA-F-]{27})?)\\s*\\R(.+)$").matcher(corpo);
        boolean reenvio = troca.matches();
        try { r = reenvio ? elenco.reenviar(user, troca.group(1), troca.group(2)) : elenco.salvar(user, corpo, true); }
        catch (ResponseStatusException e) { return (reenvio ? "Não consegui trocar o roteiro: " : "Não consegui abrir o projeto agora: ") + e.getReason(); }
        var sb = new StringBuilder();
        @SuppressWarnings("unchecked") var m = (RoteiroModelo.Modelo) r.get("modelo");
        sb.append("📝 *Roteiro lido*").append(m == null ? "" : ": " + m.titulo()).append('\n');
        @SuppressWarnings("unchecked") var atores = (List<Map<String, Object>>) r.getOrDefault("atores", List.of());
        for (var a : atores) {
            sb.append("• ").append(a.get("nome")).append(a.get("papel") == null || a.get("papel").toString().isBlank() ? "" : " (" + a.get("papel") + ")");
            if (Boolean.TRUE.equals(a.get("encontrado"))) sb.append(" — ").append(a.get("tipo")).append(", ").append("PRONTO".equals(a.get("status")) ? "pronto" : "em criação")
                .append(a.get("voz") == null ? ", sem voz" : ", voz " + a.get("voz")).append('\n');
            else sb.append(" — ❌ não existe\n");
        }
        @SuppressWarnings("unchecked") var cen = (Map<String, Object>) r.get("cenario");
        if (cen != null && !"NAO_INFORMADO".equals(cen.get("tipo")))
            sb.append("🏠 Cenário: ").append(cen.get("texto")).append("SOB_MEDIDA".equals(cen.get("tipo")) ? " (sob medida)" : " → " + cen.get("nome")).append('\n');
        @SuppressWarnings("unchecked") var estilo = (Map<String, Object>) r.get("estilo");
        if (estilo != null) sb.append("🎨 Estilo: ").append(estilo.get("titulo")).append('\n');
        if (m != null) sb.append("🎬 Cenas: ").append(m.cenas().size()).append('\n');
        @SuppressWarnings("unchecked") var bloqueios = (List<String>) r.get("bloqueios");
        @SuppressWarnings("unchecked") var avisos = (List<String>) r.getOrDefault("avisos", List.of());
        if (!bloqueios.isEmpty()) {
            sb.append("\n⛔ *Falta resolver:*\n");
            for (var b : bloqueios) sb.append("• ").append(b).append('\n');
            sb.append("\nCorrija e mande o roteiro de novo.");
        } else {
            if (!avisos.isEmpty()) { sb.append("\nAtenção:\n"); for (var a : avisos) sb.append("• ").append(a).append('\n'); }
            if (reenvio) sb.append("\n✅ Roteiro trocado no mesmo projeto. A aprovação anterior foi cancelada; você vai receber o roteiro novo para aprovar.");
            else sb.append("\n✅ Projeto criado (código ").append(String.valueOf(r.get("projetoId")), 0, 8).append("). Você vai receber o pedido de aprovação do tema logo em seguida. Nada é gasto até você escolher o estilo do vídeo.");
        }
        return cortar(sb.toString().strip());
    }

    String buscar(UUID user, String arg) {
        String k = RoteiroModelo.normalizar(arg);
        var dub = new HashMap<String, String>();
        for (var d : elenco.dubladores(user)) dub.put((String) d.get("slug"), (String) d.get("nome"));
        if (k.startsWith("ator")) {
            var sb = new StringBuilder("🎭 *Atores*\n");
            for (var a : elenco.atores(user)) {
                sb.append("• ").append(a.get("nome")).append(" — ").append(a.get("tipo")).append(", ");
                if ("PRONTO".equals(a.get("status"))) sb.append("pronto");
                else { String et = (String) a.get("etapaAtual"); String rotulo = ""; 
                    for (var e : Elenco.ETAPAS.get((String) a.get("tipo"))) if (e.codigo().equals(et)) rotulo = e.rotulo();
                    sb.append("em criação (falta: ").append(rotulo).append(")"); }
                sb.append(a.get("voz") == null ? ", sem voz" : ", voz " + dub.getOrDefault((String) a.get("voz"), (String) a.get("voz"))).append('\n');
            }
            sb.append("\nUse o nome do ator no roteiro. Ator novo: CRIAR ATOR (3D, 2.5D, 2D ou IA).");
            return cortar(sb.toString());
        }
        if (k.startsWith("dublador") || k.startsWith("voz")) {
            var sb = new StringBuilder("🎙️ *Dubladores*\n");
            for (var d : elenco.dubladores(user))
                sb.append("• ").append(d.get("nome")).append(" — ").append(d.get("descricao")).append("PRONTO".equals(d.get("status")) ? "" : " (em criação)").append('\n');
            sb.append("\nVoz a partir de um mp3: peça pelo painel (Acervo → Vozes), e só com autorização de quem fala. Por aqui, ainda não recebo áudio.");
            return cortar(sb.toString());
        }
        if (k.startsWith("cenario")) {
            var sb = new StringBuilder("🏠 *Cenários*\n");
            for (var c : elenco.cenarios(user))
                sb.append("• ").append(c.get("nome")).append(" — ").append(c.get("descricao")).append("PRONTO".equals(c.get("status")) ? "" : " (em montagem)").append('\n');
            sb.append("\nCenário fora da lista? Escreva no roteiro: ele é montado sob medida e a cena espera a montagem.");
            return cortar(sb.toString());
        }
        if (k.startsWith("estilo")) {
            var sb = new StringBuilder("🎨 *Estilos de animação*\n");
            for (var p : elenco.estilos(user)) {
                String motor = (String) p.get("motor");
                String tipo = switch (motor) {
                    case "3d_cartoon", "3d_explicativo", "lowpoly_quiz" -> "3D (Protagonista)";
                    case "2d_papel" -> "2D papel recortado";
                    case "25d_camadas" -> "2.5D (atores em camadas)";
                    default -> motor;
                };
                sb.append("• ").append(p.get("titulo")).append(" — ").append(tipo).append('\n');
            }
            sb.append("\nNo roteiro: linha \"Estilo: <nome>\". Num projeto que já existe: ESTILO <código do projeto> <nome do estilo>.");
            return cortar(sb.toString());
        }
        return "Use BUSCAR ATORES, BUSCAR DUBLADORES, BUSCAR CENARIOS ou BUSCAR ESTILOS.";
    }

    // ---------- CRIAR ATOR (menu em passos) ----------

    String criarAtor(UUID user, String arg) {
        String nome = arg == null ? "" : arg.strip().replaceFirst("(?i)^ator\\b\\s*", "");
        if (!arg.strip().toLowerCase(Locale.ROOT).startsWith("ator")) return "Para criar um ator mande CRIAR ATOR (ou CRIAR ATOR Nome). Para um vídeo: ROTEIRO ou VIDEO produto | ideia.";
        var dados = json.createObjectNode();
        String passo = "nome";
        if (!nome.isBlank()) { dados.put("nome", nome.length() > 60 ? nome.substring(0, 60) : nome); passo = "descricao"; }
        db.update("""
            INSERT INTO conversa_whatsapp(user_id,fluxo,passo,dados) VALUES(?,'CRIAR_ATOR',?,?::jsonb)
            ON CONFLICT (user_id) DO UPDATE SET fluxo='CRIAR_ATOR',passo=EXCLUDED.passo,dados=EXCLUDED.dados,atualizada_em=now()""", user, passo, dados.toString());
        return "🎭 *Novo ator* (CANCELAR sai a qualquer momento)\n" + pergunta(user, passo, dados);
    }

    /** Resposta de texto livre durante o menu. Devolve a próxima pergunta ou o resultado; null se não há menu aberto. */
    String conversa(UUID user, String texto) {
        var linha = db.queryForList("SELECT passo,dados::text AS dados FROM conversa_whatsapp WHERE user_id=? AND fluxo='CRIAR_ATOR' AND atualizada_em>now()-interval '30 minutes'", user);
        if (linha.isEmpty()) return null;
        String resp = texto.strip();
        if (resp.equalsIgnoreCase("CANCELAR")) { db.update("DELETE FROM conversa_whatsapp WHERE user_id=?", user); return "Certo, cancelei o novo ator."; }
        try {
            String passo = (String) linha.getFirst().get("passo");
            var dados = (ObjectNode) json.readTree((String) linha.getFirst().get("dados"));
            boolean pular = resp.equalsIgnoreCase("PULAR");
            String erro = null;
            switch (passo) {
                case "nome" -> { if (resp.length() < 2 || resp.length() > 60) erro = "O nome precisa ter de 2 a 60 letras."; else dados.put("nome", resp); }
                case "descricao", "aparencia", "personalidade" -> { if (!pular) dados.put(passo, resp.length() > 600 ? resp.substring(0, 600) : resp); }
                case "voz" -> {
                    if (!pular) {
                        String slug = vozPorNumeroOuNome(user, resp);
                        if (slug == null) erro = "Não achei essa voz. Responda o número da lista ou o nome (ou PULAR)."; else dados.put("voz", slug);
                    }
                }
                case "tipo" -> {
                    String t = tipoPorResposta(resp);
                    if (t == null) erro = "Responda 1, 2, 3 ou 4."; else dados.put("tipo", t);
                }
                default -> erro = "Passo desconhecido. Mande CANCELAR e comece de novo.";
            }
            if (erro != null) return erro + "\n" + pergunta(user, passo, dados);
            int i = PASSOS.indexOf(passo);
            if (i == PASSOS.size() - 1) {
                db.update("DELETE FROM conversa_whatsapp WHERE user_id=?", user);
                try {
                    elenco.criarAtor(user, dados.path("nome").asText(), dados.path("descricao").asText(null), dados.path("aparencia").asText(null),
                        dados.path("personalidade").asText(null), dados.path("tipo").asText(), dados.path("voz").asText(null), "WHATSAPP");
                } catch (ResponseStatusException e) { return "Não consegui criar o ator: " + e.getReason(); }
                return resumoCriacao(user, dados);
            }
            String proximo = PASSOS.get(i + 1);
            db.update("UPDATE conversa_whatsapp SET passo=?,dados=?::jsonb,atualizada_em=now() WHERE user_id=?", proximo, dados.toString(), user);
            return pergunta(user, proximo, dados);
        } catch (com.fasterxml.jackson.core.JsonProcessingException e) {
            db.update("DELETE FROM conversa_whatsapp WHERE user_id=?", user);
            return "Perdi o fio do menu. Mande CRIAR ATOR para recomeçar.";
        }
    }

    private String pergunta(UUID user, String passo, ObjectNode dados) {
        return switch (passo) {
            case "nome" -> "Qual o *nome* do ator?";
            case "descricao" -> "Descreva " + dados.path("nome").asText("o ator") + " em uma frase: quem é e o que faz. (PULAR deixa em branco)";
            case "aparencia" -> "Como ele é por fora? Cor, roupa, traços marcantes. (PULAR)";
            case "personalidade" -> "Como ele é por dentro? Jeito de falar e de agir. (PULAR)";
            case "voz" -> {
                var sb = new StringBuilder("Qual *voz*? Responda o número ou o nome (PULAR escolhe depois):\n");
                int n = 1;
                for (var d : elenco.dubladores(user)) if ("PRONTO".equals(d.get("status"))) sb.append(n++).append(" - ").append(d.get("nome")).append(": ").append(d.get("descricao")).append('\n');
                yield cortar(sb.toString().strip());
            }
            default -> "Como ele será feito?\n1 - 3D (boneco no Blender, como o protagonista)\n2 - 2.5D (camadas recortadas com profundidade)\n3 - 2D (desenho animado)\n4 - IA (criado do zero por inteligência artificial)";
        };
    }

    private String vozPorNumeroOuNome(UUID user, String resp) {
        if (resp.matches("\\d{1,2}")) {
            int n = Integer.parseInt(resp), i = 1;
            for (var d : elenco.dubladores(user)) if ("PRONTO".equals(d.get("status"))) { if (i == n) return (String) d.get("slug"); i++; }
            return null;
        }
        return elenco.achaVoz(user, resp);
    }

    private static String tipoPorResposta(String r) {
        String k = RoteiroModelo.normalizar(r);
        return switch (k) { case "1", "3d" -> "3D"; case "2", "2 5d", "25d" -> "2.5D"; case "3", "2d" -> "2D"; case "4", "ia", "i a" -> "IA"; default -> null; };
    }

    private String resumoCriacao(UUID user, ObjectNode dados) {
        String tipo = dados.path("tipo").asText();
        var sb = new StringBuilder("✅ Ator *").append(dados.path("nome").asText()).append("* cadastrado (").append(Elenco.TIPOS.get(tipo)).append(").\nEtapas:\n");
        boolean temVoz = dados.hasNonNull("voz");
        for (var e : Elenco.ETAPAS.get(tipo)) {
            boolean feita = e.codigo().equals("FICHA") || (e.codigo().equals("VOZ") && temVoz);
            sb.append(feita ? "✔ " : "⏳ ").append(e.rotulo()).append(" — ").append(e.quem()).append('\n');
        }
        sb.append("\nEle já pode entrar em roteiros pelo nome, mas o vídeo só entra em produção quando todas as etapas terminarem. Acompanhe no painel (Acervo → Atores).");
        return cortar(sb.toString());
    }

    /** ESTILO <código do projeto> <nome do estilo>: troca o estilo de animação de um projeto que já existe. */
    String estilo(UUID user, String arg) {
        var m = java.util.regex.Pattern.compile("(?s)^\\s*([0-9a-fA-F]{8}(?:-[0-9a-fA-F-]{27})?)\\s+(.{2,60})$").matcher(arg == null ? "" : arg);
        if (!m.matches()) return "Use: ESTILO <código do projeto> <nome do estilo> (ex.: ESTILO 46ee7105 Ator 2.5D). BUSCAR ESTILOS mostra os nomes.";
        try {
            var r = elenco.trocarEstilo(user, m.group(1), m.group(2).strip());
            @SuppressWarnings("unchecked") var e = (Map<String, Object>) r.get("estilo");
            return "🎨 Estilo do projeto " + r.get("projetoId").toString().substring(0, 8) + ": " + e.get("titulo") + "."
                + (Boolean.TRUE.equals(r.get("regenerou")) ? "\nAs aprovações pendentes foram canceladas; você vai receber o roteiro novo para aprovar." : "\nO próximo pedido já sai nesse estilo.");
        } catch (ResponseStatusException ex) { return "Não consegui trocar o estilo: " + ex.getReason(); }
    }
}
