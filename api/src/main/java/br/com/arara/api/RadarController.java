package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.math.BigDecimal;
import java.util.*;

/**
 * Radar de produtos (marco 060). O worker de pesquisa grava por /api/v1/radar (só token de serviço: o filtro nega
 * sessão de usuário nesse prefixo); o painel lê e decide por /api/v1/dashboard/radar. Nada aqui publica ou aprova vídeo.
 */
@RestController
class RadarController {
    private final JdbcTemplate db;
    private final ObjectMapper json;
    private final RadarLimpeza limpeza;
    private final Acesso acesso;
    private final Afiliados afiliados;
    private final IdeiaSobDemanda sobDemanda;
    RadarController(JdbcTemplate db, ObjectMapper json, RadarLimpeza limpeza, Acesso acesso, Afiliados afiliados, IdeiaSobDemanda sobDemanda) {
        this.sobDemanda = sobDemanda; this.db = db; this.json = json; this.limpeza = limpeza; this.acesso = acesso; this.afiliados = afiliados;
    }
    private void radar(Principal p) { acesso.exigirFrente(p, "RADAR"); }

    private static final String JSON_OBJ_MAX = "Objeto JSON grande demais";

    private String objeto(JsonNode n, int max) throws Exception {
        if (n == null || n.isNull()) return "{}";
        if (!n.isObject() && !n.isArray()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Esperado objeto ou lista JSON");
        String s = json.writeValueAsString(n);
        if (s.length() > max) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, JSON_OBJ_MAX);
        return s;
    }

    /** Colunas jsonb chegam como PGobject; o painel quer JSON de verdade. */
    private List<Map<String, Object>> limpar(List<Map<String, Object>> rows) {
        for (var r : rows) for (var e : r.entrySet()) if (e.getValue() != null && e.getValue().getClass().getName().equals("org.postgresql.util.PGobject")) {
            try { e.setValue(json.readTree(e.getValue().toString())); } catch (Exception x) { e.setValue(null); }
        }
        return rows;
    }

    // ---------- escrita (serviço) ----------

    record NichoIn(@NotBlank @Pattern(regexp = "[a-z0-9-]{2,60}") String slug, @NotBlank @Size(min = 2, max = 80) String nome,
                   @NotBlank @Pattern(regexp = "SEED|MANUAL|SUGERIDO") String origem, Boolean ativo,
                   @DecimalMin("0") @DecimalMax("9999") BigDecimal score, JsonNode motivos, @Size(max = 300) List<UUID> produtosIds) {}

    /** Cria ou atualiza um nicho pelo slug. Um nicho que o usuário desligou continua desligado quando o worker reenvia. */
    @PutMapping("/api/v1/radar/niches") @Transactional
    Map<String, Object> nicho(@Valid @RequestBody NichoIn in) throws Exception {
        var id = db.queryForObject("""
            INSERT INTO radar_niche(slug,nome,origem,ativo,score,motivos) VALUES(?,?,?,?,?,?::jsonb)
            ON CONFLICT (slug) DO UPDATE SET nome=EXCLUDED.nome,score=EXCLUDED.score,motivos=EXCLUDED.motivos,updated_at=now(),
              origem=CASE WHEN radar_niche.origem='SUGERIDO' THEN EXCLUDED.origem ELSE radar_niche.origem END
            RETURNING id""", UUID.class, in.slug(), in.nome().strip(), in.origem(), in.ativo() == null || in.ativo(), in.score(), in.motivos() == null ? "[]" : objeto(in.motivos(), 4000));
        if (in.produtosIds() != null && "SUGERIDO".equals(in.origem())) {   // o grupo sugerido leva seus produtos: filtro e contagem passam a funcionar
            db.update("UPDATE radar_product SET subnicho_id=NULL WHERE subnicho_id=?", id);
            if (!in.produtosIds().isEmpty())
                db.update("UPDATE radar_product SET subnicho_id=? WHERE id = ANY (?::uuid[])", id, "{" + String.join(",", in.produtosIds().stream().map(UUID::toString).toList()) + "}");
        }
        return Map.of("id", id, "slug", in.slug());
    }

    record RunIn(@NotBlank @Pattern(regexp = "[a-z0-9_-]{2,40}") String fonte, @Pattern(regexp = "[a-z0-9-]{2,60}") String nicho) {}

