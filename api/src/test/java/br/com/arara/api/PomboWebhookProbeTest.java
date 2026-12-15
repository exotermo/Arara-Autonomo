package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.server.ResponseStatusException;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.HexFormat;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class PomboWebhookProbeTest {
    private static final String SECRET="segredo-de-teste";
    private MockHttpServletRequest signed(byte[] body) throws Exception {
        String timestamp=Long.toString(Instant.now().getEpochSecond());
        var mac=Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(SECRET.getBytes(StandardCharsets.UTF_8),"HmacSHA256"));
        mac.update((timestamp+".").getBytes(StandardCharsets.UTF_8));
        var request=new MockHttpServletRequest();
        request.addHeader("X-Webhook-Timestamp",timestamp);
        request.addHeader("X-Webhook-Id","delivery-1");
        request.addHeader("X-Signature","sha256="+HexFormat.of().formatHex(mac.doFinal(body)));
        return request;
    }
    @Test void acceptsSignedProbeWithoutOperatorAndOnlyRecordsInbox() throws Exception {
        var db=mock(JdbcTemplate.class);
        var webhook=new PomboWebhook(db,null,new ObjectMapper(),SECRET,"tenant","integration","","");
        byte[] body="{\"eventId\":\"id\",\"eventType\":\"WEBHOOK_TEST\",\"tenantId\":\"tenant\",\"integrationId\":\"integration\"}".getBytes(StandardCharsets.UTF_8);
        webhook.receive(body,signed(body));
        verify(db).update(contains("'TESTED'"),eq("delivery-1"),eq("id"));
        verifyNoMoreInteractions(db);
    }
    @Test void rejectsBadSignatureOrWrongIntegrationWithoutWrites() throws Exception {
        var db=mock(JdbcTemplate.class);
        var webhook=new PomboWebhook(db,null,new ObjectMapper(),SECRET,"tenant","integration","","");
        byte[] body="{\"eventId\":\"id\",\"eventType\":\"WEBHOOK_TEST\",\"tenantId\":\"tenant\",\"integrationId\":\"intruder\"}".getBytes(StandardCharsets.UTF_8);
        assertEquals(403,assertThrows(ResponseStatusException.class,()->webhook.receive(body,signed(body))).getStatusCode().value());
        var req=signed(body); req.removeHeader("X-Signature");
        assertEquals(401,assertThrows(ResponseStatusException.class,()->webhook.receive(body,req)).getStatusCode().value());
        verifyNoInteractions(db);
    }
}
