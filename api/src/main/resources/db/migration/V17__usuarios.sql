-- Marco 067: usuários por convite, senha com Argon2id (sal por senha dentro do hash), TOTP obrigatório e sessões.
CREATE TABLE app_user (
  id uuid PRIMARY KEY,
  email text NOT NULL CHECK (length(email) BETWEEN 3 AND 200),
  nome text NOT NULL CHECK (length(nome) BETWEEN 1 AND 100),
  role text NOT NULL CHECK (role IN ('ADMIN','USER')),
  password_hash text NOT NULL,
  totp_secret_enc bytea NOT NULL,                 -- AES-GCM com ARARA_VAULT_KEY
  totp_last_step bigint NOT NULL DEFAULT 0,       -- impede reutilizar o mesmo código
  recovery_hashes text[] NOT NULL DEFAULT '{}',   -- SHA-256 dos códigos de recuperação ainda não usados
  quota_bytes bigint NOT NULL DEFAULT 10737418240 CHECK (quota_bytes >= 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  disabled_at timestamptz
);
CREATE UNIQUE INDEX app_user_email ON app_user(lower(email));

-- O convite guarda, até a ativação do TOTP, o nome, o hash da senha e o segredo pendentes: o usuário só nasce completo.
CREATE TABLE user_invite (
  code_hash text PRIMARY KEY,
  email text NOT NULL,
  role text NOT NULL CHECK (role IN ('ADMIN','USER')),
  expires_at timestamptz NOT NULL,
  used_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  pending_nome text, pending_password_hash text, pending_totp_enc bytea
);

CREATE TABLE user_session (
  id uuid PRIMARY KEY,
  token_hash text NOT NULL UNIQUE,
  user_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
  created_at timestamptz NOT NULL DEFAULT now(),
  last_seen timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  ip text, agent text,
  revoked_at timestamptz
);
CREATE INDEX user_session_user ON user_session(user_id) WHERE revoked_at IS NULL;

-- Desafio da 2ª etapa: senha aceita, falta o código. Uso único, 5 min, no máximo 5 tentativas.
CREATE TABLE mfa_challenge (
  token_hash text PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
  expires_at timestamptz NOT NULL,
  attempts integer NOT NULL DEFAULT 0,
  used_at timestamptz
);

CREATE TABLE login_attempt (
  id bigserial PRIMARY KEY,
  email_hash text NOT NULL,
  ip text,
  at timestamptz NOT NULL DEFAULT now(),
  ok boolean NOT NULL
);
CREATE INDEX login_attempt_email ON login_attempt(email_hash, at);
CREATE INDEX login_attempt_ip ON login_attempt(ip, at);

ALTER TABLE content_project ADD COLUMN owner_id uuid REFERENCES app_user(id);
CREATE INDEX content_project_owner ON content_project(owner_id);
