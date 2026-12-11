package br.com.arara.api;

import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
class HealthController {
    private final JdbcTemplate db;
    HealthController(JdbcTemplate db) { this.db=db; }
    @GetMapping("/healthz")
    Map<String,String> health() {
        try {
            Integer result=db.queryForObject("SELECT 1",Integer.class);
            if (!Integer.valueOf(1).equals(result)) throw new IllegalStateException();
            return Map.of("status","UP");
        } catch (RuntimeException ex) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"Banco indisponível");
        }
    }
}
