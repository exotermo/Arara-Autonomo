package br.com.arara.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/** Gestão dos webhooks pelo painel (sessão + CSRF). O segredo de assinatura só aparece na criação. */
@RestController
@RequestMapping("/api/v1/me/webhooks")
class WebhooksController {
    static final List<String> EVENTOS = List.of("project.created", "project.status_changed", "script.approval_requested", "video.ready", "video.approved",
        "video.rejected", "production.finished", "production.failed", "radar.product.approved", "plan.activated",
        "publication.published", "publication.assisted", "daily.summary");
    static final int MAXIMO = 10;
    private final JdbcTemplate db;
    private final Cofre cofre;
    private final Acesso acesso;
    private final WebhookWorker worker;

    WebhooksController(JdbcTemplate db, Cofre cofre, Acesso acesso, WebhookWorker worker) { this.db = db; this.cofre = cofre; this.acesso = acesso; this.worker = worker; }

    private void exigirPlano(Principal who) {
        if (acesso.frentesDe(who).isEmpty()) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Os webhooks ficam disponíveis a quem tem um plano ativo");
        if (!cofre.disponivel()) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Webhooks ainda não configurados neste ambiente");
    }

    private static List<String> eventos(List<String> in) {
        var r = in.stream().map(String::strip).distinct().sorted().toList();
        if (r.isEmpty() || r.size() > 20) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Escolha de 1 a 20 eventos");
        for (String e : r) if (!e.equals("*") && !EVENTOS.contains(e)) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Evento desconhecido: " + e);
        return r;
    }

    private void validarUrl(String url) {
        try { UrlSegura.resolver(url, worker.permitirLocal()); } catch (IllegalArgumentException e) { throw new ResponseStatusException(HttpStatus.BAD_REQUEST, e.getMessage()); }
    }

    @GetMapping
    Map<String, Object> listar(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        return Map.of("eventosDisponiveis", EVENTOS, "items", db.queryForList("""
            SELECT e.id,e.url,array_to_string(e.eventos,',') AS eventos,e.ativo,e.falhas_seguidas AS "falhasSeguidas",e.desativado_motivo AS "desativadoMotivo",e.criado_em AS "criadoEm",
              (SELECT count(*) FROM webhook_delivery d WHERE d.endpoint_id=e.id AND d.status='PENDENTE') AS pendentes,
              (SELECT d.status FROM webhook_delivery d WHERE d.endpoint_id=e.id ORDER BY d.id DESC LIMIT 1) AS "ultimaEntrega"
            FROM webhook_endpoint e WHERE e.user_id=? ORDER BY e.criado_em DESC""", who.exigirUsuario()));
    }

    record Novo(@NotBlank @Size(max = 500) String url, @NotEmpty @Size(max = 20) List<String> eventos) {}

    @PostMapping @ResponseStatus(HttpStatus.CREATED) @Transactional
    Map<String, Object> criar(@Valid @RequestBody Novo in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        exigirPlano(who);
        UUID usuario = who.exigirUsuario();
        var ev = eventos(in.eventos());
        validarUrl(in.url());
        db.queryForObject("SELECT id FROM app_user WHERE id=? FOR UPDATE", UUID.class, usuario);
        if (db.queryForObject("SELECT count(*) FROM webhook_endpoint WHERE user_id=?", Integer.class, usuario) >= MAXIMO)
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Limite de " + MAXIMO + " webhooks; remova um antes");
        String segredo = "whsec_" + Sessoes.novoToken();
        UUID id = db.queryForObject("INSERT INTO webhook_endpoint(user_id,url,segredo_cifrado,eventos) VALUES(?,?,?,?::text[]) RETURNING id", UUID.class,
            usuario, in.url().strip(), cofre.cifrar(segredo.getBytes(StandardCharsets.UTF_8)), "{" + String.join(",", ev) + "}");
        var r = new LinkedHashMap<String, Object>();
        r.put("id", id); r.put("url", in.url().strip()); r.put("eventos", ev); r.put("segredo", segredo);   // única vez
        return r;
    }

    record Mudanca(Boolean ativo, @Size(max = 20) List<String> eventos) {}

    @PatchMapping("/{id}") @Transactional
    Map<String, Object> mudar(@PathVariable UUID id, @Valid @RequestBody Mudanca in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        var rows = db.queryForList("SELECT url FROM webhook_endpoint WHERE id=? AND user_id=? FOR UPDATE", id, who.exigirUsuario());
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        if (in.eventos() != null) db.update("UPDATE webhook_endpoint SET eventos=?::text[] WHERE id=?", "{" + String.join(",", eventos(in.eventos())) + "}", id);
        if (Boolean.TRUE.equals(in.ativo())) {
            validarUrl((String) rows.getFirst().get("url"));   // o nome pode ter passado a apontar para a rede interna desde o cadastro
            db.update("UPDATE webhook_endpoint SET ativo=true,falhas_seguidas=0,desativado_motivo=NULL WHERE id=?", id);
        } else if (Boolean.FALSE.equals(in.ativo())) worker.desativar(id, "Desativado por você");
        return Map.of("id", id, "ativo", db.queryForObject("SELECT ativo FROM webhook_endpoint WHERE id=?", Boolean.class, id));
    }

    @DeleteMapping("/{id}")
    Map<String, Object> remover(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (db.update("DELETE FROM webhook_endpoint WHERE id=? AND user_id=?", id, who.exigirUsuario()) == 0) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return Map.of("id", id, "removido", true);
    }

    /** Evento de teste (webhook.test), entregue na hora pela mesma fila e com a mesma assinatura. */
    @PostMapping("/{id}/teste") @Transactional
    Map<String, Object> testar(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        UUID usuario = who.exigirUsuario();
        if (db.queryForList("SELECT 1 FROM webhook_endpoint WHERE id=? AND user_id=? AND ativo", id, usuario).isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Webhook não encontrado ou desativado");
        if (db.queryForObject("SELECT count(*) FROM webhook_delivery d JOIN webhook_event e ON e.id=d.event_id WHERE d.endpoint_id=? AND e.tipo='webhook.test' AND d.criado_em>now()-interval '1 minute'", Integer.class, id) >= 5)
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "Muitos testes seguidos; aguarde um minuto");
        long ev = db.queryForObject("INSERT INTO webhook_event(user_id,tipo,dados) VALUES(?,'webhook.test','{\"mensagem\":\"Teste do Arara\"}'::jsonb) RETURNING id", Long.class, usuario);
        db.update("INSERT INTO webhook_delivery(event_id,endpoint_id) VALUES(?,?)", ev, id);
        return Map.of("evento", ev, "enviado", true);
    }

    @GetMapping("/{id}/entregas")
    Map<String, Object> entregas(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (db.queryForList("SELECT 1 FROM webhook_endpoint WHERE id=? AND user_id=?", id, who.exigirUsuario()).isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return Map.of("items", db.queryForList("""
            SELECT d.id,ev.tipo,d.status,d.tentativas,d.http_status AS "httpStatus",d.erro,d.criado_em AS "criadoEm",d.enviado_em AS "enviadoEm",d.proximo_envio AS "proximoEnvio"
            FROM webhook_delivery d JOIN webhook_event ev ON ev.id=d.event_id WHERE d.endpoint_id=? ORDER BY d.id DESC LIMIT 20""", id));
    }
}