    @PostMapping("/api/v1/radar/runs") @ResponseStatus(HttpStatus.CREATED)
    Map<String, Object> abrirRun(@Valid @RequestBody RunIn in) {
        UUID nicho = null;
        if (in.nicho() != null) {
            var rows = db.queryForList("SELECT id FROM radar_niche WHERE slug=?", UUID.class, in.nicho());
            if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Nicho não existe");
            nicho = rows.getFirst();
        }
        UUID id = UUID.randomUUID();
        db.update("INSERT INTO radar_run(id,fonte,nicho_id) VALUES(?,?,?)", id, in.fonte(), nicho);
        return Map.of("id", id);
    }

    record FimIn(@NotBlank @Pattern(regexp = "OK|PARCIAL|BLOQUEADO|ERRO") String status, @Min(0) @Max(100000) int itens, @Size(max = 300) String erro) {}

    @PostMapping("/api/v1/radar/runs/{id}/fim")
    Map<String, Object> fecharRun(@PathVariable UUID id, @Valid @RequestBody FimIn in) {
        int n = db.update("UPDATE radar_run SET status=?,itens=?,erro=?,terminou_em=now() WHERE id=? AND status='RODANDO'", in.status(), in.itens(), in.erro(), id);
        if (n == 0) throw new ResponseStatusException(HttpStatus.CONFLICT, "Coleta inexistente ou já encerrada");
        return Map.of("ok", true);
    }

    record SinalIn(@Size(max = 200) String termo, @NotBlank @Size(max = 400) String titulo, @Pattern(regexp = "https://.{1,1000}") String url, JsonNode metricas) {}
    record SinaisIn(@NotNull UUID runId, @NotEmpty @Size(max = 200) List<@Valid SinalIn> itens) {}

    /** Idempotente: o mesmo termo, título e dia na mesma fonte não duplica. */
    @PostMapping("/api/v1/radar/signals") @Transactional
    Map<String, Object> sinais(@Valid @RequestBody SinaisIn in) throws Exception {
        var run = db.queryForList("SELECT fonte FROM radar_run WHERE id=? AND status='RODANDO'", in.runId());
        if (run.isEmpty()) throw new ResponseStatusException(HttpStatus.CONFLICT, "Coleta inexistente ou já encerrada");
        String fonte = (String) run.getFirst().get("fonte");
        int novos = 0; List<UUID> ids = new ArrayList<>();
        for (var s : in.itens()) {
            UUID id = UUID.randomUUID();
            String chave = Sessoes.sha256(fonte + "|" + (s.termo() == null ? "" : s.termo().toLowerCase()) + "|" + s.titulo().toLowerCase().strip() + "|" + java.time.LocalDate.now());
            int n = db.update("INSERT INTO radar_signal(id,run_id,fonte,termo,titulo,url,metricas,dedupe_key) VALUES(?,?,?,?,?,?,?::jsonb,?) ON CONFLICT (dedupe_key) DO NOTHING",
                id, in.runId(), fonte, s.termo(), s.titulo().strip(), s.url(), objeto(s.metricas(), 4000), chave);
            if (n == 1) { novos++; ids.add(id); }
        }
        return Map.of("recebidos", in.itens().size(), "novos", novos, "ids", ids);
    }

    record ProdutoIn(@Pattern(regexp = "[a-z0-9-]{2,60}") String nicho, @NotBlank @Size(min = 2, max = 200) String nome,
                     @NotBlank @Pattern(regexp = "SHOPEE|MERCADO_LIVRE|AMAZON|OUTRO") String marketplace,
                     @NotBlank @Pattern(regexp = "https://.{1,990}") String url,
                     @DecimalMin("0") BigDecimal preco, @DecimalMin("0") @DecimalMax("5") BigDecimal avaliacao, @Min(0) Integer vendas,
                     @DecimalMin("0") @DecimalMax("100") BigDecimal comissaoPct, @Pattern(regexp = "API|CENTRAL|TABELA") String comissaoOrigem,
                     @Pattern(regexp = "https://.{1,990}") String imagemUrl,
                     @NotNull @DecimalMin("0") @DecimalMax("100") BigDecimal score, JsonNode scoreDetalhe, List<UUID> sinaisIds) {}

