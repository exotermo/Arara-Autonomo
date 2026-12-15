package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import java.math.BigDecimal;
import java.util.UUID;

/** Regras de pedido: confere o pagamento na fonte (Mercado Pago) e só então muda o estado, uma única vez. */
@Component
class Pagamentos {
    private final JdbcTemplate db;
    private final MercadoPago mp;
    private final int vagasDia;
    private final String urlPublica;
    private final TransactionTemplate tx;
    Pagamentos(JdbcTemplate db, MercadoPago mp, PlatformTransactionManager tm, @Value("${ARARA_VAGAS_DIA:5}") int vagasDia, @Value("${ARARA_PUBLIC_URL:}") String urlPublica) {
        this.db = db; this.mp = mp; this.tx = new TransactionTemplate(tm); this.vagasDia = Math.max(0, vagasDia); this.urlPublica = urlPublica.replaceAll("/+$", "");
    }

    static final String DIA = "(now() AT TIME ZONE 'America/Sao_Paulo')::date";

    /** Vagas já ocupadas hoje (fuso de São Paulo): pedidos pagos hoje e Pix em aberto, que seguram a vaga enquanto valem. */
    int vagasOcupadas() {
        // Uma vaga por pessoa e por dia: pedido pago ou Pix em aberto, mais prévia confirmada hoje; quem comprou com prévia vigente de outro dia não conta de novo.
        String hoje = DIA;
        return db.queryForObject(
            "SELECT count(*) FROM ("
            + " SELECT lower(o.email) e FROM purchase_order o"
            + "  WHERE ((o.status='PAGO' AND (o.pago_em AT TIME ZONE 'America/Sao_Paulo')::date=" + hoje + ")"
            + "         OR (o.status='PENDENTE' AND o.created_at>now()-interval '35 minutes'))"
            + "    AND NOT EXISTS (SELECT 1 FROM preview_request r WHERE lower(r.email)=lower(o.email) AND r.status IN ('NA_FILA','PRONTO')"
            + "                    AND r.confirmado_em>now()-interval '7 days' AND r.dia_cota<>" + hoje + ")"
            + " UNION"
            + " SELECT lower(email) FROM preview_request WHERE status IN ('NA_FILA','PRONTO') AND dia_cota=" + hoje
            + ") x", Integer.class);
    }

    /** Quem já tem uma prévia vigente (7 dias) usou a vaga no dia dela: comprar depois não precisa de outra. */
    boolean temPreviaVigente(String email) {
        return Boolean.TRUE.equals(db.queryForObject("""
            SELECT EXISTS(SELECT 1 FROM preview_request WHERE lower(email)=lower(?) AND status IN ('NA_FILA','PRONTO') AND confirmado_em>now()-interval '7 days')""", Boolean.class, email));
    }
    int vagasDia() { return vagasDia; }
    int vagasRestantes() { return Math.max(0, vagasDia - vagasOcupadas()); }

