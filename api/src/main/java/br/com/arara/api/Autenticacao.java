package br.com.arara.api;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseCookie;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import java.security.SecureRandom;
import java.time.Duration;
import java.util.*;

/** Regras comuns de entrada: limite de tentativas, TOTP ou código de recuperação, cookie e conferência de origem. */
@Component
class Autenticacao {
    static final int FALHAS_POR_CONTA = 5, FALHAS_POR_IP = 50;
    private static final String ALFABETO = "abcdefghjkmnpqrstuvwxyz23456789";
    private static final SecureRandom RNG = new SecureRandom();
    private final JdbcTemplate db;
    private final Cofre cofre;
    private final Set<String> origensPermitidas;
    private final boolean cookieSeguro;

    Autenticacao(JdbcTemplate db, Cofre cofre,
                 @Value("${ARARA_ALLOWED_ORIGINS:http://127.0.0.1:5173,http://localhost:5173}") String origens,
                 @Value("${ARARA_COOKIE_SECURE:false}") boolean cookieSeguro) {
        this.db = db; this.cofre = cofre; this.cookieSeguro = cookieSeguro;
        this.origensPermitidas = new HashSet<>(Arrays.stream(origens.split(",")).map(String::trim).filter(s -> !s.isEmpty()).toList());
    }

    static String normalizarEmail(String email) { return email == null ? "" : email.trim().toLowerCase(); }
    static String hashEmail(String email) { return Sessoes.sha256(normalizarEmail(email)); }
    /** IP do cliente. Atrás da borda (nginx), o contêiner vem de endereço privado e informa o IP real em X-Real-IP; de qualquer outro endereço o cabeçalho é ignorado. */
    static String ip(HttpServletRequest r) {
        String direto = r.getRemoteAddr(), real = r.getHeader("X-Real-IP");
        if (real != null && real.length() <= 45 && real.matches("[0-9a-fA-F:.]+") && enderecoPrivado(direto)) return real;
        return direto;
    }
    static boolean enderecoPrivado(String ip) {
        try {
            var a = java.net.InetAddress.getByName(ip);
            return a.isLoopbackAddress() || a.isSiteLocalAddress() || a.isLinkLocalAddress();
        } catch (java.net.UnknownHostException e) { return false; }
    }

    /** Pedidos que mudam estado só valem com o cabeçalho X-Arara e vindo da própria página (Origin conhecido). */
    boolean csrfOk(HttpServletRequest r) {
        String m = r.getMethod();
        if (m.equals("GET") || m.equals("HEAD") || m.equals("OPTIONS")) return true;
        if (!"1".equals(r.getHeader("X-Arara"))) return false;
        String origin = r.getHeader("Origin");
        if (origin == null) return true;   // clientes que não são navegador não mandam Origin; o cabeçalho acima já os exige
        if (origensPermitidas.contains(origin)) return true;
        String host = r.getHeader(HttpHeaders.HOST);
        return host != null && (origin.equals("http://" + host) || origin.equals("https://" + host));
    }

    void exigirCsrf(HttpServletRequest r) {
        if (!csrfOk(r)) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Origem não permitida");
    }

    boolean bloqueado(String emailHash, String ip) {
        int porConta = db.queryForObject("SELECT count(*) FROM login_attempt WHERE email_hash=? AND NOT ok AND at>now()-interval '15 minutes'", Integer.class, emailHash);
        int porIp = db.queryForObject("SELECT count(*) FROM login_attempt WHERE ip=? AND NOT ok AND at>now()-interval '15 minutes'", Integer.class, ip);
        return porConta >= FALHAS_POR_CONTA || porIp >= FALHAS_POR_IP;
    }

    void exigirNaoBloqueado(String emailHash, String ip) {
        if (bloqueado(emailHash, ip)) throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "Muitas tentativas. Aguarde 15 minutos.");
    }

    void registrar(String emailHash, String ip, boolean ok) {
        db.update("INSERT INTO login_attempt(email_hash,ip,ok) VALUES(?,?,?)", emailHash, ip, ok);
        if (ok) db.update("DELETE FROM login_attempt WHERE email_hash=? AND NOT ok", emailHash);   // sucesso zera a contagem da conta
        db.update("DELETE FROM login_attempt WHERE at<now()-interval '2 days'");
    }

    /** 6 dígitos TOTP ou código de recuperação (uso único). Devolve true se aceito, já consumindo o código. */
    boolean confirmarSegundaEtapa(UUID userId, String informado) {
        if (informado == null) return false;
        String codigo = informado.trim().toLowerCase();
        var rows = db.queryForList("SELECT totp_secret_enc,totp_last_step FROM app_user WHERE id=? AND disabled_at IS NULL", userId);
        if (rows.isEmpty()) return false;
        if (codigo.matches("\\d{6}")) {
            byte[] segredo = cofre.decifrar((byte[]) rows.getFirst().get("totp_secret_enc"));
            long passo = Totp.verificar(segredo, codigo, System.currentTimeMillis() / 1000, ((Number) rows.getFirst().get("totp_last_step")).longValue());
            return passo >= 0 && db.update("UPDATE app_user SET totp_last_step=? WHERE id=? AND totp_last_step<?", passo, userId, passo) == 1;
        }
        if (codigo.matches("[a-z0-9]{5}-[a-z0-9]{5}")) {
            String h = Sessoes.sha256(codigo);
            return db.update("UPDATE app_user SET recovery_hashes=array_remove(recovery_hashes,?) WHERE id=? AND ?=ANY(recovery_hashes)", h, userId, h) == 1;
        }
        return false;
    }

    /** Dez códigos novos: devolve os textos (mostrados uma vez) e deixa só os hashes no banco. */
    List<String> gerarCodigosDeRecuperacao(UUID userId) {
        List<String> codigos = new ArrayList<>();
        for (int i = 0; i < 10; i++) {
            StringBuilder sb = new StringBuilder();
            for (int j = 0; j < 10; j++) { if (j == 5) sb.append('-'); sb.append(ALFABETO.charAt(RNG.nextInt(ALFABETO.length()))); }
            codigos.add(sb.toString());
        }
        db.update("UPDATE app_user SET recovery_hashes=?::text[] WHERE id=?", "{" + String.join(",", codigos.stream().map(Sessoes::sha256).toList()) + "}", userId);
        return codigos;
    }

    String cookie(String token, boolean seguroPedido) {
        return ResponseCookie.from(Sessoes.COOKIE, token).httpOnly(true).secure(cookieSeguro || seguroPedido).sameSite("Strict").path("/")
            .maxAge(token.isEmpty() ? Duration.ZERO : Duration.ofSeconds(Sessoes.ABSOLUTA_S)).build().toString();
    }

    static boolean https(HttpServletRequest r) { return r.isSecure() || "https".equalsIgnoreCase(r.getHeader("X-Forwarded-Proto")); }
}
