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
        // Frentes da conta (definidas pelo administrador) somadas às dos planos comprados que ainda não venceram.
        var rows = db.queryForList("""
            SELECT string_agg(DISTINCT f, ',') FROM (
              SELECT unnest(frentes) AS f FROM app_user WHERE id=? AND disabled_at IS NULL
              UNION ALL
              SELECT unnest(e.frentes) FROM entitlement e JOIN app_user u ON lower(u.email)=lower(e.email)
              WHERE u.id=? AND u.disabled_at IS NULL AND e.expira_em>now()) t""", String.class, p.userId(), p.userId());
        if (rows.isEmpty() || rows.getFirst() == null || rows.getFirst().isBlank()) return java.util.List.of();
        return java.util.List.of(rows.getFirst().split(","));
    }

    boolean temFrente(Principal p, String frente) { return frentesDe(p).contains(frente); }

    /** 403 com o nome da frente, para o painel explicar. */
    void exigirFrente(Principal p, String frente) {
        if (!temFrente(p, frente)) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Sua conta não inclui a frente " + NOME_FRENTE.get(frente));
    }

    /** Créditos de vídeo dos planos comprados (null para quem não depende de crédito: administrador e serviço). */
    Integer creditosVideo(Principal p) {
        if (p.isService() || p.isAdmin()) return null;
        return db.queryForObject("""
            SELECT coalesce(sum(e.creditos_restantes),0) FROM entitlement e JOIN app_user u ON lower(u.email)=lower(e.email)
            WHERE u.id=? AND e.expira_em>now() AND 'VIDEO3D'=ANY(e.frentes)""", Integer.class, p.userId());
    }

    /** Créditos que cada preset gasta: a cena sob medida chama o Claude sempre e custa mais. Os demais rodam sem o Claude. */
    static final java.util.Map<String, Integer> CUSTO_PRESET = java.util.Map.of("claude_livre", 2);
    static int custoPreset(String preset) { return CUSTO_PRESET.getOrDefault(preset == null ? "padrao" : preset, 1); }

    /** Criar um vídeo gasta os créditos do preset. Chamar dentro da transação que cria o projeto: se a criação falhar, o crédito volta. */
    void consumirCreditoDeVideo(Principal p, String preset) { consumirCreditos(p, custoPreset(preset)); }

    /**
     * Debita n créditos dos planos válidos, gastando primeiro o que vence antes. Quem tem a frente VIDEO3D concedida pelo
     * administrador, o administrador e o serviço não gastam (devolve null). Para n=1 devolve o plano debitado, para poder estornar.
     */
    UUID consumirCreditos(Principal p, int n) {
        if (p.isService() || p.isAdmin()) return null;
        if (Boolean.TRUE.equals(db.queryForObject("SELECT 'VIDEO3D'=ANY(frentes) FROM app_user WHERE id=?", Boolean.class, p.userId()))) return null;
        var planos = db.queryForList("""
            SELECT e.id, e.creditos_restantes AS c FROM entitlement e JOIN app_user u ON lower(u.email)=lower(e.email)
            WHERE u.id=? AND e.expira_em>now() AND e.creditos_restantes>0 AND 'VIDEO3D'=ANY(e.frentes)
            ORDER BY e.expira_em FOR UPDATE OF e""", p.userId());
        int total = planos.stream().mapToInt(r -> ((Number) r.get("c")).intValue()).sum();
        if (total < n) throw new ResponseStatusException(HttpStatus.FORBIDDEN, n > 1
            ? "Este preset gasta " + n + " créditos e você tem " + total + ". Escolha outro preset ou renove o seu plano"
            : "Sem créditos de vídeo. Renove o seu plano ou compre um vídeo avulso para continuar");
        UUID ultimo = null; int falta = n;
        for (var r : planos) {
            if (falta == 0) break;
            int tira = Math.min(falta, ((Number) r.get("c")).intValue());
            db.update("UPDATE entitlement SET creditos_restantes=creditos_restantes-? WHERE id=?", tira, r.get("id"));
            falta -= tira; ultimo = (UUID) r.get("id");
        }
        return ultimo;
    }

    /** Estorna créditos ao plano de onde saíram (se ele ainda valer; vencido, o crédito vence junto). */
    void devolverCreditos(UUID entitlement, int n) {
        if (entitlement == null || n <= 0) return;
        db.update("UPDATE entitlement SET creditos_restantes=creditos_restantes+? WHERE id=? AND expira_em>now()", n, entitlement);
    }
}