    /** Upsert por marketplace+url. Reenviar atualiza preço, score e visto; o status decidido pelo operador é preservado. */
    @PutMapping("/api/v1/radar/products") @Transactional
    Map<String, Object> produto(@Valid @RequestBody ProdutoIn in) throws Exception {
        UUID nicho = null;
        if (in.nicho() != null) {
            var rows = db.queryForList("SELECT id FROM radar_niche WHERE slug=?", UUID.class, in.nicho());
            if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Nicho não existe");
            nicho = rows.getFirst();
        }
        String sinais = "{" + (in.sinaisIds() == null ? "" : String.join(",", in.sinaisIds().stream().limit(50).map(UUID::toString).toList())) + "}";
        var r = db.queryForMap("""
            INSERT INTO radar_product(nicho_id,nome,marketplace,url,preco,avaliacao,vendas,comissao_pct,comissao_origem,imagem_url,score,score_detalhe,sinais_ids)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?::jsonb,?::uuid[])
            ON CONFLICT (marketplace,url) DO UPDATE SET nicho_id=COALESCE(EXCLUDED.nicho_id,radar_product.nicho_id),nome=EXCLUDED.nome,
              preco=EXCLUDED.preco,avaliacao=EXCLUDED.avaliacao,vendas=EXCLUDED.vendas,comissao_pct=EXCLUDED.comissao_pct,comissao_origem=EXCLUDED.comissao_origem,
              imagem_url=EXCLUDED.imagem_url,score=EXCLUDED.score,score_detalhe=EXCLUDED.score_detalhe,
              sinais_ids=(SELECT COALESCE(array_agg(DISTINCT x),'{}') FROM unnest(radar_product.sinais_ids || EXCLUDED.sinais_ids) x),ultimo_visto=now()
            RETURNING id,status,(xmax=0) AS novo""", nicho, in.nome().strip(), in.marketplace(), in.url(), in.preco(), in.avaliacao(), in.vendas, in.comissaoPct,
            in.comissaoPct() == null ? null : in.comissaoOrigem() == null ? "API" : in.comissaoOrigem(), in.imagemUrl, in.score(), objeto(in.scoreDetalhe(), 4000), sinais);
        return Map.of("id", r.get("id"), "status", r.get("status"), "novo", r.get("novo"));
    }

    /** Produtos bons ainda sem ideia de vídeo (com foto), os de maior nota primeiro. O worker gera a ideia olhando a foto. */
    /**
     * A coleta pela API da Shopee (host) usa a credencial que o operador cadastrou em Integrações → Afiliados, em vez do .env.
     * Só o serviço lê; `presenca=true` responde sem entregar o segredo. O valor nunca é registrado em log.
     */
    @GetMapping("/api/v1/radar/credenciais/shopee")
    Map<String, Object> credencialShopee(@RequestAttribute(Principal.ATRIBUTO) Principal who, @RequestParam(defaultValue = "false") boolean presenca) {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        var op = db.queryForList("SELECT id FROM app_user WHERE role='ADMIN' AND disabled_at IS NULL ORDER BY created_at LIMIT 1", UUID.class);
        var campos = op.isEmpty() ? null : afiliados.campos(op.getFirst(), "SHOPEE");
        if (campos == null || campos.get("appId") == null || campos.get("secret") == null) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Sem credencial da Shopee cadastrada");
        return presenca ? Map.of("existe", true) : Map.of("appId", campos.get("appId"), "secret", campos.get("secret"));
    }

    @GetMapping("/api/v1/radar/ideias/pendentes")
    Map<String, Object> ideiasPendentes(@RequestParam(defaultValue = "8") int limite, @RequestParam(defaultValue = "false") boolean urgentes) {
        int n = Math.max(1, Math.min(limite, 30));
        // Primeiro quem alguém pediu (VIDEO n) e depois quem foi sugerido nas últimas 48 h; o resto, por pontuação.
        // "urgentes" devolve só os dois primeiros grupos (fila rápida do worker).
        return Map.of("items", db.queryForList("""
            SELECT p.id,p.nome,p.marketplace,p.url,p.preco,p.imagem_url AS "imagemUrl",n.nome AS nicho
            FROM radar_product p LEFT JOIN radar_niche n ON n.id=p.nicho_id
            WHERE p.ideia IS NULL AND p.imagem_url IS NOT NULL AND (p.ideia_pedida_em IS NOT NULL OR p.score>0 AND p.ultimo_visto>now()-interval '7 days')
              AND (NOT ? OR p.ideia_pedida_em>now()-interval '10 minutes' OR EXISTS(SELECT 1 FROM whatsapp_sugestao s WHERE s.product_id=p.id AND s.criado_em>now()-interval '48 hours'))
            ORDER BY (p.ideia_pedida_em>now()-interval '10 minutes') DESC NULLS LAST,
                     EXISTS(SELECT 1 FROM whatsapp_sugestao s WHERE s.product_id=p.id AND s.criado_em>now()-interval '48 hours') DESC,
                     p.score DESC,p.id LIMIT ?""", urgentes, n));
    }

