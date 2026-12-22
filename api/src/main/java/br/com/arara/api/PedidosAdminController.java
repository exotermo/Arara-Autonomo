package br.com.arara.api;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.util.Map;
import java.util.UUID;

/** Pedidos e reembolsos para o administrador. */
@RestController
@RequestMapping("/api/v1/dashboard/admin/orders")
class PedidosAdminController {
    private final JdbcTemplate db;
    private final MercadoPago mp;
    private final Pagamentos pagamentos;
    private final EmailWorker email;
    PedidosAdminController(JdbcTemplate db, MercadoPago mp, Pagamentos pagamentos, EmailWorker email) { this.db = db; this.mp = mp; this.pagamentos = pagamentos; this.email = email; }

    private static void exigirAdmin(Principal p) {
        if (!p.isAdmin()) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Só o administrador gerencia pedidos");
    }

    @GetMapping
    Map<String, Object> listar(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        exigirAdmin(who);
        return Map.of("vagasDia", pagamentos.vagasDia(), "vagasOcupadas", pagamentos.vagasOcupadas(), "emailAtivo", email.ativo(), "previas", db.queryForList("""
            SELECT id,email,produto,status,project_id AS "projetoId",confirmado_em AS "confirmadoEm",created_at AS "criadoEm"
            FROM preview_request ORDER BY created_at DESC LIMIT 100"""), "items", db.queryForList("""
            SELECT o.id,o.email,p.nome AS plano,o.status,o.valor_centavos AS "valorCentavos",o.created_at AS "criadoEm",o.pago_em AS "pagoEm",array_to_string(o.extras,',') AS extras,
              (SELECT link FROM email_outbox b WHERE b.order_id=o.id AND b.status<>'ENVIADO' AND b.link IS NOT NULL ORDER BY b.id DESC LIMIT 1) AS "convitePendente",
              (SELECT status FROM email_outbox b WHERE b.order_id=o.id ORDER BY b.id DESC LIMIT 1) AS "email"
            FROM purchase_order o JOIN plan p ON p.code=o.plan_code ORDER BY o.created_at DESC LIMIT 200"""));
    }

    /** Reembolso total pelo mesmo meio. A chave de idempotência do pedido evita reembolsar duas vezes numa repetição. */
    @PostMapping("/{id}/refund")
    Map<String, Object> reembolsar(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        exigirAdmin(who);
        var rows = db.queryForList("SELECT status,mp_payment_id,idem_key FROM purchase_order WHERE id=?", id);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var o = rows.getFirst();
        if (!"PAGO".equals(o.get("status"))) throw new ResponseStatusException(HttpStatus.CONFLICT, "Só pedido pago pode ser reembolsado");
        var r = mp.reembolsar((String) o.get("mp_payment_id"), UUID.nameUUIDFromBytes((o.get("idem_key") + ":reembolso").getBytes(java.nio.charset.StandardCharsets.UTF_8)));   // chave própria: não reaproveita a da cobrança
        String s = r.path("status").asText("");
        if (!s.equals("approved") && !s.equals("in_process") && !s.equals("authorized")) throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "O provedor não aprovou o reembolso");
        if (db.update("UPDATE purchase_order SET status='REEMBOLSADO',reembolsado_em=now() WHERE id=? AND status='PAGO'", id) == 1) pagamentos.revogarAcesso(id);
        return Map.of("id", id, "status", "REEMBOLSADO", "provedor", s);
    }

    /** Novo convite para um pedido pago (e-mail perdido, link vencido). Devolve o link para o administrador repassar se o e-mail não estiver ativo. */
    @PostMapping("/{id}/invite")
    Map<String, Object> reenviar(@PathVariable UUID id, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        exigirAdmin(who);
        var rows = db.queryForList("SELECT o.email,o.status,p.nome FROM purchase_order o JOIN plan p ON p.code=o.plan_code WHERE o.id=?", id);
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var o = rows.getFirst();
        if (!"PAGO".equals(o.get("status"))) throw new ResponseStatusException(HttpStatus.CONFLICT, "Só pedido pago recebe convite");
        String e = (String) o.get("email");
        boolean temConta = Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM app_user WHERE lower(email)=? AND disabled_at IS NULL)", Boolean.class, e));
        String link = pagamentos.enviarAcesso(id, e, (String) o.get("nome"), temConta);
        return link == null ? Map.of("id", id, "contaExistente", true) : Map.of("id", id, "contaExistente", false, "link", link);
    }
}
