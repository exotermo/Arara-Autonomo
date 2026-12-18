package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.UUID;
import java.util.regex.Pattern;

/**
 * Cliente mínimo da API de pagamentos do Mercado Pago (Pix): criar, consultar e reembolsar.
 * O token só vem do ambiente e nunca vai a log. O resultado de um pagamento só vale quando consultado aqui, nunca pelo corpo de um webhook.
 */
@Component
class MercadoPago {
    private static final Logger log = LoggerFactory.getLogger(MercadoPago.class);
    private static final Pattern ID = Pattern.compile("[0-9]{1,20}");
    private static final DateTimeFormatter DATA = DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss.SSSxxx");
    private final String token, base, publicUrl, segredo;
    private final ObjectMapper json;
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(8)).build();

    MercadoPago(@Value("${ARARA_MP_ACCESS_TOKEN:}") String token, @Value("${ARARA_MP_BASE_URL:https://api.mercadopago.com}") String base,
                @Value("${ARARA_PUBLIC_URL:}") String publicUrl, @Value("${ARARA_MP_WEBHOOK_SECRET:}") String segredo, ObjectMapper json) {
        this.token = token.strip(); this.base = base.replaceAll("/+$", ""); this.publicUrl = publicUrl.replaceAll("/+$", ""); this.segredo = segredo.strip(); this.json = json;
        var u = URI.create(this.base);
        boolean local = "127.0.0.1".equals(u.getHost()) || "localhost".equals(u.getHost());
        if (!"https".equals(u.getScheme()) && !local) throw new IllegalArgumentException("ARARA_MP_BASE_URL precisa ser HTTPS");
        if (!this.publicUrl.isEmpty() && !this.publicUrl.startsWith("https://")) throw new IllegalArgumentException("ARARA_PUBLIC_URL precisa ser HTTPS");
    }

    boolean configurado() { return !token.isEmpty(); }
    boolean temSegredo() { return !segredo.isEmpty(); }
    static String reais(long centavos) { return BigDecimal.valueOf(centavos).movePointLeft(2).setScale(2, RoundingMode.UNNECESSARY).toPlainString(); }
    static boolean idValido(String id) { return id != null && ID.matcher(id).matches(); }

    /** Cria um pagamento Pix. external_reference é o id do pedido; a chave de idempotência evita cobrança em dobro numa repetição. */
    JsonNode criarPix(UUID pedido, UUID idem, long centavos, String email, String descricao, int minutosValidade) {
        var corpo = json.createObjectNode();
        corpo.put("transaction_amount", new BigDecimal(reais(centavos)));
        corpo.put("payment_method_id", "pix");
        corpo.put("description", descricao.length() > 200 ? descricao.substring(0, 200) : descricao);
        corpo.put("external_reference", pedido.toString());
        corpo.putObject("payer").put("email", email);
        corpo.put("date_of_expiration", DATA.format(OffsetDateTime.now(ZoneOffset.UTC).plusMinutes(minutosValidade)));
        if (!publicUrl.isEmpty()) corpo.put("notification_url", publicUrl + "/api/v1/public/mercadopago/webhook");
        return chamar("POST", "/v1/payments", corpo.toString(), idem);
    }

    JsonNode obter(String id) {
        if (!idValido(id)) throw new IllegalArgumentException("id de pagamento inválido");
        return chamar("GET", "/v1/payments/" + id, null, null);
    }

    /** Cancela um Pix ainda não pago (vencido): depois disso o QR não pode mais ser pago. Se já foi aprovado, o Mercado Pago recusa e nada muda. */
    JsonNode cancelar(String id) {
        if (!idValido(id)) throw new IllegalArgumentException("id de pagamento inválido");
        return chamar("PUT", "/v1/payments/" + id, "{\"status\":\"cancelled\"}", null);
    }

    JsonNode reembolsar(String id, UUID idem) {
        if (!idValido(id)) throw new IllegalArgumentException("id de pagamento inválido");
        return chamar("POST", "/v1/payments/" + id + "/refunds", "{}", idem);
    }

    private JsonNode chamar(String metodo, String caminho, String corpo, UUID idem) {
        var rb = HttpRequest.newBuilder(URI.create(base + caminho)).timeout(Duration.ofSeconds(20))
            .header("Authorization", "Bearer " + token).header("Accept", "application/json");
        if (idem != null) rb.header("X-Idempotency-Key", idem.toString());
        if (corpo != null) rb.header("Content-Type", "application/json").method(metodo, HttpRequest.BodyPublishers.ofString(corpo));
        else rb.method(metodo, HttpRequest.BodyPublishers.noBody());
        try {
            var r = http.send(rb.build(), HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            if (r.statusCode() / 100 != 2) {
                log.warn("Mercado Pago {} {} respondeu {}", metodo, caminho.replaceAll("[0-9]{6,}", "#"), r.statusCode());   // sem corpo: pode ter dados do pagador
                // Nunca 502: atrás da Cloudflare um 502 vira a página de erro dela, que assusta quem está pagando.
                int st = r.statusCode();
                if (st == 400 || st == 403 || st == 422)
                    throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY, "O Mercado Pago recusou este pedido. Confira o e-mail informado e tente de novo.");
                throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "O Mercado Pago está instável agora. Nada foi cobrado: tente de novo em 1 minuto.");
            }
            return json.readTree(r.body());
        } catch (java.io.IOException e) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "O Mercado Pago não respondeu. Nada foi cobrado: tente de novo em 1 minuto.");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "O Mercado Pago não respondeu. Nada foi cobrado: tente de novo em 1 minuto.");
        }
    }

    /**
     * Confere x-signature ("ts=...,v1=..."). Manifesto usado: "id:{data.id em minúsculas};request-id:{x-request-id};ts:{ts};" com HMAC-SHA256 em hexadecimal.
     * ATENÇÃO: o manifesto veio de conhecimento prévio, a documentação oficial lida não o descreve. Por isso o resultado é só um sinal
     * registrado: o pagamento nunca é confirmado por ele, e sim pela consulta {@link #obter}.
     */
    boolean assinaturaConfere(String xSignature, String xRequestId, String dataId) {
        if (segredo.isEmpty() || xSignature == null || dataId == null) return false;
        String ts = null, v1 = null;
        for (String parte : xSignature.split(",")) {
            String[] kv = parte.trim().split("=", 2);
            if (kv.length == 2 && kv[0].equals("ts")) ts = kv[1];
            if (kv.length == 2 && kv[0].equals("v1")) v1 = kv[1];
        }
        if (ts == null || v1 == null) return false;
        try {
            var mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(segredo.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
            String manifesto = "id:" + dataId.toLowerCase() + ";request-id:" + (xRequestId == null ? "" : xRequestId) + ";ts:" + ts + ";";
            String esperado = java.util.HexFormat.of().formatHex(mac.doFinal(manifesto.getBytes(StandardCharsets.UTF_8)));
            return MessageDigest.isEqual(esperado.getBytes(StandardCharsets.UTF_8), v1.toLowerCase().getBytes(StandardCharsets.UTF_8));
        } catch (java.security.GeneralSecurityException e) { return false; }
    }
}
