ALTER TABLE approval_request DROP CONSTRAINT approval_request_kind_check;
ALTER TABLE approval_request ADD CHECK (kind IN ('TOPIC','PRODUCT','LINK','SCRIPT'));
ALTER TABLE content_project DROP CONSTRAINT content_project_status_check;
ALTER TABLE content_project ADD CHECK (status IN ('DRAFT','WAITING_TOPIC_APPROVAL','TOPIC_APPROVED','WAITING_PRODUCT_APPROVAL','PRODUCT_APPROVED','WAITING_LINK_APPROVAL','LINK_APPROVED','WAITING_SCRIPT_APPROVAL','SCRIPT_APPROVED','REJECTED'));

CREATE TABLE production_package (
 id uuid PRIMARY KEY,
 project_id uuid NOT NULL REFERENCES content_project,
 version integer NOT NULL,
 approval_id uuid UNIQUE NOT NULL REFERENCES approval_request,
 package jsonb NOT NULL,
 state text NOT NULL DEFAULT 'AVAILABLE' CHECK (state IN ('AVAILABLE','IN_PRODUCTION','PRODUCED','PRODUCED_PARTIAL','PRODUCTION_FAILED')),
 lease_id uuid, lease_until timestamptz, lease_seconds integer, worker_id text, claim_key text,
 result_key text, result jsonb,
 UNIQUE(project_id,version)
);
