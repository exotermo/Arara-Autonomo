package br.com.arara.api;

import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class TotpTest {
    static final byte[] RFC = "12345678901234567890".getBytes(StandardCharsets.US_ASCII);

    @Test void rfc6238Vectors() {   // Apêndice B da RFC 6238 (SHA-1, 8 dígitos)
        long[][] t = {{59, 0}, {1111111109L, 0}, {1111111111L, 0}, {1234567890L, 0}, {2000000000L, 0}, {20000000000L, 0}};
        String[] esperado = {"94287082", "07081804", "14050471", "89005924", "69279037", "65353130"};
        for (int i = 0; i < t.length; i++) assertEquals(esperado[i], Totp.codigo(RFC, Totp.passo(t[i][0]), 8), "t=" + t[i][0]);
    }

    @Test void acceptsCurrentAndAdjacentStepsOnly() {
        long agora = 1_700_000_000L, p = Totp.passo(agora);
        assertEquals(p, Totp.verificar(RFC, Totp.codigo(RFC, p, 6), agora, 0));
        assertEquals(p - 1, Totp.verificar(RFC, Totp.codigo(RFC, p - 1, 6), agora, 0));
        assertEquals(p + 1, Totp.verificar(RFC, Totp.codigo(RFC, p + 1, 6), agora, 0));
        assertEquals(-1, Totp.verificar(RFC, Totp.codigo(RFC, p - 2, 6), agora, 0));
        assertEquals(-1, Totp.verificar(RFC, Totp.codigo(RFC, p + 2, 6), agora, 0));
    }

    @Test void sameCodeCannotBeUsedTwice() {
        long agora = 1_700_000_000L, p = Totp.passo(agora);
        String codigo = Totp.codigo(RFC, p, 6);
        long usado = Totp.verificar(RFC, codigo, agora, 0);
        assertEquals(p, usado);
        assertEquals(-1, Totp.verificar(RFC, codigo, agora, usado));
    }

    @Test void rejectsMalformedInput() {
        assertEquals(-1, Totp.verificar(RFC, null, 1_700_000_000L, 0));
        assertEquals(-1, Totp.verificar(RFC, "12345", 1_700_000_000L, 0));
        assertEquals(-1, Totp.verificar(RFC, "abcdef", 1_700_000_000L, 0));
    }

    @Test void base32AndUri() {
        assertEquals("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", Totp.base32(RFC));
        String uri = Totp.uri("Arara", "ze@exemplo.com", RFC);
        assertTrue(uri.startsWith("otpauth://totp/Arara:ze%40exemplo.com?secret=GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ&issuer=Arara"), uri);
        assertEquals(20, Totp.novoSegredo().length);
    }
}
