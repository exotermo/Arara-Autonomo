CREATE TABLE research_submission (
 idempotency_key text PRIMARY KEY,
 request_digest text NOT NULL,
 project_id uuid NOT NULL UNIQUE REFERENCES content_project(id),
 observed_at timestamptz NOT NULL,
 evidence jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
