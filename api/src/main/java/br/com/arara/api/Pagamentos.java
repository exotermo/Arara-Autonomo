package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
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
    private static final org.slf4j.Logger log = org.slf4j.LoggerFactory.getLogger(Pagamentos.class);
    private final JdbcTemplate db;
    private final MercadoPago mp;
    private final int vagasDia;
    private final String urlPublica;
    private final TransactionTemplate tx;
    private final String vendedor, suporteEmail, suporteWhatsapp;
    Pagamentos(JdbcTemplate db, MercadoPago mp, PlatformTransactionManager tm, @Value("${ARARA_VAGAS_DIA:5}") int vagasDia, @Value("${ARARA_PUBLIC_URL:}") String urlPublica,
               @Value("${ARARA_VENDEDOR_NOME:}") String vendedor,
               @Value("${ARARA_SUPORTE_EMAIL:}") String suporteEmail, @Value("${ARARA_SUPORTE_WHATSAPP:}") String suporteWhatsapp) {
        this.db = db; this.mp = mp; this.tx = new TransactionTemplate(tm); this.vagasDia = Math.max(0, vagasDia); this.urlPublica = urlPublica.replaceAll("/+$", "");
        this.vendedor = vendedor.strip();
        this.suporteEmail = suporteEmail.strip(); this.suporteWhatsapp = suporteWhatsapp.strip();
    }

    private static final java.security.SecureRandom RNG = new java.security.SecureRandom();
    private static final String BASE32 = "0123456789ABCDEFGHJKMNPQRSTVWXYZ";   // Crockford: sem I, L, O, U (não confunde ao ditar)

    /** Código do pedido para o cliente citar no suporte e conferir o comprovante: ARA-XXXX-XXXX (40 bits aleatórios). */
    static String novoCodigo() {
        var b = new StringBuilder("ARA-");
        for (int i = 0; i < 8; i++) { if (i == 4) b.append('-'); b.append(BASE32.charAt(RNG.nextInt(32))); }
        return b.toString();
    }

    /** Código de verificação mostrado ao cliente: os 16 primeiros caracteres do comprovante, em blocos de 4. */
    static String verificacao(String comprovante) {
        if (comprovante == null || comprovante.length() < 16) return null;
        String c = comprovante.substring(0, 16);
        return c.substring(0, 4) + "-" + c.substring(4, 8) + "-" + c.substring(8, 12) + "-" + c.substring(12, 16);
    }

    /** Celular brasileiro só com dígitos e 55 na frente; null se não for celular válido (DDD + 9 + 8 dígitos). */
    static String celular(String bruto) {
        if (bruto == null) return null;
        String d = bruto.replaceAll("[^0-9]", "");
        if (d.length() == 11) d = "55" + d;
        return d.matches("55[1-9][0-9]9[0-9]{8}") ? d : null;
    }

    static String mascararTelefone(String t) {
        if (t == null || t.length() != 13) return null;
        return "(" + t.substring(2, 4) + ") " + t.charAt(4) + "••••-" + t.substring(9);
    }

    static String mascararEmail(String e) {
        int at = e == null ? -1 : e.indexOf('@');
        if (at < 1) return null;
        return e.substring(0, Math.min(2, at)) + "•••" + e.substring(at);
    }

    String vendedor() { return vendedor; }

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
    boolean reservar(UUID id, String tokenHash, String plano, String email, String telefone, boolean aceiteWhatsapp, long centavos, UUID idem, String ip) {
        db.queryForObject("SELECT pg_advisory_xact_lock(8301)", Object.class);
        boolean tem = temPreviaVigente(email) || vagasOcupadas() < vagasDia;
        db.update("""
            INSERT INTO purchase_order(id,token_hash,plan_code,email,telefone,aceite_whatsapp_em,codigo,status,valor_centavos,idem_key,aceite_termos_em,ip)
            VALUES(?,?,?,?,?,CASE WHEN ? THEN now() END,?,?,?,?,now(),?)""",
            id, tokenHash, plano, email, telefone, aceiteWhatsapp && telefone != null, novoCodigo(), tem ? "PENDENTE" : "ESGOTADO", centavos, idem, ip);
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
                    // CANCELADO também: se o Pix foi pago no último segundo e só depois o vencimento o cancelou aqui, o dinheiro entrou e o acesso é devido.
                    boolean marcou = db.update("UPDATE purchase_order SET status='PAGO',pago_em=now() WHERE id=? AND status IN ('PENDENTE','CANCELADO')", pedido) == 1;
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

    /**
     * Pix vencido: confere na fonte e, se ainda não foi pago, cancela no Mercado Pago (o QR deixa de valer) e aqui.
     * Se o cancelamento lá falhar, cancela aqui mesmo assim; um pagamento que chegue depois ainda é aceito por {@link #sincronizar}.
     */
    void expirar(UUID pedido) {
        if (sincronizar(pedido)) return;
        var rows = db.queryForList("SELECT mp_payment_id FROM purchase_order WHERE id=? AND status='PENDENTE' AND expira_em<now()", pedido);
        if (rows.isEmpty()) return;
        String mpId = (String) rows.getFirst().get("mp_payment_id");
        if (mpId != null) {
            try { mp.cancelar(mpId); if (sincronizar(pedido)) return; }
            catch (RuntimeException e) { log.warn("Não consegui cancelar no Mercado Pago o Pix vencido do pedido {}", pedido); }
        }
        db.update("UPDATE purchase_order SET status='CANCELADO' WHERE id=? AND status='PENDENTE' AND expira_em<now()", pedido);
    }

    /** Quem fechou a página também tem o Pix vencido cancelado (e a vaga do dia devolvida). */
    @Scheduled(fixedDelayString = "${ARARA_PIX_VENCIDO_POLL_MS:60000}", initialDelay = 20_000)
    void varrerVencidos() {
        for (UUID id : db.queryForList("SELECT id FROM purchase_order WHERE status='PENDENTE' AND expira_em<now()-interval '1 minute' ORDER BY expira_em LIMIT 20", UUID.class)) {
            try { expirar(id); } catch (RuntimeException e) { log.warn("Falha ao expirar o pedido {}", id); }
        }
    }

    /** Reembolso ou estorno: o plano deixa de valer agora e o convite ainda não usado é cancelado. */
    @Transactional
    void revogarAcesso(UUID pedido) {
        db.update("UPDATE entitlement SET expira_em=now(),creditos_restantes=0 WHERE order_id=? AND expira_em>now()", pedido);
        db.update("UPDATE user_invite SET used_at=now() WHERE order_id=? AND used_at IS NULL", pedido);
        db.update("UPDATE email_outbox SET status='FALHOU',link=NULL,corpo='[cancelado]' WHERE order_id=? AND status='PENDENTE'", pedido);
        var o = db.queryForMap("SELECT codigo,valor_centavos FROM purchase_order WHERE id=?", pedido);   // depois do cancelamento, para este aviso ficar na fila
        avisarWhatsapp(pedido, "Arara: reembolso confirmado",
            "Devolvemos R$ " + MercadoPago.reais(((Number) o.get("valor_centavos")).longValue()).replace('.', ',') + " do pedido " + o.get("codigo")
            + ", pelo mesmo meio de pagamento. O acesso deste pedido foi encerrado." + contatos());
    }

    /** Pedido pago: libera o plano (créditos e validade do plano) e avisa por e-mail (convite se ainda não há conta com esse e-mail). Só roda uma vez por pedido. */
    @Transactional
    void aoPagar(UUID pedido) {
        var o = db.queryForMap("""
            SELECT o.email,p.nome,p.frentes,p.unidade,p.code FROM purchase_order o JOIN plan p ON p.code=o.plan_code WHERE o.id=?""", pedido);
        String email = (String) o.get("email");
        db.update("""
            INSERT INTO entitlement(id,order_id,email,plan_code,frentes,creditos_restantes,expira_em)
            SELECT ?,o.id,o.email,p.code,p.frentes,p.creditos,now()+make_interval(days => p.validade_dias)
            FROM purchase_order o JOIN plan p ON p.code=o.plan_code WHERE o.id=? ON CONFLICT (order_id) DO NOTHING""", UUID.randomUUID(), pedido);
        boolean temConta = Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM app_user WHERE lower(email)=? AND disabled_at IS NULL)", Boolean.class, email));
        String recibo = comprovar(pedido);
        enviarAcesso(pedido, email, (String) o.get("nome"), temConta, recibo);
    }

    /**
     * Gera o comprovante do pedido pago (uma vez): SHA-256 de código, operação no Mercado Pago, valor, data e 16 bytes aleatórios.
     * Não precisa de chave: ele só vale porque está gravado aqui, e o cliente confere em /#/recibo/<código>. Devolve o texto do recibo.
     */
    String comprovar(UUID pedido) {
        byte[] sal = new byte[16]; RNG.nextBytes(sal);
        var o = db.queryForMap("""
            SELECT o.codigo,o.mp_payment_id,o.valor_centavos,o.comprovante,p.nome,
                   to_char(o.pago_em AT TIME ZONE 'America/Sao_Paulo','DD/MM/YYYY HH24:MI') AS quando,o.pago_em::text AS pago
            FROM purchase_order o JOIN plan p ON p.code=o.plan_code WHERE o.id=?""", pedido);
        String codigo = (String) o.get("codigo");
        if (codigo == null) { codigo = novoCodigo(); db.update("UPDATE purchase_order SET codigo=? WHERE id=? AND codigo IS NULL", codigo, pedido); }
        String comprovante = (String) o.get("comprovante");
        if (comprovante == null) {
            try {
                var md = java.security.MessageDigest.getInstance("SHA-256");
                md.update((codigo + "|" + o.get("mp_payment_id") + "|" + o.get("valor_centavos") + "|" + o.get("pago") + "|").getBytes(java.nio.charset.StandardCharsets.UTF_8));
                md.update(sal);
                comprovante = java.util.HexFormat.of().withUpperCase().formatHex(md.digest());
            } catch (java.security.NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
            db.update("UPDATE purchase_order SET comprovante=? WHERE id=? AND comprovante IS NULL", comprovante, pedido);
        }
        String valor = "R$ " + MercadoPago.reais(((Number) o.get("valor_centavos")).longValue()).replace('.', ',');
        return "Pagamento confirmado ✅"
            + "\nPlano: " + o.get("nome")
            + extrasLinha(pedido)
            + "\nValor: " + valor
            + "\nData: " + o.get("quando")
            + "\nPedido: " + codigo
            + "\nOperação no Mercado Pago: " + o.get("mp_payment_id")
            + "\nCódigo de verificação: " + verificacao(comprovante)
            + (urlPublica.isEmpty() ? "" : "\nConfira este comprovante em: " + urlPublica + "/#/recibo/" + codigo)
            + "\n\n" + (vendedor.isEmpty() ? "Arara" : "Vendido por " + vendedor + " (Arara)") + " · pagamento processado pelo Mercado Pago."
            + "\nNunca pedimos senha, código nem pagamento pelo WhatsApp.";
    }

    /** " (10 vídeos, vale por 30 dias)": o que o plano dá, lido do próprio plano. */
    private String validade(UUID pedido) {
        var p = db.queryForMap("SELECT p.creditos,p.validade_dias FROM purchase_order o JOIN plan p ON p.code=o.plan_code WHERE o.id=?", pedido);
        int c = ((Number) p.get("creditos")).intValue();
        return " (" + (c > 0 ? c + (c == 1 ? " vídeo, " : " vídeos, ") : "") + "vale por " + p.get("validade_dias") + " dias)";
    }

    /** Enfileira o e-mail de acesso. Conta nova: convite de uso único (7 dias); conta existente: aviso de que o plano já está lá. */
    @Transactional
    String enviarAcesso(UUID pedido, String email, String plano, boolean temConta) { return enviarAcesso(pedido, email, plano, temConta, null); }

    /** Com recibo, o comprovante vai no fim do e-mail (pagamento recém-confirmado); o reenvio do convite pelo administrador vai sem. */
    String enviarAcesso(UUID pedido, String email, String plano, boolean temConta, String recibo) {
        String rodape = recibo == null ? "" : "\n\n— Comprovante —\n" + recibo + "\n\n" + regraReembolso().replace("*", "") + contatos().replace("*", "");
        if (temConta) {
            String painel = urlPublica.isEmpty() ? "o painel do Arara" : urlPublica;
            db.update("INSERT INTO email_outbox(order_id,para,assunto,corpo) VALUES(?,?,?,?)", pedido, email, "Seu plano do Arara está ativo",
                "Pagamento confirmado. O plano \"" + plano + "\" já está na sua conta" + validade(pedido) + ". Entre em " + painel + "." + rodape);
            agradecer(pedido);
            avisarWhatsapp(pedido, "Arara: seu plano está ativo", "O plano \"" + plano + "\" já está na sua conta. Entre em " + painel + ".");
            return null;
        }
        String codigo = Sessoes.novoToken();
        db.update("INSERT INTO user_invite(code_hash,email,role,frentes,expires_at,order_id) VALUES(?,?,'USER','{}',now()+interval '7 days',?)", Sessoes.sha256(codigo), email, pedido);
        String link = (urlPublica.isEmpty() ? "" : urlPublica + "/") + "#/convite/" + codigo;
        db.update("INSERT INTO email_outbox(order_id,para,assunto,corpo,link) VALUES(?,?,?,?,?)", pedido, email, "Crie sua conta no Arara",
            "Pagamento confirmado: " + plano + ".\n\nCrie sua conta pelo link abaixo (vale 7 dias e só funciona uma vez). Você vai escolher uma senha e cadastrar a verificação em duas etapas:\n\n" + link
            + "\n\nSe não foi você, ignore esta mensagem." + rodape, link);
        agradecer(pedido);
        avisarWhatsapp(pedido, "Arara: crie sua conta", "Seu acesso ao plano " + plano + " está aqui (vale 7 dias e só funciona uma vez; não repasse):\n\n" + link);
        return link;
    }

    /** "\nExtras: a, b" (com o valor de cada um) ou nada. */
    private String extrasLinha(UUID pedido) {
        var l = db.queryForList("SELECT e.nome FROM purchase_order o JOIN extra e ON e.code=ANY(o.extras) WHERE o.id=? ORDER BY e.ordem", String.class, pedido);
        return l.isEmpty() ? "" : "\nExtras: " + String.join(", ", l);
    }

    @Value("${POMBO_OPERATOR_PHONE:}") private String telefoneOperador;

    /** Pedido pago com extras: avisa o operador (WhatsApp) do que entregar e para quem. Uma vez por pedido. */
    private void avisarOperadorDosExtras(UUID pedido) {
        if (telefoneOperador == null || telefoneOperador.isBlank()) return;
        var o = db.queryForList("SELECT codigo,email FROM purchase_order WHERE id=? AND cardinality(extras)>0", pedido);
        if (o.isEmpty() || db.queryForObject("SELECT count(*) FROM email_outbox WHERE order_id=? AND assunto='Arara: extras para entregar'", Integer.class, pedido) > 0) return;
        String nomes = String.join("\n- ", db.queryForList("SELECT e.nome FROM purchase_order o JOIN extra e ON e.code=ANY(o.extras) WHERE o.id=? ORDER BY e.ordem", String.class, pedido));
        db.update("INSERT INTO email_outbox(canal,para,assunto,corpo,order_id) VALUES('WHATSAPP',?,?,?,?)", telefoneOperador.replaceAll("\\D", ""), "Arara: extras para entregar",
            "*🎁 Extras para entregar*\n\nPedido " + o.getFirst().get("codigo") + " (" + o.getFirst().get("email") + ")\n- " + nomes + "\n\nEntregue junto com o vídeo.", pedido);
    }

    /** Vai antes do link: agradecimento, comprovante, como pedir reembolso (a regra publicada em #/termos) e os contatos. */
    private void agradecer(UUID pedido) {
        try { avisarOperadorDosExtras(pedido); } catch (RuntimeException e) { /* o aviso ao operador não pode impedir o convite do cliente */ }
        String recibo = comprovar(pedido);   // idempotente: o reenvio leva o mesmo comprovante
        avisarWhatsapp(pedido, "Obrigado pela sua compra! 💜",
            "Que bom ter você no Arara. Guarde esta mensagem.\n\n" + recibo
            + "\n\n" + regraReembolso()
            + (urlPublica.isEmpty() ? "" : "\nTermos completos: " + urlPublica + "/#/termos")
            + contatos());
    }

    /** Regra aprovada em 21/12/2026: 7 dias de arrependimento (CDC, art. 49) e, depois, só por falha nossa. */
    private static String regraReembolso() {
        return "*Reembolso*\nAté 7 dias depois da compra, você pode desistir e receber o valor todo de volta, sem explicar o motivo, mesmo que já tenha usado o plano. "
            + "Depois desse prazo, devolvemos o valor todo se o vídeo não for entregue em até 24 horas depois de você aprovar o roteiro, se reprovar na verificação de qualidade "
            + "ou se divergir do roteiro aprovado. Para pedir, fale com a gente e informe o número do pedido. Respondemos em até 1 dia útil.";
    }

    private String contatos() {
        var c = new StringBuilder();
        if (!suporteWhatsapp.isEmpty()) c.append("\nWhatsApp: ").append(suporteWhatsapp);
        if (!suporteEmail.isEmpty()) c.append("\nE-mail: ").append(suporteEmail);
        return c.isEmpty() ? "" : "\n\n*Fale com a gente*" + c;
    }

    /** Só para quem deixou o número e aceitou receber por WhatsApp. O texto é apagado do banco depois do envio. */
    private void avisarWhatsapp(UUID pedido, String assunto, String texto) {
        db.update("""
            INSERT INTO email_outbox(order_id,canal,para,assunto,corpo)
            SELECT id,'WHATSAPP',telefone,?,? FROM purchase_order WHERE id=? AND telefone IS NOT NULL AND aceite_whatsapp_em IS NOT NULL""",
            assunto, texto, pedido);
    }
}
