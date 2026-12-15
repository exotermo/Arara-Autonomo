-- Prévia gratuita pedida por um visitante (marco 087): confirma o e-mail, ocupa uma das vagas do dia, passa pela esteira normal
-- (aprovação do operador) e volta como vídeo reduzido com marca d'água. Uma por e-mail.
CREATE TABLE preview_request (
  id uuid PRIMARY KEY,
  token_hash text NOT NULL UNIQUE,                    -- o mesmo código vai por e-mail e vira a chave da página de acompanhamento
  email text NOT NULL,
  produto text NOT NULL CHECK (length(produto) BETWEEN 2 AND 120),
  uso text NOT NULL CHECK (length(uso) BETWEEN 10 AND 300),
  status text NOT NULL DEFAULT 'AGUARDANDO_EMAIL' CHECK (status IN ('AGUARDANDO_EMAIL','NA_FILA','ESGOTADO','PRONTO')),
  project_id uuid REFERENCES content_project(id),
  dia_cota date,
  confirmado_em timestamptz,
  ip text,
  aceite_termos_em timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX preview_request_email ON preview_request(lower(email));
CREATE INDEX preview_request_dia ON preview_request(dia_cota) WHERE status IN ('NA_FILA','PRONTO');

-- Cópia da prévia com marca d'água, a única que a página pública mostra.
CREATE TABLE package_preview_marca (
  package_id uuid PRIMARY KEY REFERENCES production_package(id),
  sha256 text NOT NULL CHECK (sha256 ~ '^[a-f0-9]{64}$'),
  bytes integer NOT NULL CHECK (bytes > 0 AND bytes <= 14000000),
  content bytea NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE email_outbox ADD COLUMN preview_id uuid REFERENCES preview_request(id);
