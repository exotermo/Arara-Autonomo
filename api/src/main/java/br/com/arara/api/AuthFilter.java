package br.com.arara.api;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Optional;
import java.util.UUID;
import java.util.regex.Pattern;

/**
 * Resolve quem chama. O token de serviço (Bearer) continua valendo para robôs e scripts, com acesso total.
 * Um usuário com sessão (cookie) só alcança as rotas de painel e age só no que é dele.
 */
@Component
class AuthFilter extends OncePerRequestFilter {
    private static final Pattern UUID_RE = Pattern.compile("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}");
    private static final Pattern PROJETO_ROTA = Pattern.compile(
        "^/api/v1/projects/([0-9a-f-]{36})/(topic-approval|approvals/[0-9a-f-]{36}/renew)$");
    private final byte[] expected;
    private final Sessoes sessoes;
    private final Autenticacao autenticacao;
    private final Acesso acesso;
    private final ApiKeys chaves;

    /** Só para testes de unidade: sem sessões de usuário. */
    AuthFilter(String token) { this(token, null, null, null, null); }

    @Autowired
    AuthFilter(@Value("${ARARA_API_TOKEN}") String token, Sessoes sessoes, Autenticacao autenticacao, Acesso acesso, ApiKeys chaves) {
        if (token.length() < 32) throw new IllegalArgumentException("ARARA_API_TOKEN precisa ter pelo menos 32 caracteres");
        expected = ("Bearer " + token).getBytes(StandardCharsets.UTF_8);
        this.sessoes = sessoes; this.autenticacao = autenticacao; this.acesso = acesso; this.chaves = chaves;
    }

    @Override protected boolean shouldNotFilter(HttpServletRequest request) {
        String uri = request.getRequestURI();
        return ("POST".equals(request.getMethod()) && "/api/v1/pombo/webhook".equals(uri)) ||
            ("GET".equals(request.getMethod()) && "/healthz".equals(uri)) ||
            ("GET".equals(request.getMethod()) && "/api/v1/open/openapi.yaml".equals(uri)) ||   // a especificação é pública
            uri.startsWith("/api/v1/auth/") ||   // login e convite: o AuthController confere origem e tentativas
            uri.startsWith("/api/v1/public/");   // planos, pedido e webhook de pagamento: sem conta (o PagamentoController valida)
    }

    /** Rotas que um usuário logado pode chamar (o resto é só do token de serviço). */
    static boolean rotaDeUsuario(String uri) {
        return uri.startsWith("/api/v1/dashboard/") || uri.equals("/api/v1/me") || uri.startsWith("/api/v1/me/")
            || uri.equals("/api/v1/presets") || uri.startsWith("/api/v1/presets/")   // presets de animação: cada um os seus (marco 106)
            || PROJETO_ROTA.matcher(uri).matches();
    }

    @Override protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain) throws ServletException, IOException {
        String actual = request.getHeader("Authorization");
        String uriAtual = request.getRequestURI();
        boolean aberta = uriAtual.startsWith("/api/v1/open/");
        boolean comChave = actual != null && actual.startsWith("Bearer " + ApiKeys.PREFIXO);
        if (aberta || comChave) {
            // API aberta: só chave de API, nunca cookie nem token de serviço; e a chave só vale nessa API (não alcança painel nem serviço).
            if (!aberta || !comChave || chaves == null) { response.sendError(aberta ? 401 : 403); return; }
            var r = chaves.autenticar(actual.substring(7));
            if (r.isEmpty()) { response.sendError(401); return; }
            if (!chaves.dentroDoLimite(r.get().chaveId())) { response.setHeader("Retry-After", "60"); response.sendError(429); return; }
            request.setAttribute(Principal.ATRIBUTO, r.get().principal());
            chain.doFilter(request, response);
            return;
        }
        if (actual != null && MessageDigest.isEqual(expected, actual.getBytes(StandardCharsets.UTF_8))) {
            request.setAttribute(Principal.ATRIBUTO, Principal.servico());
            chain.doFilter(request, response);
            return;
        }
        Optional<Principal> usuario = sessoes == null ? Optional.empty() : sessoes.resolver(cookie(request));
        if (usuario.isEmpty()) { response.sendError(401); return; }
        String uri = request.getRequestURI();
        if (!rotaDeUsuario(uri)) { response.sendError(403); return; }
        if (!autenticacao.csrfOk(request)) { response.sendError(403); return; }
        var m = PROJETO_ROTA.matcher(uri);
        if (m.matches() && UUID_RE.matcher(m.group(1)).matches() && !acesso.projetoPermitido(usuario.get(), UUID.fromString(m.group(1)))) {
            response.sendError(404); return;
        }
        request.setAttribute(Principal.ATRIBUTO, usuario.get());
        chain.doFilter(request, response);
    }

    static String cookie(HttpServletRequest request) {
        Cookie[] cs = request.getCookies();
        if (cs == null) return null;
        for (Cookie c : cs) if (Sessoes.COOKIE.equals(c.getName())) return c.getValue();
        return null;
    }
}
