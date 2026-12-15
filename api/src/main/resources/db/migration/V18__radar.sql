-- Radar de produtos (marco 060): sinais de tendência, produtos candidatos e nichos. Global (curado pelo admin);
-- só o serviço grava, usuários leem pelo painel. Aditiva.
CREATE TABLE radar_niche (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  slug text NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9-]{2,60}$'),
  nome text NOT NULL CHECK (length(nome) BETWEEN 2 AND 80),
  origem text NOT NULL CHECK (origem IN ('SEED','MANUAL','SUGERIDO')),
  ativo boolean NOT NULL DEFAULT true,
  score numeric(6,2),
  motivos jsonb NOT NULL DEFAULT '[]'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE radar_run (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  fonte text NOT NULL CHECK (fonte ~ '^[a-z0-9_-]{2,40}$'),
  nicho_id uuid REFERENCES radar_niche(id),
  iniciado_em timestamptz NOT NULL DEFAULT now(),
  terminou_em timestamptz,
  status text NOT NULL DEFAULT 'RODANDO' CHECK (status IN ('RODANDO','OK','PARCIAL','BLOQUEADO','ERRO')),
  itens integer NOT NULL DEFAULT 0,
  erro text CHECK (erro IS NULL OR length(erro) <= 300)
);
CREATE INDEX radar_run_fonte ON radar_run(fonte, iniciado_em DESC);

CREATE TABLE radar_signal (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id uuid NOT NULL REFERENCES radar_run(id) ON DELETE CASCADE,
  fonte text NOT NULL,
  termo text CHECK (termo IS NULL OR length(termo) <= 200),
  titulo text NOT NULL CHECK (length(titulo) BETWEEN 1 AND 400),
  url text CHECK (url IS NULL OR url ~ '^https://'),
  metricas jsonb NOT NULL DEFAULT '{}'::jsonb,
  coletado_em timestamptz NOT NULL DEFAULT now(),
  dedupe_key text NOT NULL UNIQUE
);
CREATE INDEX radar_signal_coleta ON radar_signal(coletado_em DESC);

CREATE TABLE radar_product (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  nicho_id uuid REFERENCES radar_niche(id),
  nome text NOT NULL CHECK (length(nome) BETWEEN 2 AND 200),
  marketplace text NOT NULL CHECK (marketplace IN ('SHOPEE','MERCADO_LIVRE','AMAZON','OUTRO')),
  url text NOT NULL CHECK (url ~ '^https://' AND length(url) <= 1000),
  preco numeric(12,2) CHECK (preco IS NULL OR preco >= 0),
  avaliacao numeric(3,2) CHECK (avaliacao IS NULL OR avaliacao BETWEEN 0 AND 5),
  vendas integer CHECK (vendas IS NULL OR vendas >= 0),
  comissao_pct numeric(5,2) CHECK (comissao_pct IS NULL OR comissao_pct BETWEEN 0 AND 100),
  imagem_url text CHECK (imagem_url IS NULL OR (imagem_url ~ '^https://' AND length(imagem_url) <= 1000)),
  status text NOT NULL DEFAULT 'NOVO' CHECK (status IN ('NOVO','APROVADO','DESCARTADO','VIROU_VIDEO')),
  projeto_id uuid REFERENCES content_project(id),
  score numeric(6,2) NOT NULL DEFAULT 0,
  score_detalhe jsonb NOT NULL DEFAULT '{}'::jsonb,
  sinais_ids uuid[] NOT NULL DEFAULT '{}',
  primeiro_visto timestamptz NOT NULL DEFAULT now(),
  ultimo_visto timestamptz NOT NULL DEFAULT now(),
  UNIQUE (marketplace, url)
);
CREATE INDEX radar_product_lista ON radar_product(status, score DESC);
CREATE INDEX radar_product_nicho ON radar_product(nicho_id, score DESC);
