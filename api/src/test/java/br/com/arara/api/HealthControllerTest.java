package br.com.arara.api;

import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class HealthControllerTest {
    @Test void healthChecksDatabase() {
        var db=mock(JdbcTemplate.class);
        when(db.queryForObject("SELECT 1",Integer.class)).thenReturn(1).thenThrow(new IllegalStateException());
        var health=new HealthController(db);
        assertEquals("UP",health.health().get("status"));
        assertEquals(503,assertThrows(ResponseStatusException.class,health::health).getStatusCode().value());
    }
}
