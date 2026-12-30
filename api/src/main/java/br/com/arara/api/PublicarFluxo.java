package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Size;
import java.text.Normalizer;
import java.util.*;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

/**
 * Publicação pelo WhatsApp, sempre por código do projeto + plataforma:
 * PUBLICAR (abre o pedido de aprovação da rede), EVITAR (cancela o pedido daquela rede) e CORRIGIR (refaz a thumb ou a
 * descrição daquela rede e volta a pedir a aprovação). Nada aqui publica: quem publica continua sendo o APROVAR do dono.
 * A correção é feita fora da API (worker do kit: Lumi para o texto, Codex para a thumb) e entra pelas rotas de serviço.
 */
@RestController
@RequestMapping("/api/v1")
class PublicarFluxo {
    private static final Map<String, String> APELIDO = new LinkedHashMap<>();
    static {
        for (String a : List.of("shorts", "youtube", "yt", "youtubeshorts")) APELIDO.put(a, "YOUTUBE_SHORTS");
        for (String a : List.of("reels", "instagram", "ig", "instagramreels", "insta")) APELIDO.put(a, "IG_REELS");
        for (String a : List.of("story", "stories", "storie")) APELIDO.put(a, "IG_STORY");
        for (String a : List.of("facebook", "fb", "facebookreels")) APELIDO.put(a, "FACEBOOK_REELS");
        APELIDO.put("tiktok", "TIKTOK");
        APELIDO.put("kwai", "KWAI");
    }
    /** Nome curto de cada destino, o que aparece nos avisos e vale nos comandos. */
    static final Map<String, String> CURTO = Map.of("YOUTUBE_SHORTS", "shorts", "YOUTUBE", "youtube", "IG_REELS", "reels", "IG_STORY", "story",
        "FACEBOOK_REELS", "facebook", "TIKTOK", "tiktok", "KWAI", "kwai");
    private static final int MAX_CORRECOES = 5;

    private final JdbcTemplate db;
    private final ObjectMapper json;
    private final PostagemController postagem;
    private final PublicationController publicacoes;
    private final TransactionTemplate savepoint;
    private final Acesso acesso;
    private final String publicUrl;

    PublicarFluxo(JdbcTemplate db, ObjectMapper json, PostagemController postagem, PublicationController publicacoes, PlatformTransactionManager tx, Acesso acesso,
                  @org.springframework.beans.factory.annotation.Value("${ARARA_PUBLIC_URL:}") String publicUrl) {
        this.publicUrl = publicUrl == null ? "" : publicUrl.strip().replaceAll("/+$", "");
        this.acesso = acesso; this.db = db; this.json = json; this.postagem = postagem; this.publicacoes = publicacoes;
        this.savepoint = new TransactionTemplate(tx);
        this.savepoint.setPropagationBehavior(TransactionDefinition.PROPAGATION_NESTED);
    }

    // ---------- comuns ----------

