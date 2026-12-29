package br.com.arara.api;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.util.*;

/** Elenco, vozes, cenários e roteiro em modelo para o painel (Acervo e Presets). Só /dashboard passa pela borda. */
@RestController
class ElencoController {
    private final Elenco elenco;
    private final Acesso acesso;
    private final JdbcTemplate db;
    private final AtorVisual visual;

    ElencoController(Elenco elenco, Acesso acesso, JdbcTemplate db, AtorVisual visual) { this.elenco = elenco; this.acesso = acesso; this.db = db; this.visual = visual; }

    record NovoAtor(String nome, String descricao, String aparencia, String personalidade, String tipo, String voz) {}
    record Pedido(String nome, String descricao) {}
    record Texto(String texto, Boolean criar) {}

    @GetMapping("/api/v1/dashboard/elenco")
    Map<String, Object> listar(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        UUID u = who.exigirUsuario();
        var tipos = new ArrayList<Map<String, Object>>();
        for (var t : List.of("3D", "2.5D", "2D", "IA"))
            tipos.add(Map.of("codigo", t, "rotulo", Elenco.TIPOS.get(t), "etapas", Elenco.ETAPAS.get(t).stream().map(e -> Map.of("codigo", e.codigo(), "rotulo", e.rotulo(), "quem", e.quem())).toList()));
        return Map.of("atores", elenco.atores(u), "dubladores", elenco.dubladores(u), "cenarios", elenco.cenarios(u), "tipos", tipos);
    }

    @PostMapping("/api/v1/dashboard/elenco/atores")
    Map<String, Object> criarAtor(@RequestBody NovoAtor in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        UUID id = elenco.criarAtor(who.exigirUsuario(), in.nome(), in.descricao(), in.aparencia(), in.personalidade(), in.tipo(), in.voz(), "PAINEL");
        return Map.of("id", id);
    }

    @DeleteMapping("/api/v1/dashboard/elenco/atores/{id}")
    void apagarAtor(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) { elenco.apagarAtor(who.exigirUsuario(), id); }

    /** Quem produz o visual (administrador ou robô) marca a etapa como feita; todas feitas = ator PRONTO. */
    @PutMapping("/api/v1/dashboard/elenco/atores/{id}/etapas/{codigo}")
    Map<String, Object> etapa(@PathVariable UUID id, @PathVariable String codigo, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (!(who.isAdmin() || who.isService())) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Só quem produz o visual conclui as etapas");
        return elenco.concluirEtapa(id, codigo);
    }

    @PostMapping("/api/v1/dashboard/elenco/cenarios")
    Map<String, Object> pedirCenario(@RequestBody Pedido in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        return Map.of("id", elenco.pedirCenario(who.exigirUsuario(), in.nome(), in.descricao()));
    }

    @PostMapping("/api/v1/dashboard/elenco/dubladores")
    Map<String, Object> pedirDublador(@RequestBody Pedido in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        return Map.of("id", elenco.pedirDublador(who.exigirUsuario(), in.nome(), in.descricao()));
    }

    @GetMapping("/api/v1/dashboard/roteiro/modelo")
    Map<String, Object> modelo() { return Map.of("modelo", RoteiroModelo.MODELO, "maximo", RoteiroModelo.MAX_TEXTO); }

    /** Lê o roteiro e mostra o que entendeu e o que falta. Com criar=true e sem bloqueio, abre o projeto (aprovação do tema). */
    @PostMapping("/api/v1/dashboard/roteiro")
    Map<String, Object> roteiro(@RequestBody Texto in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (Boolean.TRUE.equals(in.criar())) acesso.exigirFrente(who, "VIDEO3D");
        return elenco.salvar(who.exigirUsuario(), in.texto(), Boolean.TRUE.equals(in.criar()));
    }

