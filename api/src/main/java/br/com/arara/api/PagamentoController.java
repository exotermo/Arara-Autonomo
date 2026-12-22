package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

/** Rotas públicas (sem login): planos, pedido com Pix e acompanhamento. Quem compra ainda não tem conta; o convite vem depois do pagamento. */
@RestController
@RequestMapping("/api/v1/public")
class PagamentoController {
    private static final Logger log = LoggerFactory.getLogger(PagamentoController.class);
    private final JdbcTemplate db;
    private final MercadoPago mp;
    private final Pagamentos pagamentos;
    private final Autenticacao auth;
    private final EmailWorker mensagens;
    private final Presets presets;
    private final String suporteEmail, suporteWhatsapp;
    PagamentoController(JdbcTemplate db, MercadoPago mp, Pagamentos pagamentos, Autenticacao auth, EmailWorker mensagens, Presets presets,
                        @Value("${ARARA_SUPORTE_EMAIL:}") String suporteEmail, @Value("${ARARA_SUPORTE_WHATSAPP:}") String suporteWhatsapp,
                        @Value("${ARARA_PLANO_TESTE:false}") boolean planoTeste) {
        this.db = db; this.mp = mp; this.pagamentos = pagamentos; this.auth = auth; this.mensagens = mensagens; this.presets = presets;
        this.suporteEmail = suporteEmail.strip(); this.suporteWhatsapp = suporteWhatsapp.replaceAll("[^0-9]", "");
        this.planoTeste = planoTeste;
    }
    /** ARARA_PLANO_TESTE=1 mostra o plano interno de R$ 1 (compra real de ponta a ponta com reembolso). */
    private final boolean planoTeste;

    /** Quem vende e como falar com alguém: aparece no checkout e no recibo para o comprador saber com quem está tratando. */
    private Map<String, Object> confianca() {
        var c = new LinkedHashMap<String, Object>();
        c.put("vendedor", pagamentos.vendedor().isEmpty() ? null : pagamentos.vendedor());
        c.put("suporteEmail", suporteEmail.isEmpty() ? null : suporteEmail);
        c.put("suporteWhatsapp", suporteWhatsapp.isEmpty() ? null : suporteWhatsapp);
        c.put("processador", "Mercado Pago");
        c.put("emailAtivo", mensagens.ativo());
        c.put("whatsappAtivo", mensagens.whatsappAtivo());
        return c;
    }

    @GetMapping("/planos") @SuppressWarnings("unchecked")
    Map<String, Object> planos() {
        var r = new LinkedHashMap<String, Object>(Map.of("pagamentoDisponivel", mp.configurado(), "vagasRestantes", pagamentos.vagasRestantes(), "vagasDia", pagamentos.vagasDia(), "items", db.queryForList("""
            SELECT code,nome,descricao,preco_centavos AS "precoCentavos",unidade,creditos,validade_dias AS "validadeDias",destaque,array_to_string(inclui,chr(10)) AS inclui,
                   array_to_string(frentes,',') AS frentes FROM plan WHERE ativo AND (publico OR ?) ORDER BY ordem""", planoTeste)));
        for (var it : (java.util.List<Map<String, Object>>) r.get("items")) {
            String inc = (String) it.get("inclui");
            it.put("inclui", inc == null || inc.isEmpty() ? java.util.List.of() : java.util.List.of(inc.split("\n")));
        }
        r.put("custoPresets", presets.custosDoSistema()); r.put("custoPresetPadrao", 1);
        r.put("extras", db.queryForList("SELECT code,nome,descricao,preco_centavos AS \"precoCentavos\" FROM extra WHERE ativo ORDER BY ordem"));
        r.putAll(confianca());
        return r;
    }

