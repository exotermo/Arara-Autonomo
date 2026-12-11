-- Marcos 046/047: kit de publicação (textos + thumbs), aprovação por destino e publicação com confirmação.
ALTER TABLE approval_request DROP CONSTRAINT approval_request_kind_check;
ALTER TABLE approval_request ADD CONSTRAINT approval_request_kind_check
  CHECK (kind IN ('TOPIC','PRODUCT','LINK','SCRIPT','VIDEO','PUBLICATION'));
-- Um pedido pendente por projeto continua valendo para as etapas; publicações têm um pedido por destino.
DROP INDEX one_pending_topic_approval;
CREATE UNIQUE INDEX one_pending_topic_approval ON approval_request(project_id) WHERE status='PENDING' AND kind<>'PUBLICATION';

-- Só o operador liga um destino. DRY_RUN percorre tudo menos o clique final de publicar.
CREATE TABLE publication_destination (
  code text PRIMARY KEY CHECK (code IN ('YOUTUBE_SHORTS','YOUTUBE','IG_REELS','IG_STORY','FACEBOOK_REELS','TIKTOK','KWAI')),
  enabled boolean NOT NULL DEFAULT false,
  mode text NOT NULL DEFAULT 'DRY_RUN' CHECK (mode IN ('DRY_RUN','LIVE')),
  visibility text NOT NULL DEFAULT 'PRIVATE' CHECK (visibility IN ('PRIVATE','UNLISTED','PUBLIC')),
  updated_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO publication_destination(code) VALUES
  ('YOUTUBE_SHORTS'),('YOUTUBE'),('IG_REELS'),('IG_STORY'),('FACEBOOK_REELS'),('TIKTOK'),('KWAI');

CREATE TABLE publication_kit (
  package_id uuid PRIMARY KEY REFERENCES production_package(id),
  version integer NOT NULL,
  metadata jsonb NOT NULL,
  sha256 text NOT NULL CHECK (sha256 ~ '^[a-f0-9]{64}$'),
  thumb_vertical bytea NOT NULL CHECK (octet_length(thumb_vertical) BETWEEN 1 AND 2000000),
  thumb_horizontal bytea NOT NULL CHECK (octet_length(thumb_horizontal) BETWEEN 1 AND 2000000),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE publication (
  id uuid PRIMARY KEY,
  package_id uuid NOT NULL REFERENCES publication_kit(package_id),
  project_id uuid NOT NULL REFERENCES content_project(id),
  destination text NOT NULL REFERENCES publication_destination(code),
  -- Modo e visibilidade congelados no momento do pedido: é isso que o operador aprova.
  mode text NOT NULL CHECK (mode IN ('DRY_RUN','LIVE')),
  visibility text NOT NULL CHECK (visibility IN ('PRIVATE','UNLISTED','PUBLIC')),
  -- Ensaio não publica nada e dispensa aprovação; publicação real exige o pedido aprovado deste destino.
  approval_id uuid UNIQUE REFERENCES approval_request(id),
  CHECK (mode='DRY_RUN' OR approval_id IS NOT NULL),
  state text NOT NULL DEFAULT 'WAITING_APPROVAL' CHECK (state IN
    ('WAITING_APPROVAL','APPROVED','REJECTED','PUBLISHING','PUBLISHED','REHEARSED','FAILED','UNKNOWN','NEEDS_HUMAN')),
  attempts integer NOT NULL DEFAULT 0,
  lease_id uuid, lease_until timestamptz, worker_id text,
  attempt_ref text,
  remote_id text, remote_url text, last_error text,
  published_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (package_id, destination)
);
CREATE INDEX publication_state ON publication(state);
