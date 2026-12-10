ALTER TABLE content_project DROP CONSTRAINT content_project_status_check;
ALTER TABLE content_project ADD CONSTRAINT content_project_status_check CHECK (status IN ('DRAFT','WAITING_TOPIC_APPROVAL','TOPIC_APPROVED','WAITING_PRODUCT_APPROVAL','PRODUCT_APPROVED','WAITING_LINK_APPROVAL','LINK_APPROVED','REJECTED'));
ALTER TABLE approval_request ADD COLUMN kind text NOT NULL DEFAULT 'TOPIC' CHECK (kind IN ('TOPIC','PRODUCT','LINK'));
CREATE TABLE product_candidate (
 id uuid PRIMARY KEY,
 project_id uuid NOT NULL UNIQUE REFERENCES content_project(id),
 name text NOT NULL,
 product_url text NOT NULL,
 price_text text,
 availability_text text,
 source_url text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE affiliate_link (
 id uuid PRIMARY KEY,
 project_id uuid NOT NULL UNIQUE REFERENCES content_project(id),
 url text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
