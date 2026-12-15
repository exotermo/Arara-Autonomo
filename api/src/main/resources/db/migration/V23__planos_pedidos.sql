-- Marco 083: catálogo de planos, pedidos e pagamento (Mercado Pago). Preço em centavos, configurável no banco.
CREATE TABLE plan (
  code text PRIMARY KEY CHECK (code ~ '^[a-z0-9-]{2,40}$'),
  nome text NOT NULL,
  descricao text NOT NULL,
  preco_centavos integer NOT NULL CHECK (preco_centavos BETWEEN 100 AND 10000000),
  frentes text[] NOT NULL CHECK (frentes <@ ARRAY['VIDEO3D','LINK','RADAR'] AND cardinality(frentes) > 0),
  unidade text NOT NULL CHECK (unidade IN ('VIDEO','MES')),     -- VIDEO: 1 crédito de vídeo; MES: acesso por 30 dias
  ativo boolean NOT NULL DEFAULT true,
  ordem integer NOT NULL DEFAULT 0
);
INSERT INTO plan(code, nome, descricao, preco_centavos, frentes, unidade, ordem) VALUES
 ('video-3d', 'Vídeo 3D', 'Um vídeo 3D de até 3 minutos a partir do seu roteiro. Prazo de 24 h após aprovar o roteiro e 2 ajustes inclusos.', 8000, '{VIDEO3D}', 'VIDEO', 1),
 ('video-link', 'Vídeo 3D + produto + postagem', 'Um vídeo 3D de até 3 minutos, com a busca de produto feita pela IA, link de afiliado e postagem nas redes conectadas.', 12000, '{VIDEO3D,LINK,RADAR}', 'VIDEO', 2),
 ('radar-mensal', 'Radar autônomo (mensal)', 'Acesso por 30 dias ao fluxo autônomo de pesquisa de tendências e produtos.', 10000, '{RADAR}', 'MES', 3);

CREATE TABLE purchase_order (
  id uuid PRIMARY KEY,
  token_hash text NOT NULL UNIQUE,                 -- o comprador acompanha o pedido com um token que só ele tem
  plan_code text NOT NULL REFERENCES plan(code),
  email text NOT NULL CHECK (length(email) BETWEEN 3 AND 200),
  status text NOT NULL DEFAULT 'PENDENTE' CHECK (status IN ('PENDENTE','PAGO','CANCELADO','REEMBOLSADO','ESGOTADO')),
  valor_centavos integer NOT NULL CHECK (valor_centavos > 0),
  idem_key uuid NOT NULL,
  mp_payment_id text UNIQUE,
  mp_status text,
  qr_code text, qr_code_base64 text, ticket_url text,
  expira_em timestamptz,
  aceite_termos_em timestamptz NOT NULL,
  ip text,
  ultima_conferencia timestamptz,
  pago_em timestamptz, reembolsado_em timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX purchase_order_email ON purchase_order(lower(email), created_at);
CREATE INDEX purchase_order_status ON purchase_order(status, created_at);

CREATE TABLE payment_event (       -- notificações recebidas (só id e resultado; o corpo nunca é confiável)
  id bigserial PRIMARY KEY,
  order_id uuid REFERENCES purchase_order(id),
  mp_payment_id text NOT NULL,
  assinatura_ok boolean,
  conferiu boolean NOT NULL DEFAULT false,
  recebido_em timestamptz NOT NULL DEFAULT now()
);
