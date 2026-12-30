package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import java.time.LocalTime;
import java.util.*;

/**
 * Comandos de texto do operador pelo WhatsApp (marco 092): pedir sugestões do Radar, transformar uma em vídeo e ver o andamento.
 * Só chega aqui mensagem do contato do operador já autenticado pelo webhook do Pombo. A resposta sai como NOTIFY_ALERT.
 * Nada aqui publica ou gasta sem passar pelas aprovações de sempre: "VIDEO 2" só abre o pedido de aprovação do tema.
 */
@Component
class PomboComandos {
    static final java.util.Set<String> COMANDOS = java.util.Set.of("AJUDA", "RADAR", "VIDEO", "AFILIADO", "DESCARTAR", "STATUS", "LINK", "METRICAS", "RESUMO", "ROTEIRO", "BUSCAR", "CRIAR", "ESTILO", "PUBLICAR", "EVITAR", "CORRIGIR");
    private static final int SUGESTOES = 3, VALIDADE_HORAS = 48, REPETIR_DIAS = 7;
    private final JdbcTemplate db;
    private final ObjectMapper json;
    private final String horaResumo;
    private final ProductController produtos;
    private final RadarController radar;
    private final DesempenhoController desempenho;
    private final ResumoDiarioWorker resumoDiario;
    private final ElencoWhatsapp elencoWhatsapp;
    private final PublicarFluxo publicar;
    private final IdeiaSobDemanda sobDemanda;
    private final org.springframework.transaction.support.TransactionTemplate savepoint;

    PomboComandos(JdbcTemplate db, ObjectMapper json, @Value("${ARARA_RADAR_RESUMO_HORA:}") String horaResumo, ProductController produtos, RadarController radar, DesempenhoController desempenho, ResumoDiarioWorker resumoDiario, ElencoWhatsapp elencoWhatsapp,
                  org.springframework.transaction.PlatformTransactionManager tx, IdeiaSobDemanda sobDemanda, PublicarFluxo publicar) {
        this.publicar = publicar;
        this.sobDemanda = sobDemanda; this.desempenho = desempenho; this.resumoDiario = resumoDiario; this.elencoWhatsapp = elencoWhatsapp;
        this.db = db; this.json = json; this.produtos = produtos; this.radar = radar; this.horaResumo = horaResumo == null ? "" : horaResumo.trim();
        // Comando recusado (link inválido, etapa errada) volta só até o savepoint: o webhook do Pombo segue e responde o motivo.
        this.savepoint = new org.springframework.transaction.support.TransactionTemplate(tx);
        this.savepoint.setPropagationBehavior(org.springframework.transaction.TransactionDefinition.PROPAGATION_NESTED);
    }

    /** O operador é o administrador mais antigo; é com a conta dele que as decisões e os projetos ficam. */
    UUID operador() {
        var r = db.queryForList("SELECT id FROM app_user WHERE role='ADMIN' AND disabled_at IS NULL ORDER BY created_at LIMIT 1", UUID.class);
        return r.isEmpty() ? null : r.getFirst();
    }