    /**
     * Recibo público pelo código do pedido: só o que prova o pagamento (plano, valor, data, operação no Mercado Pago), nunca e-mail
     * nem telefone. Com ?v=<código de verificação> diz se ele confere com o comprovante gravado.
     */
    @GetMapping("/recibos/{codigo}")
    Map<String, Object> recibo(@PathVariable String codigo, @RequestParam(name = "v", required = false) String v) {
        if (!codigo.toUpperCase().matches("ARA-[0-9A-Z]{4}-[0-9A-Z]{4}") || (v != null && v.length() > 40))
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Comprovante não encontrado");
        var rows = db.queryForList("""
            SELECT o.status,o.valor_centavos AS "valorCentavos",p.nome AS plano,o.pago_em AS "pagoEm",o.reembolsado_em AS "reembolsadoEm",o.mp_payment_id,o.comprovante
            FROM purchase_order o JOIN plan p ON p.code=o.plan_code WHERE o.codigo=? AND o.status IN ('PAGO','REEMBOLSADO')""", codigo.toUpperCase());
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Comprovante não encontrado");
        var o = rows.getFirst();
        var r = new LinkedHashMap<String, Object>();
        r.put("codigo", codigo.toUpperCase()); r.put("status", o.get("status")); r.put("plano", o.get("plano")); r.put("valorCentavos", o.get("valorCentavos"));
        r.put("pagoEm", o.get("pagoEm")); r.put("reembolsadoEm", o.get("reembolsadoEm"));
        String mpId = (String) o.get("mp_payment_id");
        r.put("operacaoFinal", mpId == null || mpId.length() < 4 ? null : mpId.substring(mpId.length() - 4));
        String ver = Pagamentos.verificacao((String) o.get("comprovante"));
        if (v != null) r.put("verificacaoConfere", ver != null && java.security.MessageDigest.isEqual(
            ver.replace("-", "").getBytes(java.nio.charset.StandardCharsets.UTF_8), v.replaceAll("[^0-9A-Fa-f]", "").toUpperCase().getBytes(java.nio.charset.StandardCharsets.UTF_8)));
        r.putAll(confianca());
        r.remove("emailAtivo"); r.remove("whatsappAtivo");
        return r;
    }

    record PedidoIn(@NotBlank @Email @Size(max = 200) String email, @NotBlank @Pattern(regexp = "[a-z0-9-]{2,40}") String plano,
                    @AssertTrue(message = "Aceite os termos para continuar") Boolean aceiteTermos,
                    @NotBlank(message = "Informe o seu WhatsApp") @Size(max = 30) String telefone, Boolean aceiteWhatsapp,
                    @Size(max = 8) java.util.List<@Pattern(regexp = "[a-z0-9-]{2,40}") String> extras) {}

