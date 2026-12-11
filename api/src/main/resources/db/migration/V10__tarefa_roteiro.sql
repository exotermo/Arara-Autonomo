-- Tarefa de geração de roteiro: uma por projeto e versão (repetir não duplica).
-- A proposta gerada vira um production_package pelo mesmo caminho do script-approval.
CREATE TABLE script_task (
 id uuid PRIMARY KEY,
 project_id uuid NOT NULL REFERENCES content_project(id),
 project_version integer NOT NULL,
 candidate_id uuid NOT NULL REFERENCES product_candidate(id),
 status text NOT NULL DEFAULT 'PENDING'
   CHECK (status IN ('PENDING','GENERATING','SUBMITTED','FAILED','SUPERSEDED')),
 attempts integer NOT NULL DEFAULT 0,
 max_attempts integer NOT NULL DEFAULT 5,
 available_at timestamptz NOT NULL DEFAULT now(),
 lease_id uuid, lease_until timestamptz, lease_seconds integer, worker_id text,
 last_error_code text, last_error text,
 proposal_key text, proposal_digest text,
 package_id uuid UNIQUE REFERENCES production_package(id),
 created_by text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE (project_id, project_version)
);
CREATE INDEX script_task_ready ON script_task(available_at) WHERE status IN ('PENDING','GENERATING');

-- Pacotes vindos do agente ainda precisam da cena escrita pelo Claude antes de ir ao worker audiovisual.
ALTER TABLE production_package ADD COLUMN scene_status text NOT NULL DEFAULT 'READY'
  CHECK (scene_status IN ('READY','NEEDS_SCENE'));
ALTER TABLE production_package ADD COLUMN scene_sha256 text CHECK (scene_sha256 ~ '^[a-f0-9]{64}$');
ALTER TABLE production_package ADD COLUMN scene_ready_at timestamptz;
