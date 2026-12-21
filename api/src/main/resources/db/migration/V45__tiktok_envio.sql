-- Envios de vídeo para a caixa de entrada do TikTok, pedidos pelo dono no painel.
CREATE TABLE tiktok_envio (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
  file_id uuid NOT NULL REFERENCES user_file(id) ON DELETE CASCADE,
  publish_id text,
  estado text NOT NULL DEFAULT 'ENVIANDO' CHECK (estado IN ('ENVIANDO','PROCESSANDO','NA_CAIXA','PUBLICADO','FALHOU')),
  erro text,
  criado_em timestamptz NOT NULL DEFAULT now(),
  atualizado_em timestamptz NOT NULL DEFAULT now()
);
-- clique duplo não envia duas vezes
CREATE UNIQUE INDEX tiktok_envio_em_andamento ON tiktok_envio(user_id, file_id) WHERE estado IN ('ENVIANDO','PROCESSANDO');
CREATE INDEX tiktok_envio_recentes ON tiktok_envio(user_id, criado_em DESC);
