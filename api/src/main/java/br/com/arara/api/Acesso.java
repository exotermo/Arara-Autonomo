package br.com.arara.api;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import java.util.UUID;

/** Regras de dono: usuário só vê o que é dele; o token de serviço (robôs) vê tudo. Projetos antigos sem dono são do ADMIN. */
@Component
class Acesso {
    private final JdbcTemplate db;
    Acesso(JdbcTemplate db) { this.db = db; }

    /** true se o chamador pode agir no projeto; false se não existe ou é de outro. */
    boolean projetoPermitido(Principal p, UUID projeto) {
        if (p == null) return false;
        if (p.isService()) return true;
        var rows = db.queryForList("SELECT owner_id FROM content_project WHERE id=?", projeto);
        if (rows.isEmpty()) return false;
        Object dono = rows.getFirst().get("owner_id");
        return dono == null ? p.isAdmin() : dono.equals(p.userId());
    }

    /** 404 (e não 403) para não revelar que o projeto existe. */
    void exigirProjeto(Principal p, UUID projeto) {
        if (!projetoPermitido(p, projeto)) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }

    /** Fragmento SQL para a listagem: `p.owner_id=?` (parâmetro devolvido por {@link #parametroDono}) ou nada, para serviço. */
    String filtroDono(Principal p) {
        if (p.isService()) return "TRUE";
        return p.isAdmin() ? "(p.owner_id=? OR p.owner_id IS NULL)" : "p.owner_id=?";
    }

    Object[] parametroDono(Principal p) { return p.isService() ? new Object[0] : new Object[]{p.userId()}; }

    static final java.util.Set<String> FRENTES = java.util.Set.of("VIDEO3D", "LINK", "RADAR");
    static final java.util.Map<String, String> NOME_FRENTE = java.util.Map.of("VIDEO3D", "Roteiro → Vídeo 3D", "LINK", "Vídeo + link + postagem", "RADAR", "Radar de produtos");

    /** Frentes que a conta contratou. Administrador e serviço têm todas. */
    java.util.List<String> frentesDe(Principal p) {
        if (p.isService() || p.isAdmin()) return java.util.List.of("VIDEO3D", "LINK", "RADAR");
        var rows = db.queryForList("SELECT array_to_string(frentes,',') FROM app_user WHERE id=? AND disabled_at IS NULL", String.class, p.userId());
        if (rows.isEmpty() || rows.getFirst() == null || rows.getFirst().isBlank()) return java.util.List.of();
        return java.util.List.of(rows.getFirst().split(","));
    }

    boolean temFrente(Principal p, String frente) { return frentesDe(p).contains(frente); }

    /** 403 com o nome da frente, para o painel explicar. */
    void exigirFrente(Principal p, String frente) {
        if (!temFrente(p, frente)) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Sua conta não inclui a frente " + NOME_FRENTE.get(frente));
    }
}
