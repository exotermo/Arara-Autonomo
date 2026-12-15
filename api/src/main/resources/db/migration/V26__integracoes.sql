-- Contas de redes sociais ligadas por cada usuário (marco 088). O refresh token fica cifrado (AES-GCM, ARARA_VAULT_KEY) e nunca sai da API.
CREATE TABLE social_connection (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES app_user(id),
  provider text NOT NULL CHECK (provider IN ('GOOGLE')),
  conta text NOT NULL CHECK (length(conta) BETWEEN 1 AND 200),
  escopos text NOT NULL,
  refresh_cifrado bytea NOT NULL,
  status text NOT NULL DEFAULT 'ATIVA' CHECK (status IN ('ATIVA','REVOGADA')),
  created_at timestamptz NOT NULL DEFAULT now(),
  last_used_at timestamptz,
  UNIQUE (user_id, provider)
);
-- Autorização em andamento: o state é de uso único, vale 10 minutos e amarra o retorno do provedor ao usuário que clicou.
CREATE TABLE oauth_state (
  state_hash text PRIMARY KEY CHECK (state_hash ~ '^[a-f0-9]{64}$'),
  user_id uuid NOT NULL REFERENCES app_user(id),
  provider text NOT NULL,
  verifier_cifrado bytea NOT NULL,
  expires_at timestamptz NOT NULL
);