    /** "Instagram", "TikTok", "shorts"… → código do destino; null se não for uma plataforma conhecida. */
    static String plataforma(String palavra) {
        if (palavra == null) return null;
        String p = Normalizer.normalize(palavra, Normalizer.Form.NFD).replaceAll("\\p{M}", "").toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]", "");
        return APELIDO.get(p);
    }

    private UUID projeto(UUID user, String ref) {
        String r = ref == null ? "" : ref.strip().toLowerCase(Locale.ROOT);
        if (!r.matches("[0-9a-f]{8}(-[0-9a-f-]{27})?")) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Código do projeto inválido (são 8 letras/números, como 46ee7105)");
        var ids = db.queryForList("SELECT id FROM content_project WHERE (owner_id=? OR owner_id IS NULL) AND id::text LIKE ?", UUID.class, user, r + "%");
        if (ids.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Não achei projeto seu com esse código");
        if (ids.size() > 1) throw new ResponseStatusException(HttpStatus.CONFLICT, "Esse código serve para mais de um projeto; mande o código inteiro");
        return ids.getFirst();
    }

    private UUID pacote(UUID projeto) {
        var r = db.queryForList("SELECT id FROM production_package WHERE project_id=? ORDER BY version DESC LIMIT 1", UUID.class, projeto);
        return r.isEmpty() ? null : r.getFirst();
    }

    private Map<String, Object> publicacao(UUID projeto, String destino) {
        UUID pkg = pacote(projeto);
        if (pkg == null) return null;
        var r = db.queryForList("SELECT id,state,mode,approval_id FROM publication WHERE package_id=? AND destination=?", pkg, destino);
        return r.isEmpty() ? null : r.getFirst();
    }

    private static String nome(String destino) { return PublicationController.NAMES.getOrDefault(destino, destino); }

    private static Principal como(UUID user) { return new Principal(Principal.Tipo.USER, user, "ADMIN", null); }

    private static String estadoTexto(String estado) {
        return switch (estado == null ? "" : estado) {
            case "WAITING_APPROVAL" -> "espera o seu APROVAR";
            case "APPROVED" -> "aprovada, entrando na fila";
            case "PUBLISHING" -> "publicando agora";
            case "PUBLISHED" -> "publicada";
            case "REHEARSED" -> "ensaio feito (nada foi publicado)";
            case "REJECTED" -> "recusada/evitada";
            case "FAILED" -> "falhou";
            case "UNKNOWN", "NEEDS_HUMAN" -> "precisa de conferência";
            case "ASSISTED" -> "assistida (você posta no app)";
            default -> "sem pedido";
        };
    }

    // ---------- PUBLICAR ----------

    /** PUBLICAR <código> [plataforma ...]: sem plataforma mostra como cada rede está; com plataforma, abre o pedido de aprovação. */
    String publicar(UUID user, String arg) {
        String[] p = (arg == null ? "" : arg.strip()).split("[\\s,]+");
        if (p.length == 0 || p[0].isBlank()) return "Use: PUBLICAR <código do projeto> <plataforma> (ex.: PUBLICAR 46ee7105 tiktok). Plataformas: shorts, reels, story, facebook, tiktok, kwai. Sem plataforma, mostro como cada rede está.";
        try {
            UUID id = projeto(user, p[0]);
            var who = como(user);
            var e = postagem.estado(id, who);
            String codigo = id.toString().substring(0, 8);
            @SuppressWarnings("unchecked") var destinos = (List<Map<String, Object>>) e.get("destinos");
            if (!Boolean.TRUE.equals(e.get("videoAprovado"))) return "O vídeo do projeto " + codigo + " ainda não foi aprovado: só publico depois da aprovação do vídeo.";
            if (!Boolean.TRUE.equals(e.get("kitPronto"))) return "Os textos e as thumbs do projeto " + codigo + " ainda estão sendo preparados (leva uns 2 minutos). Tente de novo já já.";
            var pedidas = new LinkedHashSet<String>();
            var recusas = new ArrayList<String>();
            boolean assim = false;
            for (int i = 1; i < p.length; i++) {
                if (p[i].isBlank()) continue;
                if (p[i].equalsIgnoreCase("assim")) { assim = true; continue; }
                if (p[i].equalsIgnoreCase("todas") || p[i].equalsIgnoreCase("todos")) { for (var d : destinos) if (!"IG_STORY".equals(d.get("codigo"))) pedidas.add((String) d.get("codigo")); continue; }
                if (p[i].equalsIgnoreCase("e")) continue;
                String d = plataforma(p[i]);
                if (d == null) recusas.add("\"" + p[i] + "\" não é uma plataforma (use shorts, reels, story, facebook, tiktok ou kwai)"); else pedidas.add(d);
            }
            if (pedidas.isEmpty() && recusas.isEmpty()) return situacao(codigo, e, destinos);
            // o que vai ao ar é o vídeo exportado no editor (música, cortes, legendas); sem exportar, só com o seu "ASSIM"
            if (e.get("videoExportadoId") == null && !assim)
                return "⚠️ O vídeo do projeto " + codigo + " ainda não foi exportado no editor (sem música, cortes e legendas). Se eu pedir agora, o que vai ao ar é o vídeo original, como saiu da produção.\n"
                    + "Monte e exporte" + (publicUrl.isEmpty() ? " no painel" : ": " + publicUrl + "/#/projeto/" + id) + ", depois mande PUBLICAR " + codigo + " <rede>.\n"
                    + "Para publicar o original mesmo assim: PUBLICAR " + codigo + " <rede> ASSIM";
            var abrir = new ArrayList<String>();
            for (String d : pedidas) {
                var linha = destinos.stream().filter(x -> d.equals(x.get("codigo"))).findFirst().orElse(null);
                if (linha == null) { recusas.add(nome(d) + ": esta rede não está disponível"); continue; }
                if (!Boolean.TRUE.equals(linha.get("pronta"))) { recusas.add(nome(d) + ": " + linha.get("motivo")); continue; }
                String estado = (String) linha.get("estado");
                if (linha.get("publicacaoId") != null && !Set.of("FAILED", "REJECTED", "NEEDS_HUMAN", "REHEARSED").contains(estado)) { recusas.add(nome(d) + ": já " + estadoTexto(estado) + (("WAITING_APPROVAL".equals(estado)) ? " (APROVAR " + db.queryForObject("SELECT approval_id FROM publication WHERE id=?", String.class, linha.get("publicacaoId")) + ")" : "")); continue; }
                if (linha.get("publicacaoId") != null && correcaoPendente((UUID) linha.get("publicacaoId"))) { recusas.add(nome(d) + ": estou refazendo a correção; o aviso novo sai sozinho"); continue; }
                abrir.add(d);
            }
            var resposta = new StringBuilder();
            if (!abrir.isEmpty()) {
                try {
                    savepoint.executeWithoutResult(st -> postagem.pedir(id, new PostagemController.Pedido(abrir), who));
                    resposta.append("📤 Pedido aberto no projeto ").append(codigo).append(": ")
                        .append(String.join(", ", abrir.stream().map(PublicarFluxo::nome).toList()))
                        .append(".\nVocê recebe um aviso por rede, com texto e thumb, para APROVAR ou REJEITAR.");
                } catch (ResponseStatusException ex) { recusas.add(String.valueOf(ex.getReason())); }
            }
            for (String r : recusas) resposta.append(resposta.isEmpty() ? "" : "\n").append("⚠️ ").append(r);
            return resposta.toString();
        } catch (ResponseStatusException ex) { return "Não consegui publicar: " + ex.getReason(); }
    }

    private String situacao(String codigo, Map<String, Object> e, List<Map<String, Object>> destinos) {
        var sb = new StringBuilder("📤 Publicação do projeto ").append(codigo).append(" (nada é publicado sem o seu APROVAR):");
        for (var d : destinos) {
            String estado = (String) d.get("estado");
            sb.append("\n• ").append(CURTO.getOrDefault((String) d.get("codigo"), (String) d.get("codigo"))).append(" — ");
            if (d.get("publicacaoId") != null) sb.append(estadoTexto(estado));
            else if (Boolean.TRUE.equals(d.get("pronta"))) sb.append("pronta, sem pedido");
            else sb.append("indisponível: ").append(d.get("motivo"));
        }
        sb.append("\nPara abrir: PUBLICAR ").append(codigo).append(" <plataforma>. Para evitar: EVITAR ").append(codigo).append(" <plataforma>. Para corrigir: CORRIGIR ").append(codigo).append(" <plataforma> THUMB|DESCRICAO <pedido>.");
        return sb.toString();
    }

    private boolean correcaoPendente(UUID publicacao) {
        return Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM publication_correcao WHERE publication_id=? AND estado='PENDENTE')", Boolean.class, publicacao));
    }

    // ---------- EVITAR ----------

    /** EVITAR <código> <plataforma>: cancela o pedido daquela rede (e qualquer correção em andamento). Só antes de ir ao ar. */
    String evitar(UUID user, String arg) {
        String[] p = (arg == null ? "" : arg.strip()).split("\\s+");
        if (p.length != 2 || plataforma(p[1]) == null) return "Use: EVITAR <código do projeto> <plataforma> (ex.: EVITAR 46ee7105 tiktok). Plataformas: shorts, reels, story, facebook, tiktok, kwai.";
        try {
            UUID id = projeto(user, p[0]);
            return evitarRede(id, plataforma(p[1]));
        } catch (ResponseStatusException ex) { return "Não consegui evitar: " + ex.getReason(); }
    }

    @Transactional
    String evitarRede(UUID projeto, String destino) {
        var pub = publicacao(projeto, destino);
        String codigo = projeto.toString().substring(0, 8);
        if (pub == null) return "Não há pedido de publicação do projeto " + codigo + " em " + nome(destino) + ": nada a evitar.";
        UUID pubId = (UUID) pub.get("id");
        String estado = (String) pub.get("state");
        if (Set.of("PUBLISHING", "PUBLISHED", "ASSISTED").contains(estado)) return nome(destino) + " já está " + estadoTexto(estado) + ": agora só apagando na própria rede.";
        if ("REJECTED".equals(estado) && !correcaoPendente(pubId)) return nome(destino) + " já estava recusada/evitada.";
        int n = db.update("UPDATE publication SET state='REJECTED',updated_at=now() WHERE id=? AND state IN ('WAITING_APPROVAL','APPROVED','REJECTED','REHEARSED','FAILED','NEEDS_HUMAN')", pubId);
        if (n == 0) return nome(destino) + " mudou de estado agora há pouco; confira com PUBLICAR " + codigo + ".";
        if (pub.get("approval_id") != null) db.update("UPDATE approval_request SET status='REJECTED',decided_at=now(),decided_by='whatsapp-evitar' WHERE id=? AND status='PENDING'", pub.get("approval_id"));
        db.update("UPDATE publication_correcao SET estado='CANCELADA',concluido_em=now() WHERE publication_id=? AND estado='PENDENTE'", pubId);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PUBLICATION_AVOIDED')", projeto);
        return "🚫 Evitada: o projeto " + codigo + " não será publicado em " + nome(destino) + ". Para voltar atrás: PUBLICAR " + codigo + " " + CURTO.get(destino) + ".";
    }

    // ---------- CORRIGIR ----------

    /** CORRIGIR <código> <plataforma> THUMB|DESCRICAO <o que mudar>. */
    String corrigir(UUID user, String arg) {
        var m = java.util.regex.Pattern.compile("(?s)^\\s*(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(.+)$").matcher(arg == null ? "" : arg);
        String uso = "Use: CORRIGIR <código do projeto> <plataforma> THUMB <o que mudar> ou CORRIGIR <código> <plataforma> DESCRICAO <o que mudar>\n"
            + "(ex.: CORRIGIR 46ee7105 tiktok THUMB texto maior e sem a seta)";
        if (!m.matches() || plataforma(m.group(2)) == null) return uso;
        String tipo = tipoDaCorrecao(m.group(3));
        if (tipo == null) return uso;
        try {
            return corrigirRede(projeto(user, m.group(1)), plataforma(m.group(2)), tipo, m.group(4).strip());
        } catch (ResponseStatusException ex) { return "Não consegui pedir a correção: " + ex.getReason(); }
    }

    static String tipoDaCorrecao(String palavra) {
        String p = Normalizer.normalize(palavra, Normalizer.Form.NFD).replaceAll("\\p{M}", "").toLowerCase(Locale.ROOT).replaceAll("[^a-z]", "");
        return switch (p) { case "thumb", "thumbnail", "capa", "miniatura" -> "THUMB"; case "descricao", "texto", "legenda", "titulo" -> "DESCRICAO"; default -> null; };
    }

    /** Também usada pela rota do painel. Falha com 4xx quando não dá para corrigir (a resposta do WhatsApp traz o motivo). */
    @Transactional
    String corrigirRede(UUID projeto, String destino, String tipo, String pedido) {
        if (pedido.length() < 3 || pedido.length() > 600) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Descreva o que mudar em 3 a 600 caracteres");
        var pub = publicacao(projeto, destino);
        String codigo = projeto.toString().substring(0, 8);
        if (pub == null) throw new ResponseStatusException(HttpStatus.CONFLICT, "Ainda não há pedido de publicação em " + nome(destino) + ". Abra com PUBLICAR " + codigo + " " + CURTO.get(destino) + " e corrija quando o aviso chegar");
        UUID pubId = (UUID) pub.get("id");
        String estado = (String) pub.get("state");
        if (!Set.of("WAITING_APPROVAL", "REJECTED").contains(estado))
            throw new ResponseStatusException(HttpStatus.CONFLICT, nome(destino) + " está " + estadoTexto(estado) + ": só dá para corrigir antes de aprovar (ou depois de recusar)");
        if (correcaoPendente(pubId)) throw new ResponseStatusException(HttpStatus.CONFLICT, "Já estou refazendo " + nome(destino) + "; o aviso novo sai sozinho");
        if (db.queryForObject("SELECT count(*) FROM publication_correcao WHERE publication_id=?", Integer.class, pubId) >= MAX_CORRECOES)
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Já foram " + MAX_CORRECOES + " correções em " + nome(destino) + ". Escreva o texto à mão no painel ou recuse");
        if (!Boolean.TRUE.equals(db.queryForObject("SELECT enabled FROM publication_destination WHERE code=?", Boolean.class, destino)))
            throw new ResponseStatusException(HttpStatus.CONFLICT, nome(destino) + " está desligada pelo administrador");
        // o pedido antigo deixa de valer: um APROVAR atrasado não publica o texto/thumb que o dono mandou corrigir
        db.update("UPDATE publication SET state='REJECTED',updated_at=now() WHERE id=?", pubId);
        if (pub.get("approval_id") != null) db.update("UPDATE approval_request SET status='EXPIRED' WHERE id=? AND status='PENDING'", pub.get("approval_id"));
        db.update("INSERT INTO publication_correcao(id,publication_id,tipo,pedido) VALUES(?,?,?,?)", UUID.randomUUID(), pubId, tipo, pedido);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PUBLICATION_CORRECTION_REQUESTED')", projeto);
        return "✏️ Anotei: " + ("THUMB".equals(tipo) ? "nova thumb" : "nova descrição") + " de " + nome(destino) + " (projeto " + codigo + "): \"" + (pedido.length() > 160 ? pedido.substring(0, 160) + "…" : pedido)
            + "\nO pedido antigo foi cancelado. Em alguns minutos chega o aviso novo para você aprovar.";
    }

    // ---------- rotas do painel ----------

    record Alvo(@jakarta.validation.constraints.NotBlank @Size(max = 30) String destino) {}
    record PedidoCorrecao(@jakarta.validation.constraints.NotBlank @Size(max = 30) String destino, @jakarta.validation.constraints.NotBlank @Size(max = 20) String tipo,
                          @jakarta.validation.constraints.NotBlank @Size(max = 600) String pedido) {}

    private String destinoDoPainel(String destino) {
        String d = PublicationController.DESTINATIONS.contains(destino) ? destino : plataforma(destino);
        if (d == null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Rede desconhecida");
        return d;
    }

    /** Painel: cancela o pedido de uma rede (mesmo efeito do EVITAR). */
    @PostMapping("/dashboard/projects/{id}/postagem/evitar") @Transactional
    Map<String, Object> evitarPainel(@PathVariable UUID id, @Valid @RequestBody Alvo in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        acesso.exigirProjeto(who, id);
        return Map.of("mensagem", evitarRede(id, destinoDoPainel(in.destino())));
    }

    /** Painel: pede nova thumb ou nova descrição de uma rede (mesmo efeito do CORRIGIR). */
    @PostMapping("/dashboard/projects/{id}/postagem/corrigir") @Transactional
    Map<String, Object> corrigirPainel(@PathVariable UUID id, @Valid @RequestBody PedidoCorrecao in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        acesso.exigirProjeto(who, id);
        String tipo = tipoDaCorrecao(in.tipo());
        if (tipo == null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Tipo: THUMB ou DESCRICAO");
        return Map.of("mensagem", corrigirRede(id, destinoDoPainel(in.destino()), tipo, in.pedido().strip()));
    }
}

/** Rotas de serviço do worker do kit: o que está pendente de correção e o resultado de cada uma. */
@RestController
@RequestMapping("/api/v1/publication-corrections")
class CorrecoesPublicacao {
    private final JdbcTemplate db;
    private final ObjectMapper json;
    private final PublicationController publicacoes;

    CorrecoesPublicacao(JdbcTemplate db, ObjectMapper json, PublicationController publicacoes) { this.db = db; this.json = json; this.publicacoes = publicacoes; }

    @GetMapping
    Map<String, Object> pendentes(@RequestParam(defaultValue = "5") int limit) {
        if (limit < 1 || limit > 20) throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        var itens = db.queryForList("""
            SELECT c.id,c.tipo,c.pedido,x.id AS "publicationId",x.destination,x.package_id AS "packageId",k.version,
                   COALESCE(x.texto_corrigido, t.metadata->x.destination)::text AS atual,
                   t.metadata->'_geracao'->>'gancho' AS gancho
            FROM publication_correcao c JOIN publication x ON x.id=c.publication_id JOIN publication_kit t ON t.package_id=x.package_id
            JOIN production_package k ON k.id=x.package_id
            WHERE c.estado='PENDENTE' ORDER BY c.criado_em LIMIT ?""", limit);
        return Map.of("items", itens);
    }

    record Resultado(com.fasterxml.jackson.databind.node.ObjectNode texto, String thumb, @Size(max = 500) String erro) {}

    /** O worker entrega o texto (titulo+texto) e/ou a thumb nova; a API valida e reabre o pedido de aprovação da rede. */
    @PostMapping("/{id}/result") @Transactional
    Map<String, Object> resultado(@PathVariable UUID id, @Valid @RequestBody Resultado r) throws Exception {
        var c = db.queryForList("""
            SELECT c.tipo,c.publication_id,x.destination,x.project_id,x.state,x.package_id FROM publication_correcao c JOIN publication x ON x.id=c.publication_id
            WHERE c.id=? AND c.estado='PENDENTE' FOR UPDATE OF c""", id);
        if (c.isEmpty()) throw new ResponseStatusException(HttpStatus.CONFLICT, "Correção não está pendente");
        var row = c.getFirst();
        UUID pub = (UUID) row.get("publication_id"), projeto = (UUID) row.get("project_id");
        String destino = (String) row.get("destination"), tipo = (String) row.get("tipo");
        if (r.erro() != null && !r.erro().isBlank()) {
            db.update("UPDATE publication_correcao SET estado='FALHOU',erro=?,concluido_em=now() WHERE id=?", r.erro(), id);
            alerta(projeto, "corr-falha:" + id, "⚠️ Não consegui refazer " + ("THUMB".equals(tipo) ? "a thumb" : "a descrição") + " de " + PublicationController.NAMES.getOrDefault(destino, destino)
                + " (projeto " + projeto.toString().substring(0, 8) + "): " + r.erro()
                + "\nO pedido dessa rede continua recusado. Tente CORRIGIR de novo ou reabra com PUBLICAR " + projeto.toString().substring(0, 8) + " " + PublicarFluxo.CURTO.get(destino) + ".");
            return Map.of("id", id, "estado", "FALHOU");
        }
        if (!"REJECTED".equals(row.get("state"))) throw new ResponseStatusException(HttpStatus.CONFLICT, "A publicação mudou de estado; correção descartada");
        if ("DESCRICAO".equals(tipo)) {
            if (r.texto() == null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Falta o texto novo");
            // valida do mesmo jeito do kit: título/texto dentro do limite e com a divulgação de afiliado
            var meta = (ObjectNode) json.readTree(db.queryForObject("SELECT metadata::text FROM publication_kit WHERE package_id=?", String.class, row.get("package_id")));
            var novo = json.createObjectNode().put("titulo", r.texto().path("titulo").asText("")).put("texto", r.texto().path("texto").asText(""));
            meta.set(destino, novo);
            try { PublicationController.validateMetadata(meta); } catch (ResponseStatusException e) { throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Texto inválido (limite de tamanho, divulgação de afiliado ou título)"); }
            db.update("UPDATE publication SET texto_corrigido=?::jsonb WHERE id=?", json.writeValueAsString(novo), pub);
        } else {
            if (r.thumb() == null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Falta a thumb nova");
            byte[] b;
            try { b = Base64.getDecoder().decode(r.thumb()); } catch (IllegalArgumentException e) { throw new ResponseStatusException(HttpStatus.BAD_REQUEST); }
            boolean png = b.length > 8 && (b[0] & 0xff) == 0x89 && b[1] == 'P', jpeg = b.length > 3 && (b[0] & 0xff) == 0xFF && (b[1] & 0xff) == 0xD8;
            if (b.length > PublicationController.MAX_THUMB_BYTES || !(png || jpeg)) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Thumb inválida");
            db.update("UPDATE publication SET thumb_corrigida=? WHERE id=?", b, pub);
        }
        db.update("UPDATE publication_correcao SET estado='FEITA',concluido_em=now() WHERE id=?", id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PUBLICATION_CORRECTION_DONE')", projeto);
        var novo = publicacoes.requestAgain(pub);   // novo pedido de aprovação com o texto/thumb corrigidos
        return Map.of("id", id, "estado", "FEITA", "publicacao", novo);
    }

    private void alerta(UUID projeto, String chave, String texto) { ProductionController.alert(db, chave, projeto, texto); }
}
