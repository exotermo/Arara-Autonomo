package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

import java.util.*;

/**
 * Elenco, vozes, cenários e roteiro em modelo (marco 120). Serve o WhatsApp e o painel (Acervo/Presets) com as mesmas regras:
 * casar os nomes do roteiro com o catálogo, apontar o que falta e, se nada bloqueia, abrir o projeto com a aprovação do tema.
 * Ator de qualquer tipo (2D, 2.5D, 3D ou IA) pode ser pedido; o visual dos que ainda não existem é criado em etapas.
 */
@Component
class Elenco {
    record Etapa(String codigo, String rotulo, String quem) {}

    /** Etapas de criação por tipo de ator: quem faz cada uma e em que ordem. O ator fica PRONTO quando todas estão feitas. */
    static final Map<String, List<Etapa>> ETAPAS = Map.of(
        "3D", List.of(new Etapa("FICHA", "Ficha do ator", "Você"), new Etapa("MODELO", "Modelo 3D no Blender (rig, roupa e cores)", "Arara"),
            new Etapa("VOZ", "Voz do ator", "Você"), new Etapa("APROVACAO", "Aprovação do visual", "Você")),
        "2.5D", List.of(new Etapa("FICHA", "Ficha do ator", "Você"), new Etapa("ARTE", "Arte em camadas recortadas", "Arara"),
            new Etapa("PROFUNDIDADE", "Profundidade e movimento das camadas", "Arara"), new Etapa("VOZ", "Voz do ator", "Você"), new Etapa("APROVACAO", "Aprovação do visual", "Você")),
        "2D", List.of(new Etapa("FICHA", "Ficha do ator", "Você"), new Etapa("ARTE", "Arte 2D (desenho e poses)", "Arara"),
            new Etapa("ANIMACAO_BASE", "Animação base (fala, andar, reações)", "Arara"), new Etapa("VOZ", "Voz do ator", "Você"), new Etapa("APROVACAO", "Aprovação do visual", "Você")),
        "IA", List.of(new Etapa("FICHA", "Ficha do ator", "Você"), new Etapa("REFERENCIAS", "Imagens de referência geradas por IA (gasta IA, pede seu OK)", "Arara"),
            new Etapa("CONSISTENCIA", "Ajuste para o ator ficar igual em todas as cenas", "Arara"), new Etapa("VOZ", "Voz do ator", "Você"), new Etapa("APROVACAO", "Aprovação do visual", "Você")));
    static final Map<String, String> TIPOS = Map.of("2D", "2D (desenho animado)", "2.5D", "2.5D (camadas com profundidade)", "3D", "3D (boneco no Blender)", "IA", "Criado por IA do zero");

    record Validacao(RoteiroModelo.Modelo modelo, List<Map<String, Object>> atores, Map<String, Object> cenario, List<String> bloqueios, List<String> avisos, List<RoteiroModelo.Fala> falas, Map<String, Object> estilo) {
        boolean pronto() { return bloqueios.isEmpty(); }
    }

    private final JdbcTemplate db;
    private final ObjectMapper json;

    private final org.springframework.transaction.support.TransactionTemplate tx;

    Elenco(JdbcTemplate db, ObjectMapper json, org.springframework.transaction.PlatformTransactionManager tm) {
        this.db = db; this.json = json; this.tx = new org.springframework.transaction.support.TransactionTemplate(tm);
    }

    /** Estado do visual (fila, revisão, arquivos) para os atores 2.5D; nulo nos outros tipos. Ligado depois da construção para não criar volta entre as classes. */
    java.util.function.Function<UUID, Map<String, Object>> visual = id -> null;

    private static final UUID NINGUEM = new UUID(0, 0);

    // ---------- catálogos ----------