    /** Devolve true se o texto era um comando (e já respondeu). */
    boolean tratar(String texto) {
        String[] p = texto.trim().split("\\s+", 2);
        String cmd = p[0].toUpperCase(Locale.ROOT);
        if (!COMANDOS.contains(cmd)) {
            // resposta do menu guiado (CRIAR ATOR); decisão de aprovação nunca é engolida
            if (cmd.equals("APROVAR") || cmd.equals("REJEITAR")) return false;
            UUID op = operador();
            String r = op == null ? null : elencoWhatsapp.conversa(op, texto);
            if (r == null) return false;
            responder(r);
            return true;
        }
        String arg = p.length > 1 ? p[1].trim() : "";
        UUID user = operador();
        if (user == null) { responder("Não encontrei a conta do operador (administrador)."); return true; }
        switch (cmd) {
            case "AJUDA" -> responderPainel(AJUDA);
            case "RADAR" -> responder(sugerir(user, arg.isBlank() ? null : arg));
            case "VIDEO" -> responder(virarVideo(user, arg));
            case "AFILIADO" -> responder(linkAfiliado(user, arg));
            case "DESCARTAR" -> responder(descartar(user, arg));
            case "LINK" -> responder(registrarLink(user, arg));
            case "METRICAS" -> metricas(user, arg);
            case "ROTEIRO" -> responder(elencoWhatsapp.roteiro(user, arg));
            case "BUSCAR" -> responder(elencoWhatsapp.buscar(user, arg));
            case "ESTILO" -> responder(elencoWhatsapp.estilo(user, arg));
            case "PUBLICAR" -> responder(publicar.publicar(user, arg));
            case "EVITAR" -> responder(publicar.evitar(user, arg));
            case "CORRIGIR" -> responder(publicar.corrigir(user, arg));
            case "CRIAR" -> responder(elencoWhatsapp.criarAtor(user, arg));
            case "RESUMO" -> {
                var hoje = java.time.LocalDate.now(java.time.ZoneId.of("America/Sao_Paulo"));
                String nome = db.queryForList("SELECT nome FROM app_user WHERE id=?", String.class, user).stream().findFirst().orElse("");
                var d = resumoDiario.dados(user, hoje);
                responder((boolean) d.get("temNovidade") ? resumoDiario.texto(nome, d, hoje) : "Nada de novo hoje para o resumo (teste com METRICAS ou STATUS).");
            }
            default -> responderPainel(status(user));
        }
        return true;
    }

    /** Aviso ao operador quando a busca do Radar termina: os 3 melhores, numerados (AFILIADO n vale para esta lista). */
    void avisarColeta() {
        UUID user = operador();
        if (user != null) responder("Busca do Radar terminada.\n\n" + sugerir(user, null));
    }

    static final String AJUDA = """
        Comandos:
        RADAR - 3 produtos novos do Radar
        RADAR cozinha - só do nicho que tiver esse nome
        VIDEO 2 - cria o vídeo do produto 2 e pede a aprovação do tema
        VIDEO produto | ideia - cria um vídeo do zero, sem Radar (ex.: VIDEO alicate de cutícula | fofoca no bar)
        AFILIADO 2 - gera o seu link de afiliado do produto 2
        DESCARTAR 2 - tira o produto 2 da lista
        STATUS - o que está andando e o que espera você
        RESUMO - o resumo do dia, agora
        ROTEIRO - o modelo de roteiro (atores, voz, cenário e cenas); preencha e mande de volta com ROTEIRO
        BUSCAR ATORES / BUSCAR DUBLADORES / BUSCAR CENARIOS / BUSCAR ESTILOS - o que já existe
        ESTILO <código do projeto> <estilo> - troca o estilo da animação (2D, 3D ou 2.5D) de um projeto
        PUBLICAR <código> - como cada rede está; PUBLICAR <código> tiktok - pede a aprovação da publicação nessa rede
        EVITAR <código> <rede> - cancela o pedido daquela rede
        CORRIGIR <código> <rede> THUMB|DESCRICAO <o que mudar> - refaz a thumb ou o texto e pede a aprovação de novo
        (redes: shorts, reels, story, facebook, tiktok, kwai)
        CRIAR ATOR - cria um ator (3D, 2.5D, 2D ou IA) por um menu
        METRICAS - desempenho dos últimos 7 dias, com o PDF (METRICAS 30 para 30 dias)
        LINK https://... - registra o link de afiliado do projeto que espera o link
        Para decidir um pedido: APROVAR <código> ou REJEITAR <código>.""";

