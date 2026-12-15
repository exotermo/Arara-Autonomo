package br.com.arara.api;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import java.util.Base64;
import static org.junit.jupiter.api.Assertions.*;

class SegurancaTest {
    @Test void sameSenhaGeneratesDifferentHashesBecauseOfSalt() {
        String a = Senhas.hash("uma senha bem longa"), b = Senhas.hash("uma senha bem longa");
        assertNotEquals(a, b);
        assertTrue(a.startsWith("$argon2id$v=19$m=19456,t=2,p=1$"), a);
        assertTrue(Senhas.confere("uma senha bem longa", a) && Senhas.confere("uma senha bem longa", b));
        assertFalse(Senhas.confere("outra senha bem longa", a));
        assertFalse(Senhas.confere("x", "lixo"));
    }

    @Test void senhaPolicy() {
        assertNotNull(Senhas.problema("curta", null));
        assertNotNull(Senhas.problema("aaaaaaaaaaaaaaaa", null));
        assertNotNull(Senhas.problema("password1234", null));
        assertNotNull(Senhas.problema("zedosfios-2026!", "zedosfios@exemplo.com"));
        assertNull(Senhas.problema("cavalo-bateria-grampo-9", "ze@exemplo.com"));
        assertNotNull(Senhas.problema("x".repeat(129) + "abcde", null));
    }

    @Test void cofreRoundTripAndTamper() {
        String chave = Base64.getEncoder().encodeToString(new byte[32]);
        var cofre = new Cofre(chave);
        byte[] c1 = cofre.cifrar("segredo".getBytes()), c2 = cofre.cifrar("segredo".getBytes());
        assertFalse(java.util.Arrays.equals(c1, c2), "nonce novo a cada vez");
        assertArrayEquals("segredo".getBytes(), cofre.decifrar(c1));
        c1[c1.length - 1] ^= 1;
        assertThrows(IllegalStateException.class, () -> cofre.decifrar(c1));
        assertThrows(IllegalStateException.class, () -> new Cofre("").cifrar(new byte[1]));
        assertThrows(IllegalArgumentException.class, () -> new Cofre(Base64.getEncoder().encodeToString(new byte[16])));
    }

    @Test void sessionTokensAreRandomAndHashed() {
        String a = Sessoes.novoToken(), b = Sessoes.novoToken();
        assertNotEquals(a, b);
        assertTrue(a.length() >= 40);
        assertEquals(64, Sessoes.sha256(a).length());
        assertNotEquals(a, Sessoes.sha256(a));
    }

    @Test void userRoutesAreAllowlisted() {
        assertTrue(AuthFilter.rotaDeUsuario("/api/v1/dashboard/projects"));
        assertTrue(AuthFilter.rotaDeUsuario("/api/v1/me"));
        assertTrue(AuthFilter.rotaDeUsuario("/api/v1/me/sessoes"));
        String id = "6f0826e7-3f13-4887-8a95-36c6f187b3f1";
        assertTrue(AuthFilter.rotaDeUsuario("/api/v1/projects/" + id + "/topic-approval"));
        assertTrue(AuthFilter.rotaDeUsuario("/api/v1/projects/" + id + "/approvals/" + id + "/renew"));
        assertFalse(AuthFilter.rotaDeUsuario("/api/v1/admin/invites"));
        assertFalse(AuthFilter.rotaDeUsuario("/api/v1/production-packages/" + id + "/claim"));
        assertFalse(AuthFilter.rotaDeUsuario("/api/v1/projects/" + id));
        assertFalse(AuthFilter.rotaDeUsuario("/api/v1/meu"));
    }

    @Test void csrfNeedsHeaderAndKnownOrigin() {
        var auth = new Autenticacao(null, new Cofre(""), "http://127.0.0.1:5173", false);
        var get = new MockHttpServletRequest("GET", "/x");
        assertTrue(auth.csrfOk(get));
        var post = new MockHttpServletRequest("POST", "/x");
        assertFalse(auth.csrfOk(post), "sem X-Arara");
        post.addHeader("X-Arara", "1");
        assertTrue(auth.csrfOk(post), "cliente sem Origin com o cabeçalho");
        post.addHeader("Origin", "https://evil.example");
        assertFalse(auth.csrfOk(post));
        var ok = new MockHttpServletRequest("POST", "/x"); ok.addHeader("X-Arara", "1"); ok.addHeader("Origin", "http://127.0.0.1:5173");
        assertTrue(auth.csrfOk(ok));
        var mesmo = new MockHttpServletRequest("POST", "/x"); mesmo.addHeader("X-Arara", "1"); mesmo.addHeader("Origin", "http://painel.local"); mesmo.addHeader("Host", "painel.local");
        assertTrue(auth.csrfOk(mesmo));
    }

    @Test void emailIsNormalizedBeforeHashing() {
        assertEquals(Autenticacao.hashEmail("Ze@Exemplo.com "), Autenticacao.hashEmail("ze@exemplo.com"));
    }

    @Test void ipDoClienteSoVemDaBordaQuandoOPedidoChegaDeEnderecoPrivado() {
        var r = new MockHttpServletRequest(); r.setRemoteAddr("172.18.0.5"); r.addHeader("X-Real-IP", "203.0.113.9");
        assertEquals("203.0.113.9", Autenticacao.ip(r));
        var publico = new MockHttpServletRequest(); publico.setRemoteAddr("198.51.100.7"); publico.addHeader("X-Real-IP", "203.0.113.9");
        assertEquals("198.51.100.7", Autenticacao.ip(publico), "cabeçalho de quem não é a borda é ignorado");
        var lixo = new MockHttpServletRequest(); lixo.setRemoteAddr("172.18.0.5"); lixo.addHeader("X-Real-IP", "1.2.3.4, 5.6.7.8; drop");
        assertEquals("172.18.0.5", Autenticacao.ip(lixo));
        assertEquals("127.0.0.1", Autenticacao.ip(new MockHttpServletRequest()));
    }
}
