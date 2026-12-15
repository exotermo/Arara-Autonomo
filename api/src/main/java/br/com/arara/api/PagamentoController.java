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
    PagamentoController(JdbcTemplate db, MercadoPago mp, Pagamentos pagamentos, Autenticacao auth) { this.db = db; this.mp = mp; this.pagamentos = pagamentos; this.auth = auth; }

    @GetMapping("/planos")
    Map<String, Object> planos() {
        return Map.of("pagamentoDisponivel", mp.configurado(), "vagasRestantes", pagamentos.vagasRestantes(), "vagasDia", pagamentos.vagasDia(), "items", db.queryForList("""
            SELECT code,nome,descricao,preco_centavos AS "precoCentavos",unidade,
                   array_to_string(frentes,',') AS frentes FROM plan WHERE ativo ORDER BY ordem"""));
    }

    record PedidoIn(@NotBlank @Email @Size(max = 200) String email, @NotBlank @Pattern(regexp = "[a-z0-9-]{2,40}") String plano,
                    @AssertTrue(message = "Aceite os termos para continuar") Boolean aceiteTermos) {}

    @PostMapping("/pedidos") @ResponseStatus(HttpStatus.CREATED)
    Map<String, Object> pedir(@Valid @RequestBody PedidoIn in, HttpServletRequest req) {
        if (!auth.csrfOk(req)) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        if (!mp.configurado()) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Pagamento ainda não disponível");
        var plano = db.queryForList("SELECT code,nome,preco_centavos FROM plan WHERE code=? AND ativo", in.plano());
        if (plano.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Plano não encontrado");
        String email = Autenticacao.normalizarEmail(in.email());
        // Cada pedido cria uma cobrança de verdade: poucos pedidos em aberto por e-mail e por IP.
        if (db.queryForObject("SELECT count(*) FROM purchase_order WHERE lower(email)=? AND status='PENDENTE' AND created_at>now()-interval '1 hour'", Integer.class, email) >= 3
            || db.queryForObject("SELECT count(*) FROM purchase_order WHERE ip=? AND created_at>now()-interval '1 hour'", Integer.class, Autenticacao.ip(req)) >= 10)
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "Muitos pedidos seguidos. Tente de novo mais tarde");
        UUID id = UUID.randomUUID(), idem = UUID.randomUUID();
        String token = Sessoes.novoToken();
        long centavos = ((Number) plano.getFirst().get("preco_centavos")).longValue();
        if (!pagamentos.reservar(id, Sessoes.sha256(token), in.plano(), email, centavos, idem, Autenticacao.ip(req))) {   // acabaram as vagas de hoje: fica na lista de espera
            var r = new LinkedHashMap<String, Object>(visao(id));
            r.put("token", token); r.put("vagasRestantes", 0);
            return r;
        }
        JsonNode pg;
        try { pg = mp.criarPix(id, idem, centavos, email, (String) plano.getFirst().get("nome"), 30); }
        catch (RuntimeException e) { db.update("UPDATE purchase_order SET status='CANCELADO' WHERE id=?", id); throw e; }
        JsonNode dados = pg.path("point_of_interaction").path("transaction_data");
        String mpId = pg.path("id").asText("");
        if (!MercadoPago.idValido(mpId) || dados.path("qr_code").asText("").isEmpty()) {
            db.update("UPDATE purchase_order SET status='CANCELADO' WHERE id=?", id);
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "Resposta inesperada do provedor de pagamento");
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
        try { pagamentos.sincronizar(id); } catch (RuntimeException e) { log.warn("Não consegui conferir o pagamento do pedido {}", id); }
    }

    private Map<String, Object> visao(UUID id) {
        var o = db.queryForMap("""
            SELECT o.status,o.valor_centavos AS "valorCentavos",p.nome AS plano,o.expira_em AS "expiraEm",o.qr_code,o.qr_code_base64,o.ticket_url
            FROM purchase_order o JOIN plan p ON p.code=o.plan_code WHERE o.id=?""", id);
        var r = new LinkedHashMap<String, Object>();
        boolean aberto = "PENDENTE".equals(o.get("status"));
        r.put("status", o.get("status")); r.put("plano", o.get("plano")); r.put("valorCentavos", o.get("valorCentavos")); r.put("expiraEm", o.get("expiraEm"));
        if (aberto) { r.put("copiaECola", o.get("qr_code")); r.put("qrCodeBase64", o.get("qr_code_base64")); }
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
        boolean pendente = "PENDENTE".equals(rows.getFirst().get("status"));
        db.update("INSERT INTO payment_event(order_id,mp_payment_id,assinatura_ok,conferiu) VALUES(?,?,?,?)", id, dataId, mp.temSegredo() ? assinaturaOk : null, pendente);
        if (mp.temSegredo() && !assinaturaOk) log.warn("Webhook do pedido {} com assinatura que não confere (só registrado; o pagamento é conferido na fonte)", id);
        if (pendente) conferirSeCabe(id);
        return Map.of("ok", true);
    }
}