    /** As melhores notas que o operador ainda não decidiu e que não foram sugeridas na última semana. */
    String sugerir(UUID user, String nicho) {
        String busca = nicho == null ? null : "%" + nicho.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%";
        var itens = db.queryForList("""
            SELECT p.id,p.nome,p.marketplace,p.url,p.preco,p.avaliacao,p.vendas,p.comissao_pct,p.comissao_origem,p.score,n.nome AS nicho
            FROM radar_product p LEFT JOIN radar_niche n ON n.id=p.nicho_id
            WHERE NOT EXISTS (SELECT 1 FROM radar_decision d WHERE d.user_id=? AND d.product_id=p.id)
              AND NOT EXISTS (SELECT 1 FROM whatsapp_sugestao s WHERE s.user_id=? AND s.product_id=p.id AND s.criado_em>now()-make_interval(days=>?))
              AND (?::text IS NULL OR n.nome ILIKE ? OR n.slug ILIKE ?)""" + RadarPreferenciaController.FILTRO + """
            ORDER BY p.score DESC NULLS LAST,p.ultimo_visto DESC LIMIT ?""", user, user, REPETIR_DIAS, busca, busca, busca, user, SUGESTOES);
        if (itens.isEmpty()) return nicho == null ? "Não há produtos novos no Radar agora." : "Não achei produtos novos no nicho \"" + cortar(nicho, 40) + "\".";
        UUID lote = UUID.randomUUID();
        var t = new StringBuilder("Radar: " + itens.size() + " produto(s) novo(s)\n");
        int n = 1;
        for (var i : itens) {
            db.update("INSERT INTO whatsapp_sugestao(user_id,lote,numero,product_id) VALUES(?,?,?,?)", user, lote, n, i.get("id"));
            t.append('\n').append(n).append(") ").append(cortar((String) i.get("nome"), 90)).append('\n').append("   ").append(linha(i)).append('\n');
            String ganho = comissao(i);
            if (ganho != null) t.append("   ").append(ganho).append('\n');
            t.append("   ").append(i.get("url")).append('\n');
            n++;
        }
        t.append("\nResponda AFILIADO <número> para o seu link de afiliado, VIDEO <número> para criar o vídeo ou DESCARTAR <número>.");
        return t.toString();
    }

    private static String linha(Map<String, Object> i) {
        var s = new StringJoiner(" · ");
        if (i.get("marketplace") != null) s.add(String.valueOf(i.get("marketplace")));
        if (i.get("preco") != null) s.add("R$ " + String.format(Locale.US, "%.2f", ((Number) i.get("preco")).doubleValue()).replace('.', ','));
        if (i.get("avaliacao") != null) s.add("nota " + i.get("avaliacao"));
        if (i.get("nicho") != null) s.add(String.valueOf(i.get("nicho")));
        return s.toString();
    }

    /** "💰 comissão R$ 3,44 (3%)", ou "💰 comissão ≈ R$ 7,73 (8%, estimada)" quando vem da tabela da Amazon. Null sem dado. */
    static String comissao(Map<String, Object> i) {
        if (i.get("comissao_pct") == null) return null;
        double pct = ((Number) i.get("comissao_pct")).doubleValue();
        boolean est = "TABELA".equals(i.get("comissao_origem"));
        String p = (pct == Math.rint(pct) ? String.valueOf((long) pct) : String.valueOf(pct).replace('.', ',')) + "%";
        if (i.get("preco") == null) return "💰 comissão " + p + (est ? " (estimada)" : "");
        double v = ((Number) i.get("preco")).doubleValue() * pct / 100;
        return "💰 comissão " + (est ? "≈ " : "") + "R$ " + String.format(Locale.US, "%.2f", v).replace('.', ',') + " (" + p + (est ? ", estimada" : "") + ")";
    }

    /** AFILIADO n: gera o link de afiliado do operador para o produto n da última lista e marca o produto como aprovado. */
    String linkAfiliado(UUID user, String arg) {
        var item = doLote(user, arg);
        if (item == null) return "Não achei esse número na última lista (ou ela passou de 48 h). Mande RADAR para ver sugestões novas.";
        UUID produto = (UUID) item.get("product_id");
        String url = db.queryForObject("SELECT url FROM radar_product WHERE id=?", String.class, produto);
        Map<String, Object> r;
        try { r = radar.gerarLink(user, url); }
        catch (org.springframework.web.server.ResponseStatusException e) {
            String m = e.getReason() == null ? "não consegui gerar o link agora" : e.getReason().replace("SEM_CREDENCIAL: ", "");
            return "Sem link de afiliado: " + m + ".\nLink normal: " + url;
        }
        db.update("""
            INSERT INTO radar_decision(user_id,product_id,status) VALUES(?,?,'APROVADO')
            ON CONFLICT (user_id,product_id) DO UPDATE SET status=CASE WHEN radar_decision.status='VIROU_VIDEO' THEN radar_decision.status ELSE 'APROVADO' END,
              decidido_em=now()""", user, produto);
        return "Seu link de afiliado: " + cortar((String) item.get("nome"), 70) + "\n" + r.get("url");
    }

