package br.com.arara.api;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

@Component
class AuthFilter extends OncePerRequestFilter {
    private final byte[] expected;
    AuthFilter(@Value("${ARARA_API_TOKEN}") String token) {
        if (token.length() < 32) throw new IllegalArgumentException("ARARA_API_TOKEN precisa ter pelo menos 32 caracteres");
        expected = ("Bearer " + token).getBytes(StandardCharsets.UTF_8);
    }
    @Override protected boolean shouldNotFilter(HttpServletRequest request) {
        return ("POST".equals(request.getMethod()) && "/api/v1/pombo/webhook".equals(request.getRequestURI())) ||
            ("GET".equals(request.getMethod()) && "/healthz".equals(request.getRequestURI()));
    }
    @Override protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain) throws ServletException, IOException {
        String actual = request.getHeader("Authorization");
        if (actual == null || !MessageDigest.isEqual(expected, actual.getBytes(StandardCharsets.UTF_8))) {
            response.sendError(401); return;
        }
        chain.doFilter(request, response);
    }
}