    @PostMapping("/pedidos") @ResponseStatus(HttpStatus.CREATED)
    Map<String, Object> pedir(@Valid @RequestBody PedidoIn in, HttpServletRequest req) {
        if (!auth.csrfOk(req)) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        if (!mp.configurado()) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Pagamento ainda não disponível");
        var plano = db.queryForList("SELECT code,nome,preco_centavos FROM plan WHERE code=? AND ativo AND (publico OR ?)", in.plano(), planoTeste);
        if (plano.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Plano não encontrado");
        String email = Autenticacao.normalizarEmail(in.email());
        String telefone = Pagamentos.celular(in.telefone());
        if (telefone == null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Informe um celular com DDD, por exemplo (11) 91234-5678");
        // Cada pedido cria uma cobrança de verdade: poucos pedidos em aberto por e-mail e por IP.
        if (db.queryForObject("SELECT count(*) FROM purchase_order WHERE lower(email)=? AND status='PENDENTE' AND created_at>now()-interval '1 hour'", Integer.class, email) >= 3
            || db.queryForObject("SELECT count(*) FROM purchase_order WHERE ip=? AND created_at>now()-interval '1 hour'", Integer.class, Autenticacao.ip(req)) >= 10)
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "Muitos pedidos seguidos. Tente de novo mais tarde");
        UUID id = UUID.randomUUID(), idem = UUID.randomUUID();
        String token = Sessoes.novoToken();
        long centavos = ((Number) plano.getFirst().get("preco_centavos")).longValue();
        // Extras do checkout: cada código vale uma vez e precisa estar ativo; o total do Pix é plano + extras.
        var extras = in.extras() == null ? java.util.List.<String>of() : in.extras().stream().distinct().toList();
        var escolhidos = extras.isEmpty() ? java.util.List.<Map<String, Object>>of()
            : db.queryForList("SELECT code,nome,preco_centavos FROM extra WHERE ativo AND code = ANY(string_to_array(?, ','))", String.join(",", extras));
        if (escolhidos.size() != extras.size()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Um dos extras escolhidos não está mais disponível");
        for (var e : escolhidos) centavos += ((Number) e.get("preco_centavos")).longValue();
        String nomePix = (String) plano.getFirst().get("nome") + (escolhidos.isEmpty() ? "" : " + " + escolhidos.size() + (escolhidos.size() == 1 ? " extra" : " extras"));
        if (!pagamentos.reservar(id, Sessoes.sha256(token), in.plano(), email, telefone, !Boolean.FALSE.equals(in.aceiteWhatsapp()), centavos, idem, Autenticacao.ip(req))) {   // acabaram as vagas de hoje: fica na lista de espera
            var r = new LinkedHashMap<String, Object>(visao(id));
            r.put("token", token); r.put("vagasRestantes", 0);
            return r;
        }
        if (!extras.isEmpty()) db.update("UPDATE purchase_order SET extras=string_to_array(?, ',') WHERE id=?", String.join(",", extras), id);
        JsonNode pg;
        try { pg = mp.criarPix(id, idem, centavos, email, nomePix, 30); }
        catch (RuntimeException e) { db.update("UPDATE purchase_order SET status='CANCELADO' WHERE id=?", id); throw e; }
        JsonNode dados = pg.path("point_of_interaction").path("transaction_data");
        String mpId = pg.path("id").asText("");
        if (!MercadoPago.idValido(mpId) || dados.path("qr_code").asText("").isEmpty()) {
            db.update("UPDATE purchase_order SET status='CANCELADO' WHERE id=?", id);
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "O Mercado Pago respondeu de um jeito inesperado. Nada foi cobrado: tente de novo em 1 minuto.");
        }
        db.update("UPDATE purchase_order SET mp_payment_id=?,mp_status=?,qr_code=?,qr_code_base64=?,ticket_url=?,expira_em=now()+interval '30 minutes' WHERE id=?",
            mpId, pg.path("status").asText(""), dados.path("qr_code").asText(), dados.path("qr_code_base64").asText(null), dados.path("ticket_url").asText(null), id);
        var r = new LinkedHashMap<String, Object>(visao(id));
        r.put("token", token);   // aparece só nesta resposta
        return r;
    }

    @GetMapping("/pedidos/{token}")
    Map<String, Object> pedido(@PathVariable @Size(min = 20, max = 100) String token) {
        var rows = db.queryForList("SELECT id,status,mp_payment_id,ultima_conferencia FROM purchase_order WHERE token_hash=?", Sessoes.sha256(token));
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        UUID id = (UUID) rows.getFirst().get("id");
        if ("PENDENTE".equals(rows.getFirst().get("status")) && rows.getFirst().get("mp_payment_id") != null) conferirSeCabe(id);
        return visao(id);
    }

    /** Consulta o provedor no máximo a cada 5 s por pedido, para o acompanhamento e o webhook não virarem enxurrada de chamadas. */
    private void conferirSeCabe(UUID id) {
        boolean cabe = db.update("UPDATE purchase_order SET ultima_conferencia=now() WHERE id=? AND (ultima_conferencia IS NULL OR ultima_conferencia<now()-interval '5 seconds')", id) == 1;
        if (!cabe) return;
        try {
            boolean vencido = Boolean.TRUE.equals(db.queryForObject("SELECT status='PENDENTE' AND expira_em<now() FROM purchase_order WHERE id=?", Boolean.class, id));
            if (vencido) pagamentos.expirar(id); else pagamentos.sincronizar(id);
        } catch (RuntimeException e) { log.warn("Não consegui conferir o pagamento do pedido {}", id); }
    }

    private Map<String, Object> visao(UUID id) {
        var o = db.queryForMap("""
            SELECT o.status,o.valor_centavos AS "valorCentavos",p.nome AS plano,p.descricao,o.expira_em AS "expiraEm",o.qr_code,o.qr_code_base64,o.ticket_url,
                   o.codigo,o.email,o.telefone,o.aceite_whatsapp_em IS NOT NULL AS whatsapp,o.mp_payment_id,o.pago_em AS "pagoEm",o.comprovante,o.created_at AS "criadoEm"
            FROM purchase_order o JOIN plan p ON p.code=o.plan_code WHERE o.id=?""", id);
        var r = new LinkedHashMap<String, Object>();
        boolean aberto = "PENDENTE".equals(o.get("status"));
        r.put("status", o.get("status")); r.put("plano", o.get("plano")); r.put("descricao", o.get("descricao")); r.put("valorCentavos", o.get("valorCentavos"));
        r.put("expiraEm", o.get("expiraEm")); r.put("criadoEm", o.get("criadoEm")); r.put("codigo", o.get("codigo"));
        r.put("emailMascarado", Pagamentos.mascararEmail((String) o.get("email")));
        r.put("telefoneMascarado", Pagamentos.mascararTelefone((String) o.get("telefone")));
        r.put("comprovanteWhatsapp", o.get("whatsapp"));
        if (aberto) { r.put("copiaECola", o.get("qr_code")); r.put("qrCodeBase64", o.get("qr_code_base64")); }
        if ("PAGO".equals(o.get("status"))) {   // o próprio comprador (dono do token) vê o comprovante completo
            r.put("operacaoMercadoPago", o.get("mp_payment_id")); r.put("pagoEm", o.get("pagoEm"));
            r.put("verificacao", Pagamentos.verificacao((String) o.get("comprovante")));
        }
        r.putAll(confianca());
        return r;
    }

    /** Notificação do Mercado Pago. O corpo não é confiável: só usamos o id para consultar o pagamento na fonte; sempre responde 200. */
    @PostMapping("/mercadopago/webhook")
    Map<String, Object> webhook(@RequestBody(required = false) JsonNode corpo, @RequestParam(name = "data.id", required = false) String dataIdQuery,
                                @RequestHeader(name = "x-signature", required = false) String assinatura,
                                @RequestHeader(name = "x-request-id", required = false) String requisicao) {
        String dataId = dataIdQuery != null ? dataIdQuery : corpo == null ? null : corpo.path("data").path("id").asText(null);
        if (!MercadoPago.idValido(dataId)) return Map.of("ok", true);
        var rows = db.queryForList("SELECT id,status FROM purchase_order WHERE mp_payment_id=?", dataId);
        if (rows.isEmpty()) return Map.of("ok", true);
        UUID id = (UUID) rows.getFirst().get("id");
        boolean assinaturaOk = mp.assinaturaConfere(assinatura, requisicao, dataId);
        // CANCELADO entra também: um Pix pago no limite do vencimento ainda precisa ser reconhecido quando o aviso chegar.
        boolean pendente = "PENDENTE".equals(rows.getFirst().get("status")) || "CANCELADO".equals(rows.getFirst().get("status"));
        db.update("INSERT INTO payment_event(order_id,mp_payment_id,assinatura_ok,conferiu) VALUES(?,?,?,?)", id, dataId, mp.temSegredo() ? assinaturaOk : null, pendente);
        if (mp.temSegredo() && !assinaturaOk) log.warn("Webhook do pedido {} com assinatura que não confere (só registrado; o pagamento é conferido na fonte)", id);
        if (pendente) conferirSeCabe(id);
        return Map.of("ok", true);
    }
}
