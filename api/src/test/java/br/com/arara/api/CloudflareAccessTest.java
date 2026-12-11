package br.com.arara.api;

import java.net.URI;
import java.net.http.HttpRequest;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CloudflareAccessTest {
    @Test void addsBothHeadersAndLeavesOAuthIndependent() {
        var access = new CloudflareAccess(URI.create("https://pombo.example"), "fake-id", "fake-secret");
        var request = access.addHeaders(HttpRequest.newBuilder(URI.create("https://pombo.example/oauth/token")))
            .header("Authorization", "Basic example").build();
        assertEquals("fake-id", request.headers().firstValue("CF-Access-Client-Id").orElseThrow());
        assertEquals("fake-secret", request.headers().firstValue("CF-Access-Client-Secret").orElseThrow());
        assertEquals("Basic example", request.headers().firstValue("Authorization").orElseThrow());
    }
    @Test void rejectsIncompleteCredentialsAndPlainHttp() {
        assertThrows(IllegalArgumentException.class, () -> new CloudflareAccess(URI.create("https://pombo.example"), "id", ""));
        assertThrows(IllegalArgumentException.class, () -> new CloudflareAccess(URI.create("http://pombo.example"), "id", "secret"));
    }
    @Test void localSimulationWorksWithoutAccessCredentials() {
        var access = new CloudflareAccess(URI.create("http://127.0.0.1:18090"), "", "");
        var request = access.addHeaders(HttpRequest.newBuilder(URI.create("http://127.0.0.1:18090/oauth/token"))).build();
        assertTrue(request.headers().firstValue("CF-Access-Client-Id").isEmpty());
    }
}