    private Map<String, Object> doLote(UUID user, String arg) {
        int n;
        try { n = Integer.parseInt(arg.trim()); } catch (NumberFormatException e) { return null; }
        var r = db.queryForList("""
            SELECT s.product_id,p.nome FROM whatsapp_sugestao s JOIN radar_product p ON p.id=s.product_id
            WHERE s.user_id=? AND s.numero=? AND s.lote=(SELECT lote FROM whatsapp_sugestao WHERE user_id=? ORDER BY criado_em DESC,id DESC LIMIT 1)
              AND s.criado_em>now()-make_interval(hours=>?)""", user, n, user, VALIDADE_HORAS);
        return r.isEmpty() ? null : r.getFirst();
    }

    String virarVideo(UUID user, String arg) {
        if (arg.contains("\n") || arg.toLowerCase(Locale.ROOT).contains("atores:")) return elencoWhatsapp.roteiro(user, "Vídeo sobre " + arg.strip().replaceFirst("(?i)^(v[ií]deo\\s+)?sobre\\s+", ""));
        if (!arg.isBlank() && !arg.strip().matches("\\d+")) return videoLivre(user, arg.strip());
        var item = doLote(user, arg);
        if (item == null) return "Não achei esse número na última lista (ou ela passou de 48 h). Mande RADAR para ver sugestões novas.";
        UUID produto = (UUID) item.get("product_id");
        var ja = db.queryForList("SELECT projeto_id FROM radar_decision WHERE user_id=? AND product_id=? AND projeto_id IS NOT NULL", user, produto);
        if (!ja.isEmpty()) return "Esse produto já virou vídeo. Veja o andamento com STATUS.";
        String nome = ((String) item.get("nome")).strip();
        UUID projeto = criarVideo(user, produto, nome);
        if (projeto == null) return "Não consegui criar o projeto agora. Tente de novo em instantes.";
        boolean espera = !db.queryForList("SELECT 1 FROM content_project WHERE id=? AND status='DRAFT'", projeto).isEmpty();
        return "Projeto criado: " + cortar(nome, 70) + (espera
            ? "\nEstou criando a ideia do vídeo olhando a foto do produto. O pedido de aprovação do tema chega em até 4 minutos."
            : "\nVocê vai receber o pedido de aprovação do tema logo em seguida.");
    }

    /** VIDEO produto | ideia (ou só VIDEO ideia): vídeo do zero, sem Radar. O resto da esteira (tema, produto, link, roteiro) é o de sempre. */
    String videoLivre(UUID user, String arg) {
        String produto, ideia;
        int i = arg.indexOf('|');
        if (i >= 0) { produto = arg.substring(0, i).strip(); ideia = arg.substring(i + 1).strip(); }
        else { produto = arg; ideia = arg; }
        if (produto.length() < 2 || ideia.length() < 4)
            return "Use: VIDEO produto | ideia (ex.: VIDEO alicate de cutícula | fofoca no bar). Para um produto do Radar: VIDEO 2.";
        produto = cortar(produto, 120); ideia = cortar(ideia, 300);
        String topic = cortar(i >= 0 ? produto + " — " + ideia : ideia, 500);
        if (!db.queryForList("SELECT 1 FROM content_project WHERE owner_id=? AND topic=? AND created_at>now()-interval '10 minutes'", user, topic).isEmpty())
            return "Esse vídeo acabou de ser criado. Veja o andamento com STATUS.";
        var brief = json.createObjectNode();
        brief.put("produto", produto); brief.put("uso", cortar("Mostrar o uso real no dia a dia, resolvendo o problema", 300)); brief.put("ideia", ideia);
        brief.put("tom", "caotico"); brief.put("formato", "9:16"); brief.put("duracao", 30); brief.put("preset", "padrao");
        UUID id = UUID.randomUUID();
        try {
            db.update("INSERT INTO content_project(id,topic,status,script_briefing,brief,origin,owner_id) VALUES(?,?,'DRAFT',?,?::jsonb,'AFILIADO',?)",
                id, topic, cortar("Ideia: " + ideia + ". Tom: caotico.", 600), json.writeValueAsString(brief), user);
        } catch (Exception e) { return "Não consegui criar o projeto agora. Tente de novo em instantes."; }
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PROJECT_CREATED')", id);
        ProjectController.abrirAprovacaoTema(db, id);
        return "Projeto criado: " + cortar(topic, 90) + "\nVocê vai receber o pedido de aprovação do tema logo em seguida. Nada é gasto até você escolher o estilo do vídeo.";
    }

