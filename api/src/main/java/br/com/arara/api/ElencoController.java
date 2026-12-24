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

    ElencoController(Elenco elenco, Acesso acesso, JdbcTemplate db) { this.elenco = elenco; this.acesso = acesso; this.db = db; }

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

    /** Para quem produz (Claude e o agente de roteiro): o roteiro em modelo do projeto, com cenas, atores e vozes. */
    @GetMapping("/api/v1/projects/{id}/roteiro-modelo")
    Map<String, Object> doProjeto(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        var r = db.queryForList("SELECT id,texto,dados::text AS dados FROM roteiro_modelo WHERE projeto_id=? ORDER BY criado_em DESC LIMIT 1", id);
        if (r.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return Map.of("id", r.getFirst().get("id"), "texto", r.getFirst().get("texto"), "dados", r.getFirst().get("dados"));
    }
}
