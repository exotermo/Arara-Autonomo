-- Marco 044: prévia do episódio renderizado vai para aprovação pelo WhatsApp.
ALTER TABLE approval_request DROP CONSTRAINT approval_request_kind_check;
ALTER TABLE approval_request ADD CONSTRAINT approval_request_kind_check
  CHECK (kind IN ('TOPIC','PRODUCT','LINK','SCRIPT','VIDEO'));
ALTER TABLE content_project DROP CONSTRAINT content_project_status_check;
ALTER TABLE content_project ADD CONSTRAINT content_project_status_check CHECK (status IN (
  'DRAFT','WAITING_TOPIC_APPROVAL','TOPIC_APPROVED','WAITING_PRODUCT_APPROVAL','PRODUCT_APPROVED',
  'WAITING_LINK_APPROVAL','LINK_APPROVED','WAITING_SCRIPT_APPROVAL','SCRIPT_APPROVED',
  'WAITING_VIDEO_APPROVAL','VIDEO_APPROVED','VIDEO_REJECTED','REJECTED'));

-- O pedido VIDEO pertence ao pacote de mesma versão do projeto (renovações seguem a mesma regra).
-- Tentativas do gateway de cena (Claude); a partir de 2 falhas o pacote para até reabertura manual.
ALTER TABLE production_package ADD COLUMN scene_attempts integer NOT NULL DEFAULT 0 CHECK (scene_attempts >= 0);
ALTER TABLE production_package ADD COLUMN scene_last_error text;

-- Só a prévia reduzida fica no banco; o vídeo final continua no disco da máquina de produção.
CREATE TABLE package_preview (
  package_id uuid PRIMARY KEY REFERENCES production_package(id),
  sha256 text NOT NULL CHECK (sha256 ~ '^[a-f0-9]{64}$'),
  bytes integer NOT NULL CHECK (bytes > 0 AND bytes <= 14000000),
  content bytea NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
