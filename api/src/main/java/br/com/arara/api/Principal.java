package br.com.arara.api;

import java.util.UUID;

/** Quem está chamando: o token de serviço (robôs e scripts), um usuário com sessão ou, depois, uma chave de API. */
record Principal(Tipo tipo, UUID userId, String role, UUID sessionId, java.util.Set<String> escopos) {
    /** Sessão ou serviço: sem limite de escopo. Chave de API: só os escopos da chave. */
    Principal(Tipo tipo, UUID userId, String role, UUID sessionId) { this(tipo, userId, role, sessionId, null); }
    enum Tipo { SERVICE, USER }
    static final String ATRIBUTO = "arara.principal";
    static Principal servico() { return new Principal(Tipo.SERVICE, null, "SERVICE", null); }
    boolean isService() { return tipo == Tipo.SERVICE; }
    /** Chave de API nunca age como administrador, mesmo que a conta seja: o poder dela é o do usuário comum, limitado aos escopos. */
    boolean isAdmin() { return "ADMIN".equals(role) && escopos == null; }
    boolean temEscopo(String e) { return escopos == null || escopos.contains(e); }
    /** Usuário logado, ou 401 (token de serviço não tem conta). */
    UUID exigirUsuario() {
        if (userId == null) throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.FORBIDDEN, "Requer sessão de usuário");
        return userId;
    }
}
