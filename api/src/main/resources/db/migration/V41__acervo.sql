-- Acervo do painel (marco 111): modelos enviados pelo cliente (.glb 3D, .png/.svg 2D), com checagem e miniatura.
CREATE TABLE modelo_cliente (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
  slug          text NOT NULL CHECK (slug ~ '^[a-z0-9_]{2,64}$'),
  nome          text NOT NULL CHECK (char_length(nome) BETWEEN 2 AND 60),
  categoria     text NOT NULL CHECK (categoria ~ '^[a-z_]{2,32}$'),
  tipo          text NOT NULL CHECK (tipo IN ('3d','2d')),
  formato       text NOT NULL CHECK (formato IN ('glb','png','svg')),
  bytes         bigint NOT NULL CHECK (bytes > 0),
  sha256        text NOT NULL CHECK (sha256 ~ '^[a-f0-9]{64}$'),
  caminho       text NOT NULL,
  status        text NOT NULL DEFAULT 'ANALISANDO' CHECK (status IN ('ANALISANDO','PRONTO','RECUSADO')),
  erro          text,
  dims          jsonb,
  triangulos    integer,
  miniatura     text,
  direitos_em   timestamptz NOT NULL,
  criado_em     timestamptz NOT NULL DEFAULT now(),
  atualizado_em timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, slug)
);
CREATE INDEX modelo_cliente_pendente ON modelo_cliente(criado_em) WHERE status = 'ANALISANDO';
