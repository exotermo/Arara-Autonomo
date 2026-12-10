package br.com.arara.api;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/** A única operação SQL atualiza e audita vencimentos na mesma transação. */
@Component
class ApprovalExpiry {
    private final JdbcTemplate db;
    ApprovalExpiry(JdbcTemplate db) { this.db=db; }
    @Scheduled(fixedDelayString="${ARARA_EXPIRY_POLL_MS:60000}")
    void expire() {
        db.update("""
            WITH due AS (
              SELECT id FROM approval_request WHERE status='PENDING' AND expires_at<=clock_timestamp()
              ORDER BY expires_at FOR UPDATE SKIP LOCKED LIMIT 100
            ), expired AS (
              UPDATE approval_request a SET status='EXPIRED' FROM due WHERE a.id=due.id AND a.status='PENDING'
              RETURNING a.project_id,a.kind
            )
            INSERT INTO audit_event(project_id,event_type)
            SELECT project_id,kind || '_APPROVAL_EXPIRED' FROM expired
            """);
    }
}
