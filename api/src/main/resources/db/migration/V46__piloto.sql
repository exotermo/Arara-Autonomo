-- Piloto de afiliado (assistido): o sistema prepara por conta o rascunho do vídeo do melhor achado do Radar.
-- Nada é publicado nem gasto sozinho: o tema ainda passa pela aprovação e o crédito sai só quando o preset é escolhido.
CREATE TABLE piloto (
  user_id uuid PRIMARY KEY REFERENCES app_user(id),
  ativo boolean NOT NULL DEFAULT false,
  videos_por_dia smallint NOT NULL DEFAULT 1 CHECK (videos_por_dia BETWEEN 1 AND 3),
  ultimo_dia date,
  updated_at timestamptz NOT NULL DEFAULT now()
);
