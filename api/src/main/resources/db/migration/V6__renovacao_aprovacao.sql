ALTER TABLE approval_request ADD COLUMN renewed_from uuid REFERENCES approval_request(id);
CREATE UNIQUE INDEX approval_request_renewed_from_unique ON approval_request(renewed_from) WHERE renewed_from IS NOT NULL;
-- Pedidos pendentes anteriores também respeitam o novo limite máximo a partir da criação.
WITH shortened AS (
    UPDATE approval_request
    SET expires_at=created_at + interval '10 hours'
    WHERE status='PENDING' AND expires_at > created_at + interval '10 hours'
    RETURNING project_id,kind
)
INSERT INTO audit_event(project_id,event_type)
SELECT project_id,kind || '_APPROVAL_DEADLINE_SHORTENED' FROM shortened;
