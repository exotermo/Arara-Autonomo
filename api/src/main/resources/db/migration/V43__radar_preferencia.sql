-- Preferências do Radar por cliente (marco 112): a coleta é uma só (agenda do admin); cada dono de plano escolhe o que
-- quer ver e receber: lojas, faixa de preço, comissão mínima e quantos achados por dia no resumo.
CREATE TABLE radar_preferencia (
  user_id          uuid PRIMARY KEY REFERENCES app_user(id) ON DELETE CASCADE,
  lojas            text[] NOT NULL DEFAULT '{SHOPEE,AMAZON,MERCADO_LIVRE}'
                   CHECK (cardinality(lojas) BETWEEN 1 AND 3 AND lojas <@ '{SHOPEE,AMAZON,MERCADO_LIVRE}'::text[]),
  preco_min        numeric(10,2) CHECK (preco_min IS NULL OR preco_min >= 0),
  preco_max        numeric(10,2) CHECK (preco_max IS NULL OR preco_max > 0),
  comissao_min_pct numeric(5,2) CHECK (comissao_min_pct IS NULL OR comissao_min_pct BETWEEN 0 AND 100),
  nichos           text[] NOT NULL DEFAULT '{}' CHECK (cardinality(nichos) <= 30),   -- slugs; vazio = todos
  achados_por_dia  integer NOT NULL DEFAULT 3 CHECK (achados_por_dia BETWEEN 0 AND 10),
  atualizado_em    timestamptz NOT NULL DEFAULT now(),
  CHECK (preco_min IS NULL OR preco_max IS NULL OR preco_min <= preco_max)
);
