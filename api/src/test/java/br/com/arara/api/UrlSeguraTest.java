package br.com.arara.api;

import org.junit.jupiter.api.Test;
import java.net.InetAddress;
import static org.junit.jupiter.api.Assertions.*;

class UrlSeguraTest {
    private static boolean pub(String ip) throws Exception { return UrlSegura.publico(InetAddress.getByName(ip)); }

    @Test void bloqueiaRedesInternasEMetadadosDeNuvem() throws Exception {
        for (String ip : new String[]{"127.0.0.1", "127.1.2.3", "10.0.0.5", "172.16.0.1", "172.31.255.255", "192.168.1.1", "169.254.169.254", "100.64.0.1", "100.127.255.255",
            "0.0.0.0", "0.1.2.3", "224.0.0.1", "255.255.255.255", "198.18.0.1", "192.0.0.8", "::1", "::", "fe80::1", "fc00::1", "fd12:3456::1", "ff02::1", "2001:db8::1", "::ffff:127.0.0.1", "::ffff:10.1.1.1"})
            assertFalse(pub(ip), ip);
    }

    @Test void liberaEnderecosPublicos() throws Exception {
        for (String ip : new String[]{"8.8.8.8", "1.1.1.1", "172.32.0.1", "100.128.0.1", "2606:4700:4700::1111", "2a00:1450:4001::200e"}) assertTrue(pub(ip), ip);
    }

    @Test void exigeHttpsSemCredenciaisESemIpInterno() {
        assertThrows(IllegalArgumentException.class, () -> UrlSegura.resolver("http://8.8.8.8/x", false));
        assertThrows(IllegalArgumentException.class, () -> UrlSegura.resolver("ftp://8.8.8.8/x", false));
        assertThrows(IllegalArgumentException.class, () -> UrlSegura.resolver("https://usuario:senha@8.8.8.8/x", false));
        assertThrows(IllegalArgumentException.class, () -> UrlSegura.resolver("https://127.0.0.1/x", false));
        assertThrows(IllegalArgumentException.class, () -> UrlSegura.resolver("https://localhost/x", false));
        assertThrows(IllegalArgumentException.class, () -> UrlSegura.resolver("https://[::1]/x", false));
        assertThrows(IllegalArgumentException.class, () -> UrlSegura.resolver("https://169.254.169.254/latest/meta-data", false));
        assertThrows(IllegalArgumentException.class, () -> UrlSegura.resolver("https:///sem-host", false));
        assertThrows(IllegalArgumentException.class, () -> UrlSegura.resolver("https://8.8.8.8:99999/x", false));
        var ok = UrlSegura.resolver("https://8.8.8.8/hook?a=1", false);
        assertEquals(443, ok.porta()); assertTrue(ok.tls());
        assertEquals(8443, UrlSegura.resolver("https://8.8.8.8:8443/", false).porta());
    }

    @Test void modoLocalLiberaHttpEIpInternoSoQuandoPedido() {
        var d = UrlSegura.resolver("http://127.0.0.1:5678/webhook", true);
        assertFalse(d.tls()); assertEquals(5678, d.porta());
    }

    @Test void assinaturaDependeDoTempoDoCorpoEDoSegredo() {
        String a = WebhookWorker.assinar("whsec_x", 1700000000L, "{\"a\":1}");
        assertEquals(64, a.length());
        assertEquals(a, WebhookWorker.assinar("whsec_x", 1700000000L, "{\"a\":1}"));
        assertNotEquals(a, WebhookWorker.assinar("whsec_x", 1700000001L, "{\"a\":1}"));
        assertNotEquals(a, WebhookWorker.assinar("whsec_x", 1700000000L, "{\"a\":2}"));
        assertNotEquals(a, WebhookWorker.assinar("whsec_y", 1700000000L, "{\"a\":1}"));
    }
}
