package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import java.math.BigDecimal;
import java.util.UUID;

/** Regras de pedido: confere o pagamento na fonte (Mercado Pago) e só então muda o estado, uma única vez. */
@Component
class Pagamentos {
    private final JdbcTemplate db;
    private final MercadoPago mp;
    Pagamentos(JdbcTemplate db, MercadoPago mp) { this.db = db; this.mp = mp; }

    /**
     * Consulta o pagamento do pedido e aplica o resultado. Idempotente: PAGO só acontece uma vez (UPDATE condicionado ao estado),
     * e só se o pagamento consultado pertence ao pedido (external_reference) e tem o valor exato.
     * @return true se este chamado foi o que marcou o pedido como pago
     */
    boolean sincronizar(UUID pedido) {
        var rows = db.queryForList("SELECT mp_payment_id,valor_centavos,status FROM purchase_order WHERE id=?", pedido);
        if (rows.isEmpty() || rows.getFirst().get("mp_payment_id") == null) return false;
        var o = rows.getFirst();
        db.update("UPDATE purchase_order SET ultima_conferencia=now() WHERE id=?", pedido);
        JsonNode p = mp.obter((String) o.get("mp_payment_id"));
        String status = p.path("status").asText("");
        boolean dele = pedido.toString().equals(p.path("external_reference").asText(""));
        boolean valor = p.hasNonNull("transaction_amount") && new BigDecimal(p.get("transaction_amount").asText())
            .compareTo(new BigDecimal(MercadoPago.reais(((Number) o.get("valor_centavos")).longValue()))) == 0;
        db.update("UPDATE purchase_order SET mp_status=? WHERE id=?", status.length() > 40 ? status.substring(0, 40) : status, pedido);
        if (!dele) return false;
        switch (status) {
            case "approved" -> {
                if (!valor) return false;   // valor divergente nunca libera acesso
                return db.update("UPDATE purchase_order SET status='PAGO',pago_em=now() WHERE id=? AND status='PENDENTE'", pedido) == 1;
            }
            case "cancelled", "rejected" -> db.update("UPDATE purchase_order SET status='CANCELADO' WHERE id=? AND status='PENDENTE'", pedido);
            case "refunded", "charged_back" -> db.update("UPDATE purchase_order SET status='REEMBOLSADO',reembolsado_em=now() WHERE id=? AND status IN ('PAGO','PENDENTE')", pedido);
            default -> { }
        }
        return false;
    }
}
