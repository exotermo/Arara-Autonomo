package br.com.arara.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

/**
 * Postagem a partir do editor: o dono vê, por rede, se está pronta (administrador ligou, conta conectada), confere o link de
 * afiliado e escolhe para quais redes pedir a aprovação. Cada rede escolhida abre o seu próprio pedido (o texto e a thumb de
 * cada uma vêm do kit) e só sobe depois do APROVAR daquela rede. Nada é publicado aqui.
 */
@RestController
@RequestMapping("/api/v1/dashboard/projects/{id}/postagem")
class PostagemController {
    /** Rede → conexão OAuth que ela exige; KWAI é assistido (o dono posta no app) e não exige nenhuma. */
    private static final Map<String, String> CONEXAO = Map.of("YOUTUBE_SHORTS", "GOOGLE", "IG_REELS", "META", "IG_STORY", "META", "FACEBOOK_REELS", "META", "TIKTOK", "TIKTOK");
    private static final Map<String, String> CONEXAO_NOME = Map.of("GOOGLE", "Google (YouTube)", "META", "Instagram e Facebook", "TIKTOK", "TikTok");
    private final JdbcTemplate db;
    private final Acesso acesso;
    private final Afiliados afiliados;
    private final PublicationController publicacoes;
    private final com.fasterxml.jackson.databind.ObjectMapper mapper;

    PostagemController(JdbcTemplate db, Acesso acesso, Afiliados afiliados, PublicationController publicacoes, com.fasterxml.jackson.databind.ObjectMapper mapper) {
        this.db = db; this.acesso = acesso; this.afiliados = afiliados; this.publicacoes = publicacoes; this.mapper = mapper;
    }