    List<Map<String, Object>> atores(UUID usuario) {
        var out = new ArrayList<Map<String, Object>>();
        for (var r : db.queryForList("SELECT id,owner_id,nome,descricao,aparencia,personalidade,tipo,voz,array_to_string(etapas_feitas,',') AS feitas,status,origem FROM ator WHERE owner_id IS NULL OR owner_id=? ORDER BY owner_id NULLS FIRST,nome", usuario)) {
            String tipo = (String) r.get("tipo");
            var feitas = Arrays.asList(((String) r.get("feitas")).split(","));
            var etapas = new ArrayList<Map<String, Object>>();
            String atual = null;
            for (var e : ETAPAS.get(tipo)) {
                boolean feita = feitas.contains(e.codigo());
                if (!feita && atual == null) atual = e.codigo();
                etapas.add(Map.of("codigo", e.codigo(), "rotulo", e.rotulo(), "quem", e.quem(), "feita", feita));
            }
            var m = new LinkedHashMap<String, Object>();
            m.put("id", r.get("id")); m.put("nome", r.get("nome")); m.put("tipo", tipo); m.put("status", r.get("status")); m.put("sistema", r.get("owner_id") == null);
            m.put("descricao", r.get("descricao")); m.put("aparencia", r.get("aparencia")); m.put("personalidade", r.get("personalidade")); m.put("voz", r.get("voz"));
            m.put("origem", r.get("origem")); m.put("etapaAtual", atual); m.put("etapas", etapas);
            if ("2.5D".equals(tipo)) m.put("visual", visual.apply((UUID) r.get("id")));
            out.add(m);
        }
        return out;
    }

    List<Map<String, Object>> dubladores(UUID usuario) {
        return db.queryForList("SELECT id,slug,nome,motor,descricao,status,owner_id IS NULL AS sistema FROM dublador WHERE owner_id IS NULL OR owner_id=? ORDER BY owner_id NULLS FIRST,nome", usuario);
    }

    List<Map<String, Object>> cenarios(UUID usuario) {
        return db.queryForList("SELECT id,slug,nome,descricao,status,owner_id IS NULL AS sistema FROM cenario WHERE owner_id IS NULL OR owner_id=? ORDER BY owner_id NULLS FIRST,nome", usuario);
    }

    // ---------- atores ----------

    static String chave(String nome) { return RoteiroModelo.normalizar(nome); }

