package br.com.arara.api;
import org.junit.jupiter.api.Test;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import static org.junit.jupiter.api.Assertions.*;
class PomboWebhookTest {
    @Test void signatureUsesTimestampAndRawBody() throws Exception {
        var secret="whsec_local_test"; var ts="1700000000"; var body="{\"a\": 1}".getBytes(StandardCharsets.UTF_8);
        var mac=Mac.getInstance("HmacSHA256"); mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8),"HmacSHA256"));
        mac.update((ts+".").getBytes(StandardCharsets.UTF_8));
        var sig="sha256="+HexFormat.of().formatHex(mac.doFinal(body));
        assertTrue(PomboWebhook.verify(secret,ts,sig,body,1700000000));
        assertFalse(PomboWebhook.verify(secret,ts,sig,"{\"a\":1}".getBytes(StandardCharsets.UTF_8),1700000000));
        assertFalse(PomboWebhook.verify(secret,ts,sig,body,1700000301));
        assertFalse(PomboWebhook.verify(secret,ts,"sha256=invalid",body,1700000000));
    }
}
