package br.com.arara.api;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.ByteBuffer;
import java.security.SecureRandom;

/** TOTP (RFC 6238): HMAC-SHA1, 6 dígitos, passo de 30 s, aceita o passo anterior e o seguinte (relógios um pouco fora). */
final class Totp {
    static final int PASSO_S = 30;
    private static final SecureRandom RNG = new SecureRandom();
    private static final String B32 = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";

    private Totp() {}

    static byte[] novoSegredo() { byte[] s = new byte[20]; RNG.nextBytes(s); return s; }

    static long passo(long epocaSegundos) { return Math.floorDiv(epocaSegundos, (long) PASSO_S); }

    /** Código de 6 dígitos do passo dado (RFC 4226 com truncamento dinâmico). */
    static String codigo(byte[] segredo, long passo, int digitos) {
        try {
            Mac mac = Mac.getInstance("HmacSHA1");
            mac.init(new SecretKeySpec(segredo, "HmacSHA1"));
            byte[] h = mac.doFinal(ByteBuffer.allocate(8).putLong(passo).array());
            int o = h[h.length - 1] & 0x0f;
            int bin = ((h[o] & 0x7f) << 24) | ((h[o + 1] & 0xff) << 16) | ((h[o + 2] & 0xff) << 8) | (h[o + 3] & 0xff);
            long mod = 1; for (int i = 0; i < digitos; i++) mod *= 10;
            return String.format("%0" + digitos + "d", bin % mod);
        } catch (java.security.GeneralSecurityException e) { throw new IllegalStateException(e); }
    }

    /**
     * Passo que casa com o código, ou -1. Só aceita passos MAIORES que o último já usado: o mesmo código não vale duas vezes.
     */
    static long verificar(byte[] segredo, String informado, long agora, long ultimoPasso) {
        if (informado == null || !informado.matches("\\d{6}")) return -1;
        long atual = passo(agora);
        for (long p = atual - 1; p <= atual + 1; p++) {
            if (p > ultimoPasso && java.security.MessageDigest.isEqual(codigo(segredo, p, 6).getBytes(), informado.getBytes())) return p;
        }
        return -1;
    }

    static String base32(byte[] dados) {
        StringBuilder sb = new StringBuilder();
        int buf = 0, bits = 0;
        for (byte b : dados) {
            buf = (buf << 8) | (b & 0xff); bits += 8;
            while (bits >= 5) { sb.append(B32.charAt((buf >> (bits - 5)) & 31)); bits -= 5; }
        }
        if (bits > 0) sb.append(B32.charAt((buf << (5 - bits)) & 31));
        return sb.toString();
    }

    static String uri(String emissor, String conta, byte[] segredo) {
        String e = java.net.URLEncoder.encode(emissor, java.nio.charset.StandardCharsets.UTF_8).replace("+", "%20");
        String c = java.net.URLEncoder.encode(conta, java.nio.charset.StandardCharsets.UTF_8).replace("+", "%20");
        return "otpauth://totp/" + e + ":" + c + "?secret=" + base32(segredo) + "&issuer=" + e + "&algorithm=SHA1&digits=6&period=" + PASSO_S;
    }
}
