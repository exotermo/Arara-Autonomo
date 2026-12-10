CREATE TABLE content_project (
 id uuid PRIMARY KEY,
 topic text NOT NULL CHECK (length(topic) BETWEEN 1 AND 500),
 status text NOT NULL CHECK (status IN ('DRAFT','WAITING_TOPIC_APPROVAL','TOPIC_APPROVED','REJECTED')),
 version integer NOT NULL DEFAULT 1 CHECK (version > 0),
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE approval_request (
 id uuid PRIMARY KEY,
 project_id uuid NOT NULL REFERENCES content_project(id),
 project_version integer NOT NULL,
 status text NOT NULL CHECK (status IN ('PENDING','APPROVED','REJECTED','EXPIRED')),
 expires_at timestamptz NOT NULL,
 decided_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX one_pending_topic_approval ON approval_request(project_id) WHERE status = 'PENDING';
CREATE TABLE job (
 id uuid PRIMARY KEY,
 kind text NOT NULL,
 dedupe_key text NOT NULL UNIQUE,
 payload jsonb NOT NULL,
 status text NOT NULL DEFAULT 'READY' CHECK (status IN ('READY','LEASED','DONE','FAILED')),
 attempts integer NOT NULL DEFAULT 0,
 available_at timestamptz NOT NULL DEFAULT now(),
 lease_until timestamptz,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE audit_event (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 project_id uuid NOT NULL REFERENCES content_project(id),
 event_type text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
