CREATE TABLE pombo_inbox (
 webhook_id text PRIMARY KEY,
 event_id text NOT NULL,
 received_at timestamptz NOT NULL DEFAULT now(),
 result text NOT NULL
);
ALTER TABLE approval_request ADD COLUMN decided_by text;