    /** Cria o ator do usuário. A ficha está feita; a voz também, se já escolhida. Falta o resto das etapas do tipo. */
    UUID criarAtor(UUID usuario, String nome, String descricao, String aparencia, String personalidade, String tipo, String voz, String origem) {
        nome = nome == null ? "" : nome.strip();
        if (nome.length() < 2 || nome.length() > 60) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "O nome do ator precisa ter de 2 a 60 letras");
        if (!ETAPAS.containsKey(tipo)) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Tipo de ator: 2D, 2.5D, 3D ou IA");
        String slugVoz = null;
        if (voz != null && !voz.isBlank()) {
            slugVoz = achaVoz(usuario, voz);
            if (slugVoz == null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Não conheço essa voz. Veja as opções em BUSCAR DUBLADORES");
        }
        var feitas = new ArrayList<>(List.of("FICHA"));
        if (slugVoz != null) feitas.add("VOZ");
        UUID id = UUID.randomUUID();
        try {
            db.update("INSERT INTO ator(id,owner_id,nome,chave,descricao,aparencia,personalidade,tipo,voz,etapas_feitas,status,origem) VALUES(?,?,?,?,?,?,?,?,?,?::text[],'EM_CRIACAO',?)",
                id, usuario, nome, chave(nome), corta(descricao, 600), corta(aparencia, 600), corta(personalidade, 600), tipo, slugVoz, "{" + String.join(",", feitas) + "}", origem);
        } catch (org.springframework.dao.DuplicateKeyException e) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Você já tem um ator chamado " + nome);
        }
        return id;
    }

    /** Marca uma etapa como feita (quem produz o visual: administrador ou robô). Todas feitas = ator PRONTO. */
    Map<String, Object> concluirEtapa(UUID id, String codigo) {
        var r = db.queryForList("SELECT tipo FROM ator WHERE id=?", id);
        if (r.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        String tipo = (String) r.getFirst().get("tipo");
        if (ETAPAS.get(tipo).stream().noneMatch(e -> e.codigo().equals(codigo))) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Etapa inexistente para um ator " + tipo);
        db.update("UPDATE ator SET etapas_feitas=CASE WHEN ?=ANY(etapas_feitas) THEN etapas_feitas ELSE array_append(etapas_feitas,?) END,atualizado_em=now() WHERE id=?", codigo, codigo, id);
        db.update("UPDATE ator SET status='PRONTO' WHERE id=? AND etapas_feitas @> ?::text[]", id, "{" + String.join(",", ETAPAS.get(tipo).stream().map(Etapa::codigo).toList()) + "}");
        return Map.of("id", id, "etapa", codigo);
    }

    void apagarAtor(UUID usuario, UUID id) {
        if (db.update("DELETE FROM ator WHERE id=? AND owner_id=?", id, usuario) != 1) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }

    /** Pedido de cenário novo (feito sob medida) ou de dublador novo (voz a partir de uma amostra autorizada). Ficam EM_CRIACAO. */
    UUID pedirCenario(UUID usuario, String nome, String descricao) {
        nome = nome == null ? "" : nome.strip();
        if (nome.length() < 2 || nome.length() > 80) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "O nome do cenário precisa ter de 2 a 80 letras");
        UUID id = UUID.randomUUID();
        try {
            db.update("INSERT INTO cenario(id,owner_id,slug,nome,descricao,palavras,status) VALUES(?,?,?,?,?,?::text[],'EM_CRIACAO')", id, usuario, chave(nome).replace(' ', '-'), nome, corta(descricao, 300), "{}");
        } catch (org.springframework.dao.DuplicateKeyException e) { throw new ResponseStatusException(HttpStatus.CONFLICT, "Você já pediu esse cenário"); }
        return id;
    }

    UUID pedirDublador(UUID usuario, String nome, String descricao) {
        nome = nome == null ? "" : nome.strip();
        if (nome.length() < 2 || nome.length() > 60) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "O nome do dublador precisa ter de 2 a 60 letras");
        UUID id = UUID.randomUUID();
        try {
            db.update("INSERT INTO dublador(id,owner_id,slug,nome,motor,descricao,status) VALUES(?,?,?,?,'clone',?,'EM_CRIACAO')", id, usuario, chave(nome).replace(' ', '-'), nome, corta(descricao, 300));
        } catch (org.springframework.dao.DuplicateKeyException e) { throw new ResponseStatusException(HttpStatus.CONFLICT, "Você já pediu essa voz"); }
        return id;
    }

    /** Slug do dublador pelo slug ou pelo nome (sem acento), entre os do sistema e os do usuário. Null se não achar. */
    String achaVoz(UUID usuario, String texto) {
        String k = RoteiroModelo.normalizar(texto);
        if (k.isEmpty()) return null;
        for (var d : dubladores(usuario)) {
            if (RoteiroModelo.normalizar((String) d.get("slug")).equals(k) || RoteiroModelo.normalizar((String) d.get("nome")).equals(k)) return (String) d.get("slug");
        }
        return null;
    }

    private static String corta(String s, int n) { return s == null || s.isBlank() ? null : s.strip().length() <= n ? s.strip() : s.strip().substring(0, n); }

    // ---------- roteiro ----------

    /** Casa os atores, as vozes e o cenário do roteiro com o catálogo e separa o que bloqueia do que só avisa. */
    Validacao validar(UUID usuario, RoteiroModelo.Modelo m) {
        var bloqueios = new ArrayList<String>(); var avisos = new ArrayList<String>();
        var atoresOut = new ArrayList<Map<String, Object>>();
        var catalogo = atores(usuario);
        for (var ref : m.atores()) {
            String k = chave(ref.nome());
            Map<String, Object> achado = null;
            for (var a : catalogo) if (chave((String) a.get("nome")).equals(k)) { achado = a; break; }
            var e = new LinkedHashMap<String, Object>();
            e.put("nome", ref.nome()); e.put("papel", ref.papel());
            if (achado == null) {
                e.put("encontrado", false);
                bloqueios.add("Ator \"" + ref.nome() + "\" não existe. Mande CRIAR ATOR " + ref.nome() + " ou use um da lista (BUSCAR ATORES).");
                atoresOut.add(e); continue;
            }
            e.put("encontrado", true); e.put("id", achado.get("id")); e.put("tipo", achado.get("tipo")); e.put("status", achado.get("status"));
            String vozPedida = m.vozes().getOrDefault(k, m.vozes().get("*"));
            String slug = null;
            if (vozPedida != null) {
                slug = achaVoz(usuario, vozPedida);
                if (slug == null) bloqueios.add("Voz \"" + vozPedida + "\" (de " + ref.nome() + ") não existe. Veja as opções em BUSCAR DUBLADORES.");
            } else if (achado.get("voz") != null) slug = (String) achado.get("voz");
            else bloqueios.add("Falta a voz de " + ref.nome() + ". Escreva na linha Voz: (opções em BUSCAR DUBLADORES).");
            e.put("voz", slug);
            if (!"PRONTO".equals(achado.get("status")))
                avisos.add(ref.nome() + " (" + achado.get("tipo") + ") ainda está em criação: o vídeo só entra em produção quando ele ficar pronto.");
            atoresOut.add(e);
        }
        var cen = new LinkedHashMap<String, Object>();
        cen.put("texto", m.cenario());
        if (m.cenario().isBlank()) { cen.put("tipo", "NAO_INFORMADO"); avisos.add("Sem cenário: vou deixar o estilo do vídeo escolher."); }
        else {
            var par = melhorCenario(usuario, m.cenario());
            if (par == null) { cen.put("tipo", "SOB_MEDIDA"); avisos.add("Cenário novo (\"" + m.cenario() + "\"): fica sob medida e a cena espera a montagem."); }
            else { cen.put("tipo", par.exato ? "CATALOGO" : "SUGERIDO"); cen.put("slug", par.slug); cen.put("nome", par.nome);
                if (!par.exato) avisos.add("Cenário \"" + m.cenario() + "\": o mais parecido do catálogo é " + par.nome + ".");
                if ("EM_CRIACAO".equals(par.status)) avisos.add("O cenário " + par.nome + " ainda está em montagem."); }
        }
        var estilo = escolherEstilo(usuario, m, atoresOut, bloqueios, avisos);
        var falas = RoteiroModelo.falas(m, bloqueios);
        if (falas.isEmpty()) avisos.add("Nenhuma fala entre aspas (Ator: \"fala\"): o agente de roteiro escreve as falas.");
        else if (falas.size() < 2) bloqueios.add("Escreva pelo menos duas falas (Ator: \"fala\") ou nenhuma, para o agente escrever.");
        return new Validacao(m, atoresOut, cen, bloqueios, avisos, falas, estilo);
    }

    static final Map<String, Set<String>> MOTORES_DO_TIPO = Map.of("2.5D", Set.of("25d_camadas"), "3D", Set.of("3d_cartoon", "3d_explicativo", "lowpoly_quiz"));

    /**
     * Estilo (preset de animação) do vídeo: o da linha Estilo: ou, sem ela, o padrão do tipo de ator (2.5D → ator_25d, 3D → padrao). Tem de combinar
     * com os atores: ator 2.5D só no motor 2.5D, ator 3D (o Protagonista) só nos motores 3D; misturar tipos ainda não é possível.
     * Devolve a linha do preset (id, slug, titulo, motor, versao, spec) ou nulo se algo bloqueou.
     */
    private Map<String, Object> escolherEstilo(UUID usuario, RoteiroModelo.Modelo m, List<Map<String, Object>> atoresOut, List<String> bloqueios, List<String> avisos) {
        var tipos = new TreeSet<String>();
        for (var a : atoresOut) if (Boolean.TRUE.equals(a.get("encontrado"))) tipos.add((String) a.get("tipo"));
        if (tipos.isEmpty()) return null;
        if (tipos.size() > 1) { bloqueios.add("Ainda não dá para misturar atores " + String.join(" e ", tipos) + " no mesmo vídeo. Use atores do mesmo tipo."); return null; }
        String tipo = tipos.first();
        var motores = MOTORES_DO_TIPO.get(tipo);
        if (motores == null) return null;     // sem motor para esse tipo (IA 2D…): comportamento anterior, sem estilo
        var presets = db.queryForList("SELECT id,slug,titulo,motor,versao,spec::text AS spec FROM animation_preset WHERE ativo AND (dono_id IS NULL OR dono_id=?) ORDER BY dono_id NULLS LAST,slug", usuario);
        var compativeis = presets.stream().filter(p -> motores.contains((String) p.get("motor"))).toList();
        String pedido = RoteiroModelo.normalizar(m.estilo());
        if (pedido.isEmpty()) {
            String padrao = "2.5D".equals(tipo) ? "ator_25d" : "padrao";
            return presets.stream().filter(p -> padrao.equals(p.get("slug"))).findFirst().orElse(null);
        }
        for (var p : presets) if (pedido.equals(RoteiroModelo.normalizar((String) p.get("slug"))) || pedido.equals(RoteiroModelo.normalizar((String) p.get("titulo")))) {
            if (!motores.contains((String) p.get("motor"))) {
                bloqueios.add("O estilo \"" + m.estilo() + "\" não serve para ator " + tipo + ". Opções: " + nomes(compativeis) + ".");
                return null;
            }
            return p;
        }
        bloqueios.add("Não conheço o estilo \"" + m.estilo() + "\". Para ator " + tipo + ": " + nomes(compativeis) + ".");
        return null;
    }

    private static String nomes(List<Map<String, Object>> presets) {
        return presets.isEmpty() ? "nenhum" : String.join(", ", presets.stream().map(p -> (String) p.get("titulo")).toList());
    }

    private static final Set<String> ESTILO_CEDO = Set.of("DRAFT", "WAITING_TOPIC_APPROVAL", "TOPIC_APPROVED", "WAITING_PRODUCT_APPROVAL", "PRODUCT_APPROVED", "WAITING_LINK_APPROVAL");
    private static final Set<String> ESTILO_TARDE = Set.of("WAITING_SCRIPT_APPROVAL", "LINK_APPROVED", "WAITING_VIDEO_APPROVAL", "VIDEO_REJECTED", "VIDEO_APPROVED");

    /** Presets (estilos de animação) que o usuário pode usar: os do sistema e os dele; o dele vale mais que o do sistema com o mesmo slug. */
    List<Map<String, Object>> estilos(UUID usuario) {
        return db.queryForList("SELECT id,slug,titulo,motor,versao,spec::text AS spec FROM animation_preset WHERE ativo AND (dono_id IS NULL OR dono_id=?) ORDER BY dono_id NULLS FIRST,titulo", usuario);
    }

    /**
     * Troca o estilo (preset) de um projeto do dono. Antes do roteiro, só muda o pedido; com o roteiro já proposto, expira as aprovações
     * pendentes e abre uma tarefa de roteiro nova no estilo novo (como o reenvio). Estilo precisa servir aos atores do projeto.
     * Recusas saem antes da transação (comando do WhatsApp roda dentro de uma).
     */
    Map<String, Object> trocarEstilo(UUID usuario, String ref, String nome) {
        String r = ref == null ? "" : ref.strip().toLowerCase(Locale.ROOT);
        if (!r.matches("[0-9a-f]{8}(-[0-9a-f-]{27})?")) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Código do projeto inválido");
        var ids = db.queryForList("SELECT id FROM content_project WHERE owner_id=? AND id::text LIKE ? AND archived_at IS NULL", UUID.class, usuario, r + "%");
        if (ids.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Não achei projeto seu com esse código");
        if (ids.size() > 1) throw new ResponseStatusException(HttpStatus.CONFLICT, "Esse código serve para mais de um projeto; mande o código inteiro");
        UUID projeto = ids.getFirst();
        String status = db.queryForObject("SELECT status FROM content_project WHERE id=?", String.class, projeto);
        boolean cedo = ESTILO_CEDO.contains(status), tarde = ESTILO_TARDE.contains(status);
        if (!cedo && !tarde) throw new ResponseStatusException(HttpStatus.CONFLICT, "Esse projeto está em \"" + status + "\": só dá para trocar o estilo antes da aprovação do roteiro ou depois do vídeo pronto");
        var todos = estilos(usuario);
        String pedido = RoteiroModelo.normalizar(nome);
        Map<String, Object> escolhido = null;
        for (var p : todos) if (pedido.equals(RoteiroModelo.normalizar((String) p.get("slug"))) || pedido.equals(RoteiroModelo.normalizar((String) p.get("titulo")))) escolhido = p;
        if (escolhido == null) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Não conheço o estilo \"" + nome + "\". Mande BUSCAR ESTILOS para ver a lista.");
        com.fasterxml.jackson.databind.node.ObjectNode spec;
        try { spec = (com.fasterxml.jackson.databind.node.ObjectNode) json.readTree((String) escolhido.get("spec")); }
        catch (java.io.IOException e) { throw new IllegalStateException(e); }
        if ("sempre".equals(spec.path("claude").asText())) throw new ResponseStatusException(HttpStatus.CONFLICT, "Esse estilo gasta 2 créditos (o Claude escreve a cena): troque por ele pelo painel");
        String motor = (String) escolhido.get("motor");
        var tipos = db.queryForList("SELECT DISTINCT a->>'tipo' FROM roteiro_modelo m, jsonb_array_elements(coalesce(m.dados->'atores','[]'::jsonb)) a WHERE m.projeto_id=?", String.class, projeto);
        tipos.removeIf(t -> t == null);
        if (tipos.isEmpty()) {
            if ("25d_camadas".equals(motor)) throw new ResponseStatusException(HttpStatus.CONFLICT, "O estilo 2.5D precisa de ator 2.5D: use ROTEIRO com o ator no texto");
        } else {
            var aceitos = new TreeSet<String>();
            for (String t : tipos) aceitos.addAll(MOTORES_DO_TIPO.getOrDefault(t, Set.of()));
            if (tipos.size() > 1 || !aceitos.contains(motor))
                throw new ResponseStatusException(HttpStatus.CONFLICT, "O estilo \"" + escolhido.get("titulo") + "\" não serve para os atores desse projeto (" + String.join(", ", tipos) + ")");
        }
        final var alvo = escolhido;
        return tx.execute(st -> {
            try {
                var brief = (com.fasterxml.jackson.databind.node.ObjectNode) json.readTree(db.queryForObject("SELECT coalesce(brief,'{}'::jsonb)::text FROM content_project WHERE id=? FOR UPDATE", String.class, projeto));
                congelarEstilo(brief, alvo, json);
                var out = new java.util.LinkedHashMap<String, Object>();
                out.put("projetoId", projeto); out.put("estilo", Map.of("slug", alvo.get("slug"), "titulo", alvo.get("titulo"), "motor", alvo.get("motor")));
                if (cedo) {
                    db.update("UPDATE content_project SET brief=?::jsonb,updated_at=now() WHERE id=?", json.writeValueAsString(brief), projeto);
                    db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'ESTILO_TROCADO')", projeto);
                    out.put("regenerou", false);
                    return out;
                }
                db.update("UPDATE approval_request SET status='EXPIRED' WHERE project_id=? AND kind IN ('SCRIPT','VIDEO') AND status='PENDING'", projeto);
                db.update("UPDATE content_project SET status='LINK_APPROVED',version=version+1,brief=?::jsonb,updated_at=now() WHERE id=?", json.writeValueAsString(brief), projeto);
                db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'ESTILO_TROCADO')", projeto);
                if (ScriptTaskController.createFor(db, projeto, "estilo-trocado") == null) throw new ResponseStatusException(HttpStatus.CONFLICT, "Não consegui abrir a tarefa de roteiro");
                out.put("regenerou", true);
                return out;
            } catch (java.io.IOException e) { throw new IllegalStateException(e); }
        });
    }

    /** Congela o estilo no projeto (o gateway usa o preset congelado, como no pedido pelo painel). */
    static void congelarEstilo(com.fasterxml.jackson.databind.node.ObjectNode brief, Map<String, Object> e, ObjectMapper json) {
        if (e == null) return;
        brief.put("preset", (String) e.get("slug")); brief.put("preset_id", e.get("id").toString()); brief.put("preset_versao", (Integer) e.get("versao"));
        try { brief.set("preset_spec", json.readTree((String) e.get("spec"))); } catch (java.io.IOException ex) { throw new IllegalStateException(ex); }
    }

    private record Par(String slug, String nome, boolean exato, String status) {}

    private Par melhorCenario(UUID usuario, String texto) {
        String k = " " + RoteiroModelo.normalizar(texto) + " ";
        Par melhor = null; int melhorPontos = 0;
        for (var r : db.queryForList("SELECT slug,nome,array_to_string(palavras,'|') AS palavras,status FROM cenario WHERE owner_id IS NULL OR owner_id=?", usuario)) {
            String nome = RoteiroModelo.normalizar((String) r.get("nome"));
            if (k.strip().equals(nome) || k.strip().equals(RoteiroModelo.normalizar((String) r.get("slug")).replace('-', ' ')))
                return new Par((String) r.get("slug"), (String) r.get("nome"), true, (String) r.get("status"));
            int pontos = 0;
            for (String w : ((String) r.get("palavras")).split("\\|")) if (!w.isBlank())
                if (k.contains(" " + w + " ") || k.contains(" " + w)) pontos++;
            if (pontos > melhorPontos) { melhorPontos = pontos; melhor = new Par((String) r.get("slug"), (String) r.get("nome"), false, (String) r.get("status")); }
        }
        return melhor;
    }

    /** Guarda o roteiro e, sem bloqueio, abre o projeto com a aprovação do tema. Devolve o que foi entendido e, se criou, o id do projeto. */
    Map<String, Object> salvar(UUID usuario, String texto, boolean criar) {
        var lido = RoteiroModelo.ler(texto);
        var out = new LinkedHashMap<String, Object>();
        if (!lido.erros().isEmpty() && (lido.modelo() == null || lido.modelo().atores().isEmpty() && lido.modelo().cenas().isEmpty() && lido.modelo().titulo().isBlank())) {
            out.put("pronto", false); out.put("bloqueios", lido.erros()); out.put("avisos", List.of()); return out;
        }
        var v = validar(usuario, lido.modelo());
        var bloqueios = new ArrayList<>(lido.erros());
        bloqueios.addAll(v.bloqueios());
        out.put("modelo", lido.modelo()); out.put("atores", v.atores()); out.put("cenario", v.cenario()); out.put("falas", v.falas());
        if (v.estilo() != null) out.put("estilo", Map.of("slug", v.estilo().get("slug"), "titulo", v.estilo().get("titulo"), "motor", v.estilo().get("motor")));
        out.put("bloqueios", bloqueios); out.put("avisos", v.avisos()); out.put("pronto", bloqueios.isEmpty());
        UUID id = UUID.randomUUID();
        try {
            db.update("INSERT INTO roteiro_modelo(id,user_id,texto,dados) VALUES(?,?,?,?::jsonb)", id, usuario, texto.strip(), json.writeValueAsString(out));
        } catch (com.fasterxml.jackson.core.JsonProcessingException e) { throw new ResponseStatusException(HttpStatus.INTERNAL_SERVER_ERROR); }
        out.put("roteiroId", id);
        if (!bloqueios.isEmpty() || !criar) return out;
        var m = lido.modelo();
        if ("SOB_MEDIDA".equals(v.cenario().get("tipo"))) {
            try { pedirCenario(usuario, m.cenario(), "Pedido pelo roteiro: " + m.titulo()); } catch (ResponseStatusException e) { /* já pedido antes */ }
        }
        UUID projeto = UUID.randomUUID();
        String produto = m.produto().isBlank() ? m.titulo() : m.produto();
        String ideia = m.problema().isBlank() ? m.titulo() : m.problema();
        var brief = json.createObjectNode();
        brief.put("produto", produto.length() > 120 ? produto.substring(0, 120) : produto); brief.put("uso", ideia.length() > 300 ? ideia.substring(0, 300) : ideia);
        brief.put("ideia", ideia.length() > 300 ? ideia.substring(0, 300) : ideia);
        brief.put("tom", "caotico"); brief.put("formato", "9:16"); brief.put("duracao", 30); brief.put("roteiroModeloId", id.toString()); congelarEstilo(brief, v.estilo(), json); brief.put("roteiroModeloId", id.toString());
        String topic = m.produto().isBlank() ? m.titulo() : m.produto() + " — " + m.titulo();
        try {
            db.update("INSERT INTO content_project(id,topic,status,script_briefing,brief,origin,owner_id) VALUES(?,?,'DRAFT',?,?::jsonb,'AFILIADO',?)", projeto,
                topic.length() > 500 ? topic.substring(0, 500) : topic, ("Roteiro em modelo. Problema: " + ideia + ". Tom: caotico.").substring(0, Math.min(600, ("Roteiro em modelo. Problema: " + ideia + ". Tom: caotico.").length())),
                json.writeValueAsString(brief), usuario);
        } catch (com.fasterxml.jackson.core.JsonProcessingException e) { throw new ResponseStatusException(HttpStatus.INTERNAL_SERVER_ERROR); }
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PROJECT_CREATED')", projeto);
        db.update("UPDATE roteiro_modelo SET status='PROJETO',projeto_id=? WHERE id=?", projeto, id);
        ProjectController.abrirAprovacaoTema(db, projeto);
        out.put("projetoId", projeto);
        return out;
    }

    /**
     * Reenvia o roteiro em modelo para um projeto que já existe (o dono quer mudar falas): troca o roteiro, cancela a aprovação de
     * roteiro pendente e abre uma tarefa nova, mantendo tema, produto e link. `ref` é o id do projeto ou os 8 primeiros caracteres dele.
     */
    Map<String, Object> reenviar(UUID usuario, String ref, String texto) {
        // As recusas (400/404/409) saem ANTES de abrir a transação: dentro de uma transação já em andamento (comando do WhatsApp)
        // uma exceção a marcaria como rollback-only e a resposta ao usuário se perderia.
        UUID projeto = projetoDoReenvio(usuario, ref);
        return tx.execute(st -> reenviarNaTransacao(usuario, projeto, texto));     // sem @Transactional: o proxy esconderia o gancho `visual`
    }

    private UUID projetoDoReenvio(UUID usuario, String ref) {
        String r = ref == null ? "" : ref.strip().toLowerCase(Locale.ROOT);
        if (!r.matches("[0-9a-f]{8}(-[0-9a-f-]{27})?")) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Código do projeto inválido");
        var ids = db.queryForList("SELECT p.id FROM content_project p WHERE p.owner_id=? AND p.id::text LIKE ? AND EXISTS (SELECT 1 FROM roteiro_modelo m WHERE m.projeto_id=p.id)", UUID.class, usuario, r + "%");
        if (ids.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Não achei projeto seu com roteiro em modelo e esse código");
        if (ids.size() > 1) throw new ResponseStatusException(HttpStatus.CONFLICT, "Esse código serve para mais de um projeto; mande o código inteiro");
        UUID projeto = ids.getFirst();
        var linha = db.queryForMap("SELECT status,version FROM content_project WHERE id=?", projeto);
        String status = (String) linha.get("status");
        if (!Set.of("WAITING_SCRIPT_APPROVAL", "LINK_APPROVED", "WAITING_VIDEO_APPROVAL", "VIDEO_REJECTED", "VIDEO_APPROVED").contains(status) && !(status.equals("REJECTED") && Boolean.TRUE.equals(db.queryForObject(
                "SELECT EXISTS(SELECT 1 FROM approval_request a WHERE a.project_id=? AND a.kind='SCRIPT' AND a.status='REJECTED' AND a.project_version=?)", Boolean.class, projeto, linha.get("version")))))
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Esse projeto está em \"" + status + "\": só dá para trocar as falas enquanto o roteiro ou o vídeo esperam aprovação, ou depois que o vídeo saiu");
        if (!db.queryForObject("SELECT EXISTS(SELECT 1 FROM product_candidate WHERE project_id=? AND superseded_approval_id IS NULL)", Boolean.class, projeto)
            || !db.queryForObject("SELECT EXISTS(SELECT 1 FROM affiliate_link WHERE project_id=?)", Boolean.class, projeto))
            throw new ResponseStatusException(HttpStatus.CONFLICT, "O projeto ainda não tem produto e link aprovados: siga o pedido de aprovação em andamento");
        return projeto;
    }

    private Map<String, Object> reenviarNaTransacao(UUID usuario, UUID projeto, String texto) {
        db.queryForMap("SELECT status FROM content_project WHERE id=? FOR UPDATE", projeto);
        var out = salvar(usuario, texto, false);
        if (!Boolean.TRUE.equals(out.get("pronto"))) return out;
        UUID novo = (UUID) out.get("roteiroId");
        db.update("UPDATE roteiro_modelo SET status='PROJETO',projeto_id=? WHERE id=?", projeto, novo);
        db.update("UPDATE approval_request SET status='EXPIRED' WHERE project_id=? AND kind IN ('SCRIPT','VIDEO') AND status='PENDING'", projeto);
        try {
            var brief = (com.fasterxml.jackson.databind.node.ObjectNode) json.readTree(db.queryForObject("SELECT coalesce(brief,'{}'::jsonb)::text FROM content_project WHERE id=?", String.class, projeto));
            brief.put("roteiroModeloId", novo.toString());
            @SuppressWarnings("unchecked") var est = (Map<String, Object>) out.get("estilo");
            if (est != null) congelarEstilo(brief, db.queryForMap("SELECT id,slug,titulo,motor,versao,spec::text AS spec FROM animation_preset WHERE slug=? AND ativo AND (dono_id IS NULL OR dono_id=?) ORDER BY dono_id NULLS LAST LIMIT 1", est.get("slug"), usuario), json);
            db.update("UPDATE content_project SET status='LINK_APPROVED',version=version+1,brief=?::jsonb,updated_at=now() WHERE id=?", json.writeValueAsString(brief), projeto);
        } catch (java.io.IOException e) { throw new IllegalStateException(e); }
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'ROTEIRO_REENVIADO')", projeto);
        var tarefa = ScriptTaskController.createFor(db, projeto, "roteiro-reenviado");
        if (tarefa == null) throw new ResponseStatusException(HttpStatus.CONFLICT, "Não consegui abrir a tarefa de roteiro");
        out.put("projetoId", projeto); out.put("reenviado", true);
        return out;
    }
}
