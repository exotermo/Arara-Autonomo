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
    PedidosAdminController(JdbcTemplate db, MercadoPago mp, Pagamentos pagamentos) { this.db = db; this.mp = mp; this.pagamentos = pagamentos; }

    private static void exigirAdmin(Principal p) {
        if (!p.isAdmin()) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Só o administrador gerencia pedidos");
    }

    @GetMapping
    Map<String, Object> listar(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        exigirAdmin(who);
        return Map.of("items", db.queryForList("""
            SELECT o.id,o.email,p.nome AS plano,o.status,o.valor_centavos AS "valorCentavos",o.created_at AS "criadoEm",o.pago_em AS "pagoEm"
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
        db.update("UPDATE purchase_order SET status='REEMBOLSADO',reembolsado_em=now() WHERE id=? AND status='PAGO'", id);
        return Map.of("id", id, "status", "REEMBOLSADO", "provedor", s);
    }
}