    /** Cria o projeto (rascunho) do produto e abre a aprovação do tema. Nada é gasto: o crédito só sai quando o preset é escolhido.
     *  Sem ideia gerada e com a geração ligada, o projeto espera a ideia (até IdeiaSobDemanda.PRAZO_S) antes de abrir a aprovação. Null se falhar. */
    UUID criarVideo(UUID user, UUID produto, String nome) {
        String produtoNome = cortar(nome, 120);
        var brief = json.createObjectNode();
        String uso = cortar("Mostrar o uso real de " + produtoNome + " no dia a dia, resolvendo o problema que ele resolve", 300);
        String ideia = IdeiaSobDemanda.IDEIA_PADRAO;
        var gerada = db.queryForList("SELECT uso,ideia FROM radar_product WHERE id=? AND ideia IS NOT NULL AND uso IS NOT NULL", produto);
        boolean espera = false;
        if (!gerada.isEmpty()) { uso = cortar((String) gerada.getFirst().get("uso"), 300); ideia = cortar((String) gerada.getFirst().get("ideia"), 300); }
        else espera = sobDemanda.vale(produto);
        brief.put("produto", produtoNome); brief.put("uso", uso); brief.put("ideia", ideia);
        brief.put("tom", "caotico"); brief.put("formato", "9:16"); brief.put("duracao", 30); brief.put("preset", "padrao");
        if (espera) brief.put("aguardaIdeia", true);
        UUID id = UUID.randomUUID();
        try {
            String topic = cortar(produtoNome + " — " + ideia, 500);
            String briefing = cortar("Uso real: " + uso + ". Ideia: " + ideia + ". Tom: caotico.", 600);
            db.update("INSERT INTO content_project(id,topic,status,script_briefing,brief,origin,owner_id) VALUES(?,?,'DRAFT',?,?::jsonb,'AFILIADO',?)", id, topic, briefing, json.writeValueAsString(brief), user);
        } catch (Exception e) { return null; }
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PROJECT_CREATED')", id);
        db.update("""
            INSERT INTO radar_decision(user_id,product_id,status,projeto_id) VALUES(?,?,'VIROU_VIDEO',?)
            ON CONFLICT (user_id,product_id) DO UPDATE SET status='VIROU_VIDEO',projeto_id=EXCLUDED.projeto_id,decidido_em=now()""", user, produto, id);
        if (espera) db.update("UPDATE radar_product SET ideia_pedida_em=now() WHERE id=?", produto);
        else ProjectController.abrirAprovacaoTema(db, id);
        return id;
    }

    String descartar(UUID user, String arg) {
        var item = doLote(user, arg);
        if (item == null) return "Não achei esse número na última lista. Mande RADAR para ver sugestões novas.";
        db.update("""
            INSERT INTO radar_decision(user_id,product_id,status) VALUES(?,?,'DESCARTADO')
            ON CONFLICT (user_id,product_id) DO UPDATE SET status='DESCARTADO',projeto_id=NULL,decidido_em=now()
            WHERE radar_decision.status<>'VIROU_VIDEO'""", user, item.get("product_id"));
        return "Descartado: " + cortar((String) item.get("nome"), 70);
    }

