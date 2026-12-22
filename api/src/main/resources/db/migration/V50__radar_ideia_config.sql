-- Configuração da geração de ideias de vídeo, mexida pela plataforma (marco 116): liga/desliga, quantidade, modelo e orientação de estilo.
CREATE TABLE radar_ideia_config (
  id smallint PRIMARY KEY CHECK (id = 1),
  ativo boolean NOT NULL DEFAULT true,
  max_por_rodada smallint NOT NULL DEFAULT 8 CHECK (max_por_rodada BETWEEN 1 AND 30),
  modelo text NOT NULL DEFAULT 'sonnet' CHECK (modelo IN ('haiku', 'sonnet', 'opus')),
  tom text NOT NULL DEFAULT 'leve e bem-humorado' CHECK (length(tom) <= 200),
  orientacoes text NOT NULL DEFAULT '' CHECK (length(orientacoes) <= 1000),
  atualizado_em timestamptz NOT NULL DEFAULT now(),
  atualizado_por uuid REFERENCES app_user(id)
);
INSERT INTO radar_ideia_config(id) VALUES (1);