    /** O texto do roteiro em modelo mais recente de um projeto do dono (para editar e reenviar). 404 se não for dele ou não tiver. */
    @GetMapping("/api/v1/dashboard/projetos/{id}/roteiro")
    Map<String, Object> roteiroDoProjeto(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        var r = db.queryForList("SELECT m.id,m.texto FROM roteiro_modelo m JOIN content_project p ON p.id=m.projeto_id WHERE p.id=? AND p.owner_id=? ORDER BY m.criado_em DESC LIMIT 1", id, who.exigirUsuario());
        if (r.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return Map.of("roteiroId", r.getFirst().get("id"), "texto", r.getFirst().get("texto"));
    }

    record Estilo(String estilo) {}

    /** O dono troca o estilo de animação de um projeto dele (mesmas regras do comando ESTILO do WhatsApp). */
    @PostMapping("/api/v1/dashboard/projetos/{id}/estilo")
    Map<String, Object> trocarEstilo(@PathVariable String id, @RequestBody Estilo in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        acesso.exigirFrente(who, "VIDEO3D");
        return elenco.trocarEstilo(who.exigirUsuario(), id, in.estilo());
    }

    /** O dono troca as falas de um projeto que já existe: o roteiro novo substitui o anterior e volta para aprovação. */
    @PostMapping("/api/v1/dashboard/projetos/{id}/roteiro")
    Map<String, Object> reenviarRoteiro(@PathVariable String id, @RequestBody Texto in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        acesso.exigirFrente(who, "VIDEO3D");
        return elenco.reenviar(who.exigirUsuario(), id, in.texto());
    }

    /** Para quem produz (Claude e o agente de roteiro): o roteiro em modelo do projeto, com cenas, atores e vozes. */
    @GetMapping("/api/v1/projects/{id}/roteiro-modelo")
    Map<String, Object> doProjeto(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        var r = db.queryForList("SELECT id,texto,dados::text AS dados FROM roteiro_modelo WHERE projeto_id=? ORDER BY criado_em DESC LIMIT 1", id);
        if (r.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return Map.of("id", r.getFirst().get("id"), "texto", r.getFirst().get("texto"), "dados", r.getFirst().get("dados"));
    }

    // ---------- fila de criação do visual 2.5D ----------

    private static void servico(Principal who) { if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN); }

    record Falha(String erro) {}
    record Nota(String nota) {}

    /** Serviço do computador: atores 2.5D esperando arte e profundidade. */
    @GetMapping("/api/v1/elenco/fila")
    Map<String, Object> fila(@RequestAttribute(Principal.ATRIBUTO) Principal who) { servico(who); return Map.of("items", visual.fila()); }

    @PostMapping("/api/v1/elenco/atores/{id}/assumir")
    Map<String, Object> assumir(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) { servico(who); return visual.assumir(id); }

    /** Arquivo cru no corpo (PNG de camada, folha de contato, prévia em MP4 ou o ator25d.json). */
    @PutMapping("/api/v1/elenco/atores/{id}/visual/{nome}")
    Map<String, Object> enviar(@PathVariable UUID id, @PathVariable String nome, @RequestHeader("Content-Type") String tipo, @RequestBody byte[] corpo,
                               @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        servico(who);
        visual.guardar(id, nome, tipo.split(";")[0].strip(), corpo);
        return Map.of("nome", nome, "bytes", corpo.length);
    }

    /** O gateway de cena baixa as camadas do ator já APROVADO para montar o vídeo (lista e arquivo cru). */
    @GetMapping("/api/v1/elenco/atores/{id}/arquivos")
    Map<String, Object> arquivos(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) { servico(who); return Map.of("items", visual.arquivosAprovados(id)); }

    @GetMapping("/api/v1/elenco/atores/{id}/arquivos/{nome}")
    org.springframework.http.ResponseEntity<byte[]> arquivoServico(@PathVariable UUID id, @PathVariable String nome, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        servico(who);
        var f = visual.arquivoAprovado(id, nome).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        return org.springframework.http.ResponseEntity.ok().contentType(org.springframework.http.MediaType.parseMediaType((String) f.get("tipo"))).body((byte[]) f.get("conteudo"));
    }

    @PostMapping("/api/v1/elenco/atores/{id}/etapa/{codigo}")
    Map<String, Object> etapaPronta(@PathVariable UUID id, @PathVariable String codigo, @RequestAttribute(Principal.ATRIBUTO) Principal who) { servico(who); return visual.etapa(id, codigo); }

    @PostMapping("/api/v1/elenco/atores/{id}/falha")
    Map<String, Object> falha(@PathVariable UUID id, @RequestBody Falha in, @RequestAttribute(Principal.ATRIBUTO) Principal who) { servico(who); return visual.falha(id, in.erro()); }

    // ---------- o dono vê, aprova ou pede para refazer ----------

    @GetMapping("/api/v1/dashboard/elenco/atores/{id}/visual/{nome}")
    org.springframework.http.ResponseEntity<byte[]> arquivo(@PathVariable UUID id, @PathVariable String nome, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        var f = visual.arquivo(who.exigirUsuario(), id, nome).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        return org.springframework.http.ResponseEntity.ok().contentType(org.springframework.http.MediaType.parseMediaType((String) f.get("tipo")))
            .cacheControl(org.springframework.http.CacheControl.noCache().cachePrivate())
            .header("Content-Security-Policy", "default-src 'none'; sandbox").header("X-Content-Type-Options", "nosniff")
            .body((byte[]) f.get("conteudo"));
    }

    @PostMapping("/api/v1/dashboard/elenco/atores/{id}/visual/aprovar")
    Map<String, Object> aprovarVisual(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) { return visual.aprovar(who.exigirUsuario(), id); }

    @PostMapping("/api/v1/dashboard/elenco/atores/{id}/visual/refazer")
    Map<String, Object> refazerVisual(@PathVariable UUID id, @RequestBody(required = false) Nota in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        return visual.refazer(who.exigirUsuario(), id, in == null ? null : in.nota());
    }
}