    /** Produto aprovado → o operador cola o link de afiliado; o pedido de aprovação do link segue como no painel. */
    private static final java.util.regex.Pattern PRODUTO_SHOPEE = java.util.regex.Pattern.compile("(?i)(/product/\\d+/\\d+|-i\\.\\d+\\.\\d+)");

    /** Link de PRODUTO comum (Shopee ou Amazon sem tag): ainda não é de afiliado de ninguém, então a plataforma gera o do dono. */
    static boolean produtoSemAfiliado(String url) {
        String loja = Afiliados.lojaDaUrl(url);
        if (loja == null) return false;
        String host;
        try { host = java.net.URI.create(url).getHost().toLowerCase(Locale.ROOT); } catch (RuntimeException e) { return false; }
        if ("SHOPEE".equals(loja)) return !host.equals("s.shopee.com.br") && !host.equals("shope.ee") && PRODUTO_SHOPEE.matcher(url).find();
        if ("AMAZON".equals(loja)) return host.endsWith("amazon.com.br") && !url.toLowerCase(Locale.ROOT).contains("tag=");
        return false;
    }

    String registrarLink(UUID user, String url) {
        boolean gerado = false;
        if (produtoSemAfiliado(url.trim())) {
            try { url = (String) radar.gerarLink(user, url.trim()).get("url"); gerado = true; }
            catch (org.springframework.web.server.ResponseStatusException e) {
                String m = e.getReason() == null ? "não consegui gerar o link agora" : e.getReason().replace("SEM_CREDENCIAL: ", "");
                return "Esse é o link do produto, não o de afiliado, e eu não consegui gerar o seu: " + m + ".";
            }
        }
        var proj = db.queryForList("SELECT id,version,topic FROM content_project WHERE owner_id=? AND status='PRODUCT_APPROVED' AND archived_at IS NULL ORDER BY updated_at DESC LIMIT 2", user);
        if (proj.isEmpty()) return gerado
            ? "Seu link de afiliado:\n" + url + "\n\nNenhum projeto está esperando o link agora. Quando ele chegar nessa etapa, mande LINK com o link do produto de novo (ou este link)."
            : "Nenhum projeto está esperando o link agora. Veja STATUS.";
        if (proj.size() > 1) return "Há mais de um projeto esperando link. Registre o link pelo painel para não trocar de produto.";
        var p = proj.getFirst(); UUID id = (UUID) p.get("id");
        var cand = db.queryForList("SELECT id FROM product_candidate WHERE project_id=? AND superseded_approval_id IS NULL", UUID.class, id);
        if (cand.size() != 1) return "Não achei o produto aprovado desse projeto. Use o painel.";
        try {
            var link = new ProductController.Link(url.trim(), cand.getFirst(), ((Number) p.get("version")).intValue());
            savepoint.executeWithoutResult(st -> produtos.link(id, link));
        } catch (org.springframework.web.server.ResponseStatusException e) {
            return "Link recusado: " + (e.getReason() == null ? "confira o endereço (precisa ser https)" : e.getReason());
        }
        return (gerado ? "Gerei o seu link de afiliado:\n" + url + "\n\n" : "") + "Link registrado. Você vai receber o pedido de aprovação do link logo em seguida.";
    }

    /** Projeto que nasceu de um produto do Radar já tem nome, preço e endereço: vira o candidato, para aprovação sua. */
    void candidatoDoRadar(UUID projeto) {
        var r = db.queryForList("SELECT p.nome,p.url,p.preco FROM radar_decision d JOIN radar_product p ON p.id=d.product_id WHERE d.projeto_id=?", projeto);
        if (r.isEmpty()) return;
        var i = r.getFirst();
        String preco = i.get("preco") == null ? null : "R$ " + String.format(Locale.US, "%.2f", ((Number) i.get("preco")).doubleValue()).replace('.', ',');
        String url = (String) i.get("url");
        produtos.candidate(projeto, new ProductController.Candidate(cortar((String) i.get("nome"), 300), url, preco, "Não verificado: dados do Radar", url));
    }

