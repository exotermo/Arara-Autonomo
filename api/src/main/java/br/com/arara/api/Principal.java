package br.com.arara.api;

import java.util.UUID;

/** Quem está chamando: o token de serviço (robôs e scripts), um usuário com sessão ou, depois, uma chave de API. */
record Principal(Tipo tipo, UUID userId, String role, UUID sessionId) {
    enum Tipo { SERVICE, USER }
    static final String ATRIBUTO = "arara.principal";
    static Principal servico() { return new Principal(Tipo.SERVICE, null, "SERVICE", null); }
    boolean isService() { return tipo == Tipo.SERVICE; }
    boolean isAdmin() { return "ADMIN".equals(role); }
    /** Usuário logado, ou 401 (token de serviço não tem conta). */
    UUID exigirUsuario() {
        if (userId == null) throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.FORBIDDEN, "Requer sessão de usuário");
        return userId;
    }
}
