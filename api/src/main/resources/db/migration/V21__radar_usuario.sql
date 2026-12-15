-- Marco 080: decisões e nichos acompanhados passam a ser por usuário; produtos ligados ao nicho sugerido (subnicho).
CREATE TABLE radar_decision (
  user_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
  product_id uuid NOT NULL REFERENCES radar_product(id) ON DELETE CASCADE,
  status text NOT NULL CHECK (status IN ('APROVADO','DESCARTADO','VIROU_VIDEO')),
  projeto_id uuid REFERENCES content_project(id),
  decidido_em timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, product_id),
  CHECK ((status = 'VIROU_VIDEO') = (projeto_id IS NOT NULL))
);
CREATE INDEX radar_decision_produto ON radar_decision(product_id);
CREATE TABLE radar_follow (
  user_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
  niche_id uuid NOT NULL REFERENCES radar_niche(id) ON DELETE CASCADE,
  criado_em timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, niche_id)
);
ALTER TABLE radar_product ADD COLUMN subnicho_id uuid REFERENCES radar_niche(id) ON DELETE SET NULL;
CREATE INDEX radar_product_subnicho ON radar_product(subnicho_id) WHERE subnicho_id IS NOT NULL;

-- O que o administrador já tinha "ligado" (clicou em Acompanhar) vira acompanhamento dele; a coluna ativo dos sugeridos volta a ser só curadoria.
INSERT INTO radar_follow(user_id, niche_id) SELECT u.id, n.id FROM app_user u JOIN radar_niche n ON n.origem = 'SUGERIDO' AND n.ativo WHERE u.role = 'ADMIN';
UPDATE radar_niche SET ativo = false WHERE origem = 'SUGERIDO';
-- Decisões globais antigas (radar_product.status) passam para o administrador, se houver alguma.
INSERT INTO radar_decision(user_id, product_id, status, projeto_id)
  SELECT (SELECT id FROM app_user WHERE role = 'ADMIN' ORDER BY created_at LIMIT 1), p.id, p.status, p.projeto_id
  FROM radar_product p WHERE p.status <> 'NOVO' AND EXISTS (SELECT 1 FROM app_user WHERE role = 'ADMIN');