    record IdeiaIn(@jakarta.validation.constraints.NotBlank @jakarta.validation.constraints.Size(min = 10, max = 400) String uso,
                   @jakarta.validation.constraints.NotBlank @jakarta.validation.constraints.Size(min = 10, max = 400) String ideia) {}

    @PutMapping("/api/v1/radar/products/{id}/ideia")
    Map<String, Object> gravarIdeia(@PathVariable UUID id, @Valid @RequestBody IdeiaIn in) {
        int n = db.update("UPDATE radar_product SET uso=?,ideia=?,ideia_em=now() WHERE id=?", in.uso().strip(), in.ideia().strip(), id);
        if (n != 1) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Produto não existe");
        sobDemanda.liberar(id, in.uso().strip(), in.ideia().strip());
        return Map.of("id", id);
    }

    /** Limpeza sob demanda (a agendada roda a cada 30 h); `dias` mínimo 7. */
    @PostMapping("/api/v1/radar/limpeza")
    Map<String, Object> limpeza(@RequestParam(defaultValue = "30") int dias) {
        if (dias < RadarLimpeza.MIN_DIAS || dias > 3650) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "dias entre 7 e 3650");
        return limpeza.limpar(dias);
    }

    // ---------- leitura e decisão (painel) ----------

    private static UUID quem(Principal p) { return p.isService() ? new UUID(0, 0) : p.userId(); }   // o serviço não decide nem acompanha: nunca casa com um usuário

    @GetMapping("/api/v1/dashboard/radar/niches")
    Map<String, Object> nichos(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        radar(who);
        return Map.of("items", limpar(db.queryForList("""
            SELECT n.id,n.slug,n.nome,n.origem,n.ativo,n.score,n.motivos,
              EXISTS(SELECT 1 FROM radar_follow f WHERE f.niche_id=n.id AND f.user_id=?) AS seguindo,
              (SELECT count(*) FROM radar_product p WHERE (CASE WHEN n.origem='SUGERIDO' THEN p.subnicho_id ELSE p.nicho_id END)=n.id) AS produtos
            FROM radar_niche n WHERE n.origem<>'SUGERIDO' OR EXISTS(SELECT 1 FROM radar_follow f WHERE f.niche_id=n.id AND f.user_id=?)
            ORDER BY n.ativo DESC,n.score DESC NULLS LAST,n.nome""", quem(who), quem(who))));
    }

    @GetMapping("/api/v1/dashboard/radar/suggestions")
    Map<String, Object> sugestoes(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        radar(who);
        return Map.of("items", limpar(db.queryForList("""
            SELECT n.id,n.slug,n.nome,n.score,n.motivos,(SELECT count(*) FROM radar_product p WHERE p.subnicho_id=n.id) AS produtos
            FROM radar_niche n WHERE n.origem='SUGERIDO' AND NOT EXISTS(SELECT 1 FROM radar_follow f WHERE f.niche_id=n.id AND f.user_id=?)
            ORDER BY n.score DESC NULLS LAST LIMIT 60""", quem(who))));
    }

    @GetMapping("/api/v1/dashboard/radar/products")
    Map<String, Object> produtos(@RequestParam(required = false) @Pattern(regexp = "[a-z0-9-]{2,60}") String nicho,
                                 @RequestParam(required = false) @Pattern(regexp = "[a-z0-9-]{2,60}") String subnicho,
                                 @RequestParam(required = false) @Pattern(regexp = "NOVO|APROVADO|DESCARTADO|VIROU_VIDEO|ATIVOS") String status,
                                 @RequestParam(required = false) @Pattern(regexp = "amazon_bestsellers|amazon_new_releases|amazon_movers_and_shakers|amazon_br") String lista,
                                 @RequestParam(required = false) @Size(min = 2, max = 60) String q,
                                 @RequestParam(defaultValue = "50") int limit, @RequestParam(defaultValue = "0") int offset,
                                 @RequestParam(defaultValue = "false") boolean todas,
                                 @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        radar(who);
        if (limit < 1 || limit > 200) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "limit entre 1 e 200");
        if (offset < 0 || offset > 100_000) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "offset inválido");
        String busca = q == null ? null : "%" + q.trim().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%";
        String listaJson = lista == null ? null : "[\"" + lista + "\"]";
        // Situação é do usuário: sem decisão = NOVO. Sem filtro, só o que não foi descartado. ATIVOS = aprovados e os que já viraram vídeo.
        String onde = """
            FROM radar_product p LEFT JOIN radar_niche n ON n.id=p.nicho_id LEFT JOIN radar_niche sn ON sn.id=p.subnicho_id
              LEFT JOIN radar_decision d ON d.product_id=p.id AND d.user_id=?
            WHERE (?::text IS NULL OR n.slug=?) AND (?::text IS NULL OR sn.slug=?)
              AND CASE WHEN ?::text IS NULL THEN COALESCE(d.status,'NOVO')<>'DESCARTADO' WHEN ?::text='NOVO' THEN d.status IS NULL
                  WHEN ?::text='ATIVOS' THEN d.status IN ('APROVADO','VIROU_VIDEO') ELSE d.status=?::text END
              AND (?::text IS NULL OR p.nome ILIKE ?) AND (?::text IS NULL OR p.score_detalhe->'listas' @> ?::jsonb)""";
        // Preferências do cliente (lojas, nichos, preço, comissão mínima): valem por padrão; ?todas=true mostra tudo.
        boolean filtrar = !todas && who.userId() != null;
        if (filtrar) onde += RadarPreferenciaController.FILTRO;
        Object[] filtro = filtrar ? new Object[]{quem(who), nicho, nicho, subnicho, subnicho, status, status, status, status, busca, busca, listaJson, listaJson, who.userId()}
                                  : new Object[]{quem(who), nicho, nicho, subnicho, subnicho, status, status, status, status, busca, busca, listaJson, listaJson};
        long total = db.queryForObject("SELECT count(*) " + onde, Long.class, filtro);
        Object[] args = java.util.Arrays.copyOf(filtro, filtro.length + 2);
        args[filtro.length] = limit; args[filtro.length + 1] = offset;
        return Map.of("total", total, "preferencias", filtrar, "items", limpar(db.queryForList("""
            SELECT p.id,p.nome,p.marketplace,p.url,p.preco,p.avaliacao,p.vendas,p.comissao_pct AS "comissaoPct",p.comissao_origem AS "comissaoOrigem",
              round(p.preco*p.comissao_pct/100,2) AS "comissaoValor",p.imagem_url AS "imagemUrl",
              COALESCE(d.status,'NOVO') AS status,d.projeto_id AS "projetoId",p.score,p.score_detalhe AS "scoreDetalhe",p.ultimo_visto AS "ultimoVisto",
              n.slug AS nicho,n.nome AS "nichoNome",sn.slug AS subnicho,sn.nome AS "subnichoNome" """
            + onde + " ORDER BY p.score DESC,p.ultimo_visto DESC,p.id LIMIT ? OFFSET ?", args)));
    }

    @GetMapping("/api/v1/dashboard/radar/runs")
    Map<String, Object> runs(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        radar(who);
        return Map.of("items", db.queryForList("""
            SELECT DISTINCT ON (r.fonte) r.fonte,r.status,r.itens,r.erro,r.iniciado_em AS "iniciadoEm",r.terminou_em AS "terminouEm",n.slug AS nicho
            FROM radar_run r LEFT JOIN radar_niche n ON n.id=r.nicho_id ORDER BY r.fonte,r.iniciado_em DESC"""));
    }

    private static void exigirAdmin(Principal p) {
        if (!p.isService() && !p.isAdmin()) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Só administrador cura os nichos do Radar");
    }

    record DecisaoIn(@NotBlank @Pattern(regexp = "NOVO|APROVADO|DESCARTADO|VIROU_VIDEO") String status, UUID projetoId) {}

    /** Decisão do próprio usuário sobre um produto. NOVO desfaz a decisão. */
    @PostMapping("/api/v1/dashboard/radar/products/{id}/decisao") @Transactional
    Map<String, Object> decidir(@PathVariable UUID id, @Valid @RequestBody DecisaoIn in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        radar(who);
        UUID user = who.exigirUsuario();
        if ("VIROU_VIDEO".equals(in.status()) != (in.projetoId() != null))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "VIROU_VIDEO exige projetoId (e só ele)");
        if (Boolean.FALSE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM radar_product WHERE id=?)", Boolean.class, id)))
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        if (in.projetoId() != null && !Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM content_project WHERE id=? AND (owner_id=? OR (owner_id IS NULL AND ?)))", Boolean.class, in.projetoId(), user, who.isAdmin())))
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Projeto não encontrado");
        if ("NOVO".equals(in.status())) db.update("DELETE FROM radar_decision WHERE user_id=? AND product_id=?", user, id);
        else db.update("""
            INSERT INTO radar_decision(user_id,product_id,status,projeto_id) VALUES(?,?,?,?)
            ON CONFLICT (user_id,product_id) DO UPDATE SET status=EXCLUDED.status,projeto_id=EXCLUDED.projeto_id,decidido_em=now()""", user, id, in.status(), in.projetoId());
        return Map.of("id", id, "status", in.status());
    }

    /**
     * Link de afiliado do próprio usuário para um produto do Radar (marco 112), com as credenciais de Integrações → Afiliados.
     * Registra a decisão APROVADO (sem desfazer VIROU_VIDEO). 409 quando falta a credencial daquela loja.
     */
    @PostMapping("/api/v1/dashboard/radar/products/{id}/link") @Transactional
    Map<String, Object> meuLink(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        radar(who);
        acesso.exigirFrente(who, "LINK");
        UUID user = who.exigirUsuario();
        var rows = db.queryForList("SELECT url FROM radar_product WHERE id=?", id);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var r = gerarLink(user, (String) rows.getFirst().get("url"));
        db.update("""
            INSERT INTO radar_decision(user_id,product_id,status) VALUES(?,?,'APROVADO')
            ON CONFLICT (user_id,product_id) DO UPDATE SET status=CASE WHEN radar_decision.status='VIROU_VIDEO' THEN radar_decision.status ELSE 'APROVADO' END,
              decidido_em=now()""", user, id);
        return r;
    }

    /** {url, conversor, original} do link de afiliado do usuário; 409 com o motivo quando não dá. */
    Map<String, Object> gerarLink(UUID user, String url) {
        String loja = Afiliados.lojaDaUrl(url);
        if (loja == null) throw new ResponseStatusException(HttpStatus.CONFLICT, "Esta loja ainda não tem link de afiliado automático");
        if (afiliados.campos(user, loja) == null)
            throw new ResponseStatusException(HttpStatus.CONFLICT, "SEM_CREDENCIAL: cadastre o seu ID de afiliado em Integrações → Afiliados (" + Afiliados.PROGRAMAS.get(loja).nome() + ")");
        var c = afiliados.converter(user, url);
        if (c == null) throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "Não consegui gerar o link agora: tente de novo em alguns minutos");
        return Map.of("url", c.url(), "conversor", c.conversor(), "original", url);
    }


    record SeguirIn(@NotNull Boolean seguir) {}

    /** Acompanhar um nicho (por usuário). Devolve quantos produtos ele tem, para o painel mostrar o efeito. */
    @PostMapping("/api/v1/dashboard/radar/niches/{id}/seguir") @Transactional
    Map<String, Object> seguir(@PathVariable UUID id, @Valid @RequestBody SeguirIn in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        radar(who);
        UUID user = who.exigirUsuario();
        var rows = db.queryForList("SELECT slug,nome,origem FROM radar_niche WHERE id=?", id);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        if (in.seguir()) db.update("INSERT INTO radar_follow(user_id,niche_id) VALUES(?,?) ON CONFLICT DO NOTHING", user, id);
        else db.update("DELETE FROM radar_follow WHERE user_id=? AND niche_id=?", user, id);
        long produtos = db.queryForObject("SELECT count(*) FROM radar_product p WHERE ?=CASE WHEN ?='SUGERIDO' THEN p.subnicho_id ELSE p.nicho_id END", Long.class, id, rows.getFirst().get("origem"));
        return Map.of("id", id, "seguindo", in.seguir(), "slug", rows.getFirst().get("slug"), "origem", rows.getFirst().get("origem"), "produtos", produtos);
    }

    record AtivoIn(@NotNull Boolean ativo) {}

    /** Curadoria do catálogo (só administrador): liga ou desliga um nicho para todos. */
    @PostMapping("/api/v1/dashboard/radar/niches/{id}/ativo")
    Map<String, Object> ativar(@PathVariable UUID id, @Valid @RequestBody AtivoIn in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        exigirAdmin(who);
        int n = db.update("UPDATE radar_niche SET ativo=?,updated_at=now() WHERE id=?", in.ativo(), id);
        if (n == 0) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return Map.of("id", id, "ativo", in.ativo());
    }
}