    private Map<String, Object> projeto(Principal who, UUID id) {
        acesso.exigirProjeto(who, id);
        var r = db.queryForList("SELECT owner_id,status,version FROM content_project WHERE id=?", id);
        if (r.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return r.getFirst();
    }

    private Map<String, Object> pacote(UUID projeto) {
        var r = db.queryForList("SELECT id,version,state FROM production_package WHERE project_id=? ORDER BY version DESC LIMIT 1", projeto);
        return r.isEmpty() ? null : r.getFirst();
    }

    private Map<String, Object> link(UUID projeto) {
        var l = db.queryForList("SELECT url,url_original,url_fluxo,conversor FROM affiliate_link WHERE project_id=?", projeto);
        var c = db.queryForList("SELECT product_url FROM product_candidate WHERE project_id=? AND superseded_approval_id IS NULL", projeto);
        var m = new LinkedHashMap<String, Object>();
        String url = l.isEmpty() ? null : (String) l.getFirst().get("url");
        m.put("url", url);
        boolean trocado = !l.isEmpty() && l.getFirst().get("url_fluxo") != null;
        m.put("trocado", trocado);
        m.put("linkOriginal", trocado ? l.getFirst().get("url_fluxo") : url);
        m.put("produtoUrl", !c.isEmpty() ? c.getFirst().get("product_url") : (l.isEmpty() ? null : l.getFirst().get("url_original")));
        boolean exemplo = Afiliados.linkDeExemplo(url);
        m.put("valido", url != null && !exemplo);
        m.put("motivo", url == null ? "Ainda não há link de afiliado neste projeto." : exemplo
            ? "O link tem uma tag de exemplo (como SUATAG-20) e não paga comissão. Cadastre o seu ID em Integrações → Afiliados e gere o link de novo." : null);
        return m;
    }

    @GetMapping
    Map<String, Object> estado(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        var p = projeto(who, id);
        UUID dono = (UUID) p.get("owner_id");
        var pkg = pacote(id);
        var out = new LinkedHashMap<String, Object>();
        out.put("videoAprovado", "VIDEO_APPROVED".equals(p.get("status")) && pkg != null && "PRODUCED".equals(pkg.get("state")));
        boolean kit = pkg != null && !db.queryForList("SELECT 1 FROM publication_kit WHERE package_id=?", pkg.get("id")).isEmpty();
        out.put("kitPronto", kit);
        out.put("capas", kit ? Map.of("vertical", true, "horizontal", true) : null);
        out.put("kitEstimativaS", 100);   // medido: 70 a 90 s por kit (quadros + textos + thumb)
        out.put("kitDesde", kit || pkg == null ? null : db.queryForObject("""
            SELECT COALESCE((SELECT max(created_at) FROM audit_event WHERE project_id=? AND event_type='PUBLICATION_KIT_DISCARDED'),
                            (SELECT updated_at FROM content_project WHERE id=?))""", java.time.OffsetDateTime.class, id, id));
        out.put("capaEstado", kit ? "pronta" : (pkg != null && "VIDEO_APPROVED".equals(p.get("status")) ? "preparando" : "aguardando"));
        com.fasterxml.jackson.databind.JsonNode meta = null;
        if (kit) try { meta = mapper.readTree(db.queryForObject("SELECT metadata::text FROM publication_kit WHERE package_id=?", String.class, pkg.get("id"))); } catch (Exception ignorado) { /* sem prévia do texto */ }
        var arquivo = db.queryForList("""
            SELECT f.id FROM edit_job j JOIN user_file f ON f.id=j.file_id AND f.excluido_em IS NULL
            WHERE j.package_id=? AND j.state='DONE' ORDER BY j.updated_at DESC LIMIT 1""", pkg == null ? null : pkg.get("id"));
        out.put("videoExportadoId", arquivo.isEmpty() ? null : arquivo.getFirst().get("id"));
        out.put("link", link(id));
        var conectadas = new java.util.HashSet<String>();
        if (dono != null) conectadas.addAll(db.queryForList("SELECT provider FROM social_connection WHERE user_id=? AND status='ATIVA'", String.class, dono));
        var destinos = new ArrayList<Map<String, Object>>();
        for (var d : db.queryForList("SELECT code,enabled,mode FROM publication_destination ORDER BY code")) {
            String codigo = (String) d.get("code");
            if ("YOUTUBE".equals(codigo)) continue;   // o vídeo vertical já é um Short
            var m = new LinkedHashMap<String, Object>();
            m.put("codigo", codigo); m.put("nome", PublicationController.NAMES.get(codigo)); m.put("modo", d.get("mode"));
            String conexao = CONEXAO.get(codigo), motivo = null;
            if (!Boolean.TRUE.equals(d.get("enabled"))) motivo = "Desligada pelo administrador (Configurações → Destinos de publicação).";
            else if (conexao != null && !conectadas.contains(conexao)) motivo = "Falta conectar " + CONEXAO_NOME.get(conexao) + " em Integrações.";
            if (meta != null && meta.path(codigo).isObject()) { m.put("titulo", meta.path(codigo).path("titulo").asText("")); m.put("texto", meta.path(codigo).path("texto").asText("")); }
            m.put("pronta", motivo == null); m.put("motivo", motivo); m.put("assistida", "KWAI".equals(codigo));
            var pub = pkg == null ? List.<Map<String, Object>>of() : db.queryForList("SELECT id,state,last_error FROM publication WHERE package_id=? AND destination=?", pkg.get("id"), codigo);
            m.put("publicacaoId", pub.isEmpty() ? null : pub.getFirst().get("id")); m.put("estado", pub.isEmpty() ? null : pub.getFirst().get("state"));
            m.put("correcaoPendente", !pub.isEmpty() && Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM publication_correcao WHERE publication_id=? AND estado='PENDENTE')", Boolean.class, pub.getFirst().get("id"))));
            m.put("erro", pub.isEmpty() || !java.util.Set.of("FAILED", "NEEDS_HUMAN", "UNKNOWN").contains(pub.getFirst().get("state")) ? null : pub.getFirst().get("last_error"));
            var met = pub.isEmpty() ? List.<Map<String, Object>>of() : db.queryForList(
                "SELECT dia,views,likes,comentarios,compartilhamentos FROM metrica_video WHERE publication_id=? ORDER BY dia DESC LIMIT 1", pub.getFirst().get("id"));
            m.put("desempenho", met.isEmpty() ? null : met.getFirst());
            destinos.add(m);
        }
        out.put("destinos", destinos);
        return out;
    }

    /** Capa do kit deste projeto (vertical ou horizontal), só para quem é dono do projeto. */
    @GetMapping(value = "/capa/{tipo}", produces = {org.springframework.http.MediaType.IMAGE_PNG_VALUE, org.springframework.http.MediaType.IMAGE_JPEG_VALUE})
    byte[] capa(@PathVariable UUID id, @PathVariable String tipo, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        projeto(who, id);
        if (!tipo.equals("vertical") && !tipo.equals("horizontal")) throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        var pkg = pacote(id);
        if (pkg == null) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var r = db.queryForList("SELECT thumb_" + tipo + " FROM publication_kit WHERE package_id=?", byte[].class, pkg.get("id"));
        if (r.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return r.getFirst();
    }

    /** Gera o link de afiliado de novo, com a credencial do dono, a partir do produto. Só antes de qualquer pedido de publicação. */
    @PostMapping("/link") @Transactional
    Map<String, Object> regerarLink(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        var p = projeto(who, id);
        var l = link(id);
        String original = (String) l.get("produtoUrl");
        if (original == null) throw new ResponseStatusException(HttpStatus.CONFLICT, "Não achei o endereço do produto deste projeto");
        var pkg = pacote(id);
        if (pkg != null && !db.queryForList("SELECT 1 FROM publication WHERE package_id=?", pkg.get("id")).isEmpty())
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Já existe pedido de publicação: o link não muda mais");
        var conv = afiliados.converter((UUID) p.get("owner_id"), original);
        if (conv == null) throw new ResponseStatusException(HttpStatus.CONFLICT, "Cadastre o seu ID desta loja em Integrações → Afiliados para gerar o link");
        if (Afiliados.linkDeExemplo(conv.url())) throw new ResponseStatusException(HttpStatus.CONFLICT, "O ID cadastrado parece um exemplo. Corrija em Integrações → Afiliados");
        db.update("UPDATE affiliate_link SET url=?,url_original=?,conversor=? WHERE project_id=?", conv.url(), original, conv.conversor(), id);
        if (pkg != null) {   // os textos do kit levam o link: sem pedido ainda, o kit é refeito pelo worker
            db.update("DELETE FROM publication_kit WHERE package_id=?", pkg.get("id"));
            db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PUBLICATION_KIT_DISCARDED')", id);
        }
        return Map.of("url", conv.url(), "conversor", conv.conversor() == null ? "" : conv.conversor());
    }

    record Troca(@NotBlank @jakarta.validation.constraints.Size(max = 2048) String url, @NotNull Boolean confirmo) {}

    /** Troca o link de afiliado por um que o dono informou, só com o consentimento dele e antes de qualquer pedido de publicação. */
    @PutMapping("/link") @Transactional
    Map<String, Object> trocarLink(@PathVariable UUID id, @Valid @RequestBody Troca in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        projeto(who, id);
        if (!Boolean.TRUE.equals(in.confirmo())) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Confirme que quer trocar o link original");
        ProductController.validateUrl(in.url());
        if (Afiliados.linkDeExemplo(in.url())) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "O link tem uma tag de exemplo (como SUATAG-20) e não paga comissão");
        var pkg = pacote(id);
        if (pkg != null && !db.queryForList("SELECT 1 FROM publication WHERE package_id=?", pkg.get("id")).isEmpty())
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Já existe pedido de publicação: o link não muda mais");
        var atual = db.queryForList("SELECT url,url_fluxo FROM affiliate_link WHERE project_id=?", id);
        if (atual.isEmpty()) throw new ResponseStatusException(HttpStatus.CONFLICT, "Este projeto ainda não tem link de afiliado");
        Object fluxo = atual.getFirst().get("url_fluxo") != null ? atual.getFirst().get("url_fluxo") : atual.getFirst().get("url");
        db.update("UPDATE affiliate_link SET url=?,url_fluxo=?,conversor='MANUAL' WHERE project_id=?", in.url(), fluxo, id);
        descartarKit(pkg, id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'AFFILIATE_LINK_REPLACED_BY_OWNER')", id);
        return link(id);
    }

    /** Volta ao link que veio do fluxo. */
    @DeleteMapping("/link") @Transactional
    Map<String, Object> restaurarLink(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        projeto(who, id);
        var pkg = pacote(id);
        if (pkg != null && !db.queryForList("SELECT 1 FROM publication WHERE package_id=?", pkg.get("id")).isEmpty())
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Já existe pedido de publicação: o link não muda mais");
        if (db.update("UPDATE affiliate_link SET url=url_fluxo,url_fluxo=NULL,conversor=NULL WHERE project_id=? AND url_fluxo IS NOT NULL", id) != 1)
            throw new ResponseStatusException(HttpStatus.CONFLICT, "O link não foi trocado");
        descartarKit(pkg, id);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'AFFILIATE_LINK_RESTORED_BY_OWNER')", id);
        return link(id);
    }

