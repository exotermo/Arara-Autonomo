-- Extras vendidos no checkout (marco 115): somados ao mesmo Pix, entregues pelo operador junto com o vídeo.
CREATE TABLE extra (
  code text PRIMARY KEY CHECK (code ~ '^[a-z0-9-]{2,40}$'),
  nome text NOT NULL,
  descricao text NOT NULL,
  preco_centavos integer NOT NULL CHECK (preco_centavos > 0),
  ativo boolean NOT NULL DEFAULT true,
  ordem integer NOT NULL DEFAULT 0
);
INSERT INTO extra(code, nome, descricao, preco_centavos, ordem) VALUES
  ('roteiros-ab', 'Variações de roteiro (A/B)', '2 roteiros alternativos do mesmo produto para você testar qual vende mais.', 745, 1),
  ('miniaturas', 'Miniaturas do vídeo', 'Pacote de 3 miniaturas (capas) prontas para postar.', 495, 2),
  ('legenda-idioma', 'Legenda em outro idioma', 'Legenda em inglês ou espanhol no mesmo vídeo.', 645, 3),
  ('versao-anuncio', 'Versão extra para anúncio', 'Corte de 15 segundos do mesmo vídeo, pronto para anúncio pago.', 995, 4);
ALTER TABLE purchase_order ADD COLUMN extras text[] NOT NULL DEFAULT '{}';
