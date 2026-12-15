-- Marco 069: arquivos de vídeo por usuário (cota em app_user.quota_bytes). O conteúdo fica em ARARA_FILES_DIR.
CREATE TABLE user_file (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid REFERENCES app_user(id),   -- NULL: projeto criado pelo serviço, sem dono (visível ao administrador, fora da cota)
  project_id uuid NOT NULL REFERENCES content_project(id),
  package_id uuid NOT NULL REFERENCES production_package(id),
  tipo text NOT NULL CHECK (tipo IN ('VIDEO_FINAL')),
  bytes bigint NOT NULL CHECK (bytes > 0),
  sha256 text NOT NULL CHECK (sha256 ~ '^[a-f0-9]{64}$'),
  caminho text NOT NULL CHECK (caminho ~ '^[a-z0-9-]+/[a-f0-9-]{36}/[a-z0-9-]+\.mp4$'),
  criado_em timestamptz NOT NULL DEFAULT now(),
  excluido_em timestamptz
);
CREATE UNIQUE INDEX user_file_ativo ON user_file(package_id, tipo) WHERE excluido_em IS NULL;
CREATE INDEX user_file_dono ON user_file(user_id) WHERE excluido_em IS NULL;
