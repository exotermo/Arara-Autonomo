-- Chaves de API por usuário (marco 089): para n8n, Zapier, Make e scripts. Só o hash fica guardado; a chave aparece uma única vez, ao criar.
CREATE TABLE api_key (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES app_user(id),
  nome text NOT NULL CHECK (length(nome) BETWEEN 1 AND 60),
  prefixo text NOT NULL CHECK (prefixo ~ '^[A-Za-z0-9]{8}$'),
  key_hash text NOT NULL UNIQUE CHECK (key_hash ~ '^[a-f0-9]{64}$'),
  escopos text[] NOT NULL CHECK (cardinality(escopos) BETWEEN 1 AND 6),
  criada_em timestamptz NOT NULL DEFAULT now(),
  ultimo_uso_em timestamptz,
  expira_em timestamptz,
  revogada_em timestamptz
);
CREATE INDEX api_key_usuario ON api_key(user_id) WHERE revogada_em IS NULL;
