-- Marco 068: uso e custo da plataforma por usuário, projeto e pacote. Só o serviço grava (idempotente por fonte+chave).
CREATE TABLE usage_event (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid REFERENCES app_user(id),
  project_id uuid REFERENCES content_project(id),
  package_id uuid REFERENCES production_package(id),
  kind text NOT NULL CHECK (kind IN ('CLAUDE','GPU','API_CHAMADA')),
  fonte text NOT NULL CHECK (fonte ~ '^[a-z0-9_-]{2,40}$'),
  chave text NOT NULL CHECK (length(chave) BETWEEN 1 AND 120),
  quantidade numeric(14,3) NOT NULL DEFAULT 0 CHECK (quantidade >= 0),
  unidade text NOT NULL CHECK (unidade ~ '^[a-z_]{1,20}$'),
  custo_usd numeric(12,6) NOT NULL DEFAULT 0 CHECK (custo_usd >= 0 AND custo_usd <= 1000),
  meta jsonb NOT NULL DEFAULT '{}'::jsonb,
  at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (fonte, chave)
);
CREATE INDEX usage_event_user_mes ON usage_event(user_id, at);
CREATE INDEX usage_event_projeto ON usage_event(project_id);