    /**
     * Produto aprovado: o próximo passo é o link de afiliado. Se o dono tem o programa da loja ligado, o link sai sozinho e o pedido de
     * aprovação do link segue; senão, o WhatsApp avisa o que falta e como mandar (antes, o projeto ficava parado sem ninguém saber).
     */
    void aoAprovarProduto(UUID projeto) {
        try {
            var p = db.queryForList("SELECT p.owner_id,c.product_url FROM content_project p JOIN product_candidate c ON c.project_id=p.id AND c.superseded_approval_id IS NULL WHERE p.id=? AND p.status='PRODUCT_APPROVED' AND NOT EXISTS (SELECT 1 FROM affiliate_link l WHERE l.project_id=p.id)", projeto);
            if (p.isEmpty() || p.getFirst().get("owner_id") == null) return;
            UUID dono = (UUID) p.getFirst().get("owner_id");
            String url = (String) p.getFirst().get("product_url");
            String codigo = projeto.toString().substring(0, 8);
            String motivo = null;
            if (produtoSemAfiliado(url)) {
                String r = registrarLink(dono, url);
                if (r.startsWith("Gerei") || r.startsWith("Link registrado")) { responder("🔗 Projeto " + codigo + ": " + r); return; }
                motivo = r;
            }
            responder("🔗 Projeto " + codigo + ": produto aprovado, falta o link de afiliado." + (motivo == null ? "" : "\n" + motivo)
                + "\n\nMande: LINK <seu link de afiliado do produto>\nProduto: " + url
                + "\n(Se você cadastrar o seu ID em Integrações → Afiliados, eu gero o link sozinho nas próximas vezes.)");
        } catch (RuntimeException e) {
            responder("🔗 Produto aprovado, mas não consegui preparar o link sozinho. Mande: LINK <seu link de afiliado do produto> ou veja o projeto no painel.");
        }
    }