    /**
     * Cria o pedido ocupando uma vaga do dia, ou como ESGOTADO (lista de espera) se acabaram. A contagem e a inserção ficam sob um
     * bloqueio da transação, para duas compras ao mesmo tempo não passarem do limite.
     * @return true se reservou a vaga (PENDENTE); false se esgotou
     */
    @Transactional
    boolean reservar(UUID id, String tokenHash, String plano, String email, long centavos, UUID idem, String ip) {
        db.queryForObject("SELECT pg_advisory_xact_lock(8301)", Object.class);
        boolean tem = temPreviaVigente(email) || vagasOcupadas() < vagasDia;
        db.update("INSERT INTO purchase_order(id,token_hash,plan_code,email,status,valor_centavos,idem_key,aceite_termos_em,ip) VALUES(?,?,?,?,?,?,?,now(),?)",
            id, tokenHash, plano, email, tem ? "PENDENTE" : "ESGOTADO", centavos, idem, ip);
        return tem;
    }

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
                // Marcar como pago e liberar o acesso são uma coisa só: se a liberação falhar, o pedido continua pendente e a próxima conferência repete.
                return Boolean.TRUE.equals(tx.execute(st -> {
                    boolean marcou = db.update("UPDATE purchase_order SET status='PAGO',pago_em=now() WHERE id=? AND status='PENDENTE'", pedido) == 1;
                    if (marcou) aoPagar(pedido);
                    return marcou;
                }));
            }
            case "cancelled", "rejected" -> db.update("UPDATE purchase_order SET status='CANCELADO' WHERE id=? AND status='PENDENTE'", pedido);
            case "refunded", "charged_back" -> {
                if (db.update("UPDATE purchase_order SET status='REEMBOLSADO',reembolsado_em=now() WHERE id=? AND status IN ('PAGO','PENDENTE')", pedido) == 1) revogarAcesso(pedido);
            }
            default -> { }
        }
        return false;
    }

    /** Reembolso ou estorno: o plano deixa de valer agora e o convite ainda não usado é cancelado. */
    @Transactional
    void revogarAcesso(UUID pedido) {
        db.update("UPDATE entitlement SET expira_em=now(),creditos_restantes=0 WHERE order_id=? AND expira_em>now()", pedido);
        db.update("UPDATE user_invite SET used_at=now() WHERE order_id=? AND used_at IS NULL", pedido);
        db.update("UPDATE email_outbox SET status='FALHOU',link=NULL,corpo='[cancelado]' WHERE order_id=? AND status='PENDENTE'", pedido);
    }

    /** Pedido pago: libera o plano por 30 dias e avisa por e-mail (convite se ainda não há conta com esse e-mail). Só roda uma vez por pedido. */
    @Transactional
    void aoPagar(UUID pedido) {
        var o = db.queryForMap("""
            SELECT o.email,p.nome,p.frentes,p.unidade,p.code FROM purchase_order o JOIN plan p ON p.code=o.plan_code WHERE o.id=?""", pedido);
        String email = (String) o.get("email");
        db.update("""
            INSERT INTO entitlement(id,order_id,email,plan_code,frentes,creditos_restantes,expira_em)
            SELECT ?,o.id,o.email,p.code,p.frentes,CASE WHEN p.unidade='VIDEO' THEN 1 ELSE 0 END,now()+interval '30 days'
            FROM purchase_order o JOIN plan p ON p.code=o.plan_code WHERE o.id=? ON CONFLICT (order_id) DO NOTHING""", UUID.randomUUID(), pedido);
        boolean temConta = Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM app_user WHERE lower(email)=? AND disabled_at IS NULL)", Boolean.class, email));
        enviarAcesso(pedido, email, (String) o.get("nome"), temConta);
    }

    /** Enfileira o e-mail de acesso. Conta nova: convite de uso único (7 dias); conta existente: aviso de que o plano já está lá. */
    @Transactional
    String enviarAcesso(UUID pedido, String email, String plano, boolean temConta) {
        if (temConta) {
            String painel = urlPublica.isEmpty() ? "o painel do Arara" : urlPublica;
            db.update("INSERT INTO email_outbox(order_id,para,assunto,corpo) VALUES(?,?,?,?)", pedido, email, "Seu plano do Arara está ativo",
                "Pagamento confirmado. O plano \"" + plano + "\" já está na sua conta (vale por 30 dias). Entre em " + painel + ".");
            return null;
        }
        String codigo = Sessoes.novoToken();
        db.update("INSERT INTO user_invite(code_hash,email,role,frentes,expires_at,order_id) VALUES(?,?,'USER','{}',now()+interval '7 days',?)", Sessoes.sha256(codigo), email, pedido);
        String link = (urlPublica.isEmpty() ? "" : urlPublica + "/") + "#/convite/" + codigo;
        db.update("INSERT INTO email_outbox(order_id,para,assunto,corpo,link) VALUES(?,?,?,?,?)", pedido, email, "Crie sua conta no Arara",
            "Pagamento confirmado: " + plano + ".\n\nCrie sua conta pelo link abaixo (vale 7 dias e só funciona uma vez). Você vai escolher uma senha e cadastrar a verificação em duas etapas:\n\n" + link
            + "\n\nSe não foi você, ignore esta mensagem.", link);
        return link;
    }
}
