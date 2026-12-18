package br.com.arara.api;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.server.ResponseStatusException;
import java.time.OffsetDateTime;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Devolve ao painel o motivo dos erros. Os motivos de ResponseStatusException são escritos em português para quem usa o painel
 * ("Informe um celular com DDD…"). Sem este handler o Spring os escondia e a tela mostrava "Bad Request".
 * Nas validações de campo vai só a mensagem da primeira restrição; nunca a exceção, a pilha ou o valor enviado.
 */
@RestControllerAdvice
class ErrosHandler {
    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<Map<String, Object>> status(ResponseStatusException e, HttpServletRequest req) {
        return corpo(HttpStatus.valueOf(e.getStatusCode().value()), e.getReason(), req);
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<Map<String, Object>> invalido(MethodArgumentNotValidException e, HttpServletRequest req) {
        var erro = e.getBindingResult().getFieldErrors().stream().findFirst();
        String msg = erro.map(f -> f.getDefaultMessage()).orElse(null);
        return corpo(HttpStatus.BAD_REQUEST, msg == null ? "Confira os campos e tente de novo" : msg, req);
    }

    private static ResponseEntity<Map<String, Object>> corpo(HttpStatus st, String motivo, HttpServletRequest req) {
        var b = new LinkedHashMap<String, Object>();
        b.put("timestamp", OffsetDateTime.now().toString());
        b.put("status", st.value());
        b.put("error", st.getReasonPhrase());
        if (motivo != null && !motivo.isBlank()) b.put("message", motivo.length() > 300 ? motivo.substring(0, 300) : motivo);
        b.put("path", req.getRequestURI());
        return ResponseEntity.status(st).body(b);
    }
}