    /** METRICAS [dias]: números por rede e o PDF do relatório, como mensagem nova com anexo. */
    void metricas(UUID user, String arg) {
        int dias = 7;
        if (!arg.isBlank()) {
            try { dias = Integer.parseInt(arg.strip().split("\\s+")[0]); } catch (NumberFormatException e) { responder("Use METRICAS ou METRICAS 30 (de 1 a 90 dias)."); return; }
            if (dias < 1 || dias > 90) { responder("Use METRICAS ou METRICAS 30 (de 1 a 90 dias)."); return; }
        }
        var d = desempenho.calcular(user, dias);
        String texto = DesempenhoController.resumoTexto(d, dias);
        try {
            String nome = db.queryForList("SELECT nome FROM app_user WHERE id=?", String.class, user).stream().findFirst().orElse("");
            byte[] pdf = RelatorioPdf.gerar(nome == null ? "" : nome, d);
            db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_ALERT',?,jsonb_build_object('text',?::text,'anexo_nome',?::text,'anexo_tipo','application/pdf','anexo_b64',?::text))",
                UUID.randomUUID(), "wa-metricas:" + UUID.randomUUID(), texto, "relatorio-arara-" + java.time.LocalDate.now(java.time.ZoneId.of("America/Sao_Paulo")) + ".pdf",
                java.util.Base64.getEncoder().encodeToString(pdf));
        } catch (java.io.IOException e) { responder(texto); }
    }

    String status(UUID user) {
        var projetos = db.queryForList("SELECT id,status,topic FROM content_project WHERE owner_id=? AND archived_at IS NULL ORDER BY updated_at DESC", user);
        if (projetos.isEmpty()) return "Nenhum projeto ativo. Mande RADAR para começar.";
        var esperando = new StringJoiner("\n"); var andando = new StringJoiner("\n");
        int mostrados = 0, omitidos = 0;
        for (var p : projetos) {
            String s = (String) p.get("status");
            String rotulo = ROTULO.get(s);
            if (rotulo == null) continue;
            var grupo = s.startsWith("WAITING_") ? esperando : andando;
            if (mostrados >= 12) { omitidos++; continue; }
            mostrados++;
            String tema = cortar(String.valueOf(p.get("topic")).replaceAll("\\s+", " ").split(" — ")[0], 40);
            String linha = "• " + p.get("id").toString().substring(0, 8) + " · " + tema + " — " + rotulo;
            if ("VIDEO_APPROVED".equals(s)) linha += publicacoes((UUID) p.get("id"));
            grupo.add(linha);
        }
        var t = new StringBuilder();
        if (esperando.length() > 0) t.append("Esperando você:\n").append(esperando).append('\n');
        if (andando.length() > 0) t.append(t.length() > 0 ? "\n" : "").append("Andando:\n").append(andando);
        if (omitidos > 0) t.append("\n… e mais ").append(omitidos).append(" no painel.");
        return t.length() == 0 ? "Nada esperando você agora." : t.toString().strip();
    }

    /** Situação das redes de um vídeo pronto: o que já tem pedido, e como publicar o resto. */
    private String publicacoes(UUID projeto) {
        var r = db.queryForList("""
            SELECT x.destination,x.state FROM publication x WHERE x.package_id=(SELECT id FROM production_package WHERE project_id=? ORDER BY version DESC LIMIT 1) ORDER BY x.destination""", projeto);
        if (r.isEmpty()) return "\n   ↳ sem publicação pedida: PUBLICAR " + projeto.toString().substring(0, 8) + " <rede>";
        var sb = new StringJoiner(", ");
        for (var x : r) sb.add(PublicarFluxo.CURTO.getOrDefault((String) x.get("destination"), (String) x.get("destination")) + " " + switch ((String) x.get("state")) {
            case "WAITING_APPROVAL" -> "espera seu APROVAR"; case "APPROVED" -> "aprovada"; case "PUBLISHED" -> "publicada ✅";
            case "REJECTED" -> "recusada"; case "REHEARSED" -> "ensaio"; case "PUBLISHING" -> "publicando"; default -> "confira"; });
        return "\n   ↳ " + sb;
    }

    private static final Map<String, String> ROTULO = Map.ofEntries(
        Map.entry("WAITING_TOPIC_APPROVAL", "tema para aprovar"), Map.entry("WAITING_PRODUCT_APPROVAL", "produto para aprovar"),
        Map.entry("WAITING_LINK_APPROVAL", "link para aprovar"), Map.entry("WAITING_SCRIPT_APPROVAL", "roteiro para aprovar"),
        Map.entry("WAITING_VIDEO_APPROVAL", "vídeo para aprovar"), Map.entry("TOPIC_APPROVED", "buscando produto"),
        Map.entry("PRODUCT_APPROVED", "gerando link"), Map.entry("LINK_APPROVED", "escrevendo roteiro"),
        Map.entry("SCRIPT_APPROVED", "criando a cena e o vídeo"), Map.entry("VIDEO_APPROVED", "vídeo pronto"));

    private static String cortar(String s, int max) { return s == null ? "" : s.length() <= max ? s : s.substring(0, max - 1) + "…"; }

    /** Resposta como mensagem própria: nada a sobrescreve (lista do Radar, link gerado, roteiro lido, menu). */
    void responder(String texto) {
        db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_ALERT',?,jsonb_build_object('text',?::text))", UUID.randomUUID(), "wa-resp:" + UUID.randomUUID(), texto);
    }

    /** Resposta de andamento (STATUS, AJUDA): vai para o painel que se atualiza sozinho. */
    void responderPainel(String texto) {
        db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_ALERT',?,jsonb_build_object('text',?::text,'painel','true'))", UUID.randomUUID(), "wa-resp:" + UUID.randomUUID(), texto);
    }

    /** Resumo diário: na hora configurada (HH:mm), uma vez por dia. Vazio = desligado. */
    @Scheduled(fixedDelay = 60_000, initialDelayString = "${ARARA_RADAR_RESUMO_INICIO_MS:30000}")
    void resumoDiario() {
        if (horaResumo.isEmpty()) return;
        LocalTime alvo;
        try { alvo = LocalTime.parse(horaResumo); } catch (Exception e) { return; }
        if (LocalTime.now().isBefore(alvo)) return;
        if (db.update("INSERT INTO whatsapp_resumo(dia) VALUES(current_date) ON CONFLICT DO NOTHING") == 0) return;
        UUID user = operador();
        if (user == null) return;
        responder("Bom dia! " + sugerir(user, null));
    }
}
