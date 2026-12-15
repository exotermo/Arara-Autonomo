package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import javax.net.ssl.SNIHostName;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;
import java.io.*;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Entrega dos webhooks. Cada entrega é um POST JSON assinado ({@code Arara-Signature: t=<unix>,v1=<HMAC-SHA256 de "t.corpo">}) com um
 * {@code Arara-Event-Id} para o receptor descartar repetições. Repete com espera crescente; só 2xx conta como entregue.
 * O endereço é resolvido e conferido a cada envio e a conexão vai direto ao IP conferido (sem segunda consulta de DNS), então nem um
 * nome que passa a apontar para a rede interna depois do cadastro consegue usar a API como ponte. A resposta nunca é lida além da primeira linha.
 */
@Component
class WebhookWorker {
    private static final Logger log = LoggerFactory.getLogger(WebhookWorker.class);
    static final int MAX_TENTATIVAS = 6, FALHAS_PARA_DESATIVAR = 5;
    static final int[] ESPERAS_S = {60, 300, 1800, 7200, 43200};
    private final JdbcTemplate db;
    private final Cofre cofre;
    private final ObjectMapper json;
    private final boolean permitirLocal;
    private final int esperaFixaS;
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(8)).followRedirects(HttpClient.Redirect.NEVER).build();
    private volatile long ultimaLimpeza;

    WebhookWorker(JdbcTemplate db, Cofre cofre, ObjectMapper json, @Value("${ARARA_WEBHOOK_PERMITIR_LOCAL:false}") boolean permitirLocal,
                  @Value("${ARARA_WEBHOOK_ESPERA_S:0}") int esperaFixaS) {
        this.db = db; this.cofre = cofre; this.json = json; this.permitirLocal = permitirLocal; this.esperaFixaS = esperaFixaS;
    }

    boolean permitirLocal() { return permitirLocal; }

    static String assinar(String segredo, long t, String corpo) {
        try {
            Mac m = Mac.getInstance("HmacSHA256"); m.init(new SecretKeySpec(segredo.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
            return HexFormat.of().formatHex(m.doFinal((t + "." + corpo).getBytes(StandardCharsets.UTF_8)));
        } catch (java.security.GeneralSecurityException e) { throw new IllegalStateException(e); }
    }

    @Scheduled(fixedDelayString = "${ARARA_WEBHOOK_POLL_MS:5000}")
    @Transactional
    public void enviarFila() {
        if (!cofre.disponivel()) return;
        var fila = db.queryForList("""
            SELECT d.id,d.tentativas,d.endpoint_id,e.url,e.segredo_cifrado,ev.id AS ev,ev.tipo,ev.project_id,ev.dados::text AS dados,ev.criado_em
            FROM webhook_delivery d JOIN webhook_endpoint e ON e.id=d.endpoint_id JOIN webhook_event ev ON ev.id=d.event_id
            WHERE d.status='PENDENTE' AND d.proximo_envio<=now() AND e.ativo ORDER BY d.id LIMIT 5 FOR UPDATE OF d SKIP LOCKED""");
        for (var m : fila) enviar(m);
        limpar();
    }

    private void enviar(Map<String, Object> m) {
        long id = ((Number) m.get("id")).longValue();
        int tentativa = ((Number) m.get("tentativas")).intValue() + 1;
        Integer codigo = null; String erro = null;
        try {
            var corpoJson = json.createObjectNode();
            corpoJson.put("id", ((Number) m.get("ev")).longValue()); corpoJson.put("type", (String) m.get("tipo"));
            corpoJson.put("createdAt", ((java.sql.Timestamp) m.get("criado_em")).toInstant().toString());
            corpoJson.put("projectId", m.get("project_id") == null ? null : m.get("project_id").toString());
            corpoJson.set("data", json.readTree((String) m.get("dados")));
            String corpo = corpoJson.toString();
            String segredo = new String(cofre.decifrar((byte[]) m.get("segredo_cifrado")), StandardCharsets.UTF_8);
            long t = Instant.now().getEpochSecond();
            codigo = postar(UrlSegura.resolver((String) m.get("url"), permitirLocal), corpo, Map.of(
                "Content-Type", "application/json", "User-Agent", "Arara-Webhooks/1", "Arara-Event-Id", m.get("ev").toString(),
                "Arara-Signature", "t=" + t + ",v1=" + assinar(segredo, t, corpo)));
            if (codigo < 200 || codigo >= 300) erro = "HTTP " + codigo;
        } catch (IllegalArgumentException e) { erro = "endereço bloqueado: " + e.getMessage();
        } catch (java.net.SocketTimeoutException | java.net.http.HttpTimeoutException e) { erro = "tempo esgotado";
        } catch (javax.net.ssl.SSLException e) { erro = "falha de TLS (certificado inválido ou expirado)";
        } catch (IOException | RuntimeException e) { erro = "sem conexão"; log.warn("webhook {}: {}", id, e.getClass().getSimpleName()); }
        UUID endpoint = (UUID) m.get("endpoint_id");
        if (erro == null) {
            db.update("UPDATE webhook_delivery SET status='ENVIADO',tentativas=?,http_status=?,erro=NULL,enviado_em=now() WHERE id=?", tentativa, codigo, id);
            db.update("UPDATE webhook_endpoint SET falhas_seguidas=0 WHERE id=? AND falhas_seguidas<>0", endpoint);
            return;
        }
        if (erro.length() > 200) erro = erro.substring(0, 200);
        if (Integer.valueOf(410).equals(codigo)) { desativar(endpoint, "O endereço respondeu 410 (removido)"); }
        if (tentativa >= MAX_TENTATIVAS) {
            db.update("UPDATE webhook_delivery SET status='FALHOU',tentativas=?,http_status=?,erro=? WHERE id=?", tentativa, codigo, erro, id);
            if (db.queryForObject("UPDATE webhook_endpoint SET falhas_seguidas=falhas_seguidas+1 WHERE id=? RETURNING falhas_seguidas", Integer.class, endpoint) >= FALHAS_PARA_DESATIVAR)
                desativar(endpoint, "Muitas entregas seguidas falharam: " + erro);
        } else {
            int espera = esperaFixaS > 0 ? esperaFixaS : ESPERAS_S[tentativa - 1];
            db.update("UPDATE webhook_delivery SET tentativas=?,http_status=?,erro=?,proximo_envio=now()+make_interval(secs => ?) WHERE id=?", tentativa, codigo, erro, espera, id);
        }
    }

    /** Desliga o endpoint e encerra as entregas que ainda esperavam por ele. */
    void desativar(UUID endpoint, String motivo) {
        db.update("UPDATE webhook_endpoint SET ativo=false,desativado_motivo=? WHERE id=?", motivo.length() > 200 ? motivo.substring(0, 200) : motivo, endpoint);
        db.update("UPDATE webhook_delivery SET status='FALHOU',erro='endpoint desativado' WHERE endpoint_id=? AND status='PENDENTE'", endpoint);
    }

    /** Retenção: 14 dias de eventos e entregas, uma vez por hora. */
    private void limpar() {
        long agora = System.currentTimeMillis();
        if (agora - ultimaLimpeza < 3_600_000) return;
        ultimaLimpeza = agora;
        db.update("DELETE FROM webhook_delivery WHERE criado_em<now()-interval '14 days'");
        db.update("DELETE FROM webhook_event e WHERE e.criado_em<now()-interval '14 days' AND NOT EXISTS (SELECT 1 FROM webhook_delivery d WHERE d.event_id=e.id)");
    }

    /** POST e só o código de status volta. HTTPS: conecta ao IP já conferido e valida o certificado contra o nome do endereço. */
    private int postar(UrlSegura.Destino d, String corpo, Map<String, String> cab) throws IOException {
        String caminho = (d.uri().getRawPath() == null || d.uri().getRawPath().isEmpty() ? "/" : d.uri().getRawPath()) + (d.uri().getRawQuery() == null ? "" : "?" + d.uri().getRawQuery());
        if (!d.tls()) {   // só em desenvolvimento (permitirLocal): http simples
            var b = HttpRequest.newBuilder(d.uri()).timeout(Duration.ofSeconds(8)).POST(HttpRequest.BodyPublishers.ofString(corpo));
            cab.forEach(b::header);
            try { return http.send(b.build(), HttpResponse.BodyHandlers.discarding()).statusCode(); } catch (InterruptedException e) { Thread.currentThread().interrupt(); throw new IOException(e); }
        }
        IOException ultimo = new IOException("sem endereço");
        for (var ip : d.ips()) {
            try (Socket cru = new Socket()) {
                cru.connect(new InetSocketAddress(ip, d.porta()), 8000); cru.setSoTimeout(8000);
                try (SSLSocket s = (SSLSocket) ((SSLSocketFactory) SSLSocketFactory.getDefault()).createSocket(cru, d.host(), d.porta(), true)) {
                    var p = s.getSSLParameters(); p.setServerNames(List.of(new SNIHostName(d.host()))); p.setEndpointIdentificationAlgorithm("HTTPS"); s.setSSLParameters(p);
                    s.startHandshake();
                    byte[] bytes = corpo.getBytes(StandardCharsets.UTF_8);
                    var req = new StringBuilder("POST ").append(caminho).append(" HTTP/1.1\r\nHost: ").append(d.host()).append(d.porta() == 443 ? "" : ":" + d.porta()).append("\r\n");
                    cab.forEach((k, v) -> req.append(k).append(": ").append(v).append("\r\n"));
                    req.append("Content-Length: ").append(bytes.length).append("\r\nConnection: close\r\n\r\n");
                    OutputStream o = s.getOutputStream(); o.write(req.toString().getBytes(StandardCharsets.ISO_8859_1)); o.write(bytes); o.flush();
                    String linha = new BufferedReader(new InputStreamReader(s.getInputStream(), StandardCharsets.ISO_8859_1)).readLine();
                    if (linha == null || !linha.startsWith("HTTP/") || linha.length() < 12) throw new IOException("resposta inválida");
                    return Integer.parseInt(linha.substring(9, 12));
                }
            } catch (javax.net.ssl.SSLException | java.net.SocketTimeoutException e) { throw e;
            } catch (IOException | NumberFormatException e) { ultimo = e instanceof IOException io ? io : new IOException(e); }
        }
        throw ultimo;
    }
}