    private void descartarKit(Map<String, Object> pkg, UUID id) {   // os textos do kit levam o link: o worker refaz o kit
        if (pkg == null) return;
        db.update("DELETE FROM publication_kit WHERE package_id=?", pkg.get("id"));
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PUBLICATION_KIT_DISCARDED')", id);
    }

    record Pedido(@NotEmpty List<String> destinos) {}

    /** Abre o pedido de aprovação de cada rede escolhida (uma por rede, no WhatsApp). */
    @PostMapping @Transactional
    Map<String, Object> pedir(@PathVariable UUID id, @Valid @RequestBody Pedido in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        var e = estado(id, who);
        if (!Boolean.TRUE.equals(e.get("videoAprovado"))) throw new ResponseStatusException(HttpStatus.CONFLICT, "O vídeo ainda não foi aprovado");
        if (!Boolean.TRUE.equals(e.get("kitPronto"))) throw new ResponseStatusException(HttpStatus.CONFLICT, "Os textos e thumbs ainda estão sendo preparados. Tente de novo em instantes");
        @SuppressWarnings("unchecked") var l = (Map<String, Object>) e.get("link");
        if (l.get("url") != null && !Boolean.TRUE.equals(l.get("valido"))) throw new ResponseStatusException(HttpStatus.CONFLICT, (String) l.get("motivo"));
        var prontas = new java.util.HashSet<String>();
        @SuppressWarnings("unchecked") var destinos = (List<Map<String, Object>>) e.get("destinos");
        var refazer = new java.util.HashMap<String, UUID>();   // pedido que falhou, foi recusado ou pediu ação humana: novo pedido com a configuração atual
        for (var d : destinos) {
            if (!Boolean.TRUE.equals(d.get("pronta"))) continue;
            if (d.get("publicacaoId") == null) prontas.add((String) d.get("codigo"));
            else if ((java.util.Set.of("FAILED", "REJECTED", "NEEDS_HUMAN").contains(d.get("estado")) || ("REHEARSED".equals(d.get("estado")) && "LIVE".equals(d.get("modo"))))) refazer.put((String) d.get("codigo"), (UUID) d.get("publicacaoId"));
        }
        for (String c : in.destinos()) if (!prontas.contains(c) && !refazer.containsKey(c)) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "A rede " + c + " não está pronta ou já tem pedido");
        var pkg = pacote(id);
        var novos = new java.util.HashSet<String>(in.destinos());
        novos.removeAll(refazer.keySet());
        var criados = new ArrayList<Object>();
        if (!novos.isEmpty()) criados.addAll(publicacoes.createRequests((UUID) pkg.get("id"), id, ((Number) pkg.get("version")).intValue(), novos));
        for (String c : in.destinos()) if (refazer.containsKey(c)) criados.add(publicacoes.requestAgain(refazer.get(c)));
        return Map.of("criados", criados);
    }
}
