-- Marco 058a: painel com fluxo de criação.
-- brief: o que o assistente "Novo vídeo" coletou (produto, uso, ideia, apelido sugerido, tom, formato, duração, preset).
ALTER TABLE content_project ADD COLUMN brief jsonb CHECK (brief IS NULL OR jsonb_typeof(brief) = 'object');
-- origin: AFILIADO (vídeos do canal) ou CLIENTE (pedido pago, marco 058b).
ALTER TABLE content_project ADD COLUMN origin text NOT NULL DEFAULT 'AFILIADO' CHECK (origin IN ('AFILIADO','CLIENTE'));
CREATE INDEX content_project_updated ON content_project(updated_at DESC);

-- Último progresso de cada pacote (o painel lê daqui; o WhatsApp continua recebendo só as faixas).
CREATE TABLE production_progress (
  package_id uuid PRIMARY KEY REFERENCES production_package(id),
  version integer NOT NULL,
  etapa text NOT NULL,
  pct integer NOT NULL CHECK (pct BETWEEN 0 AND 100),
  texto text NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now()
);
