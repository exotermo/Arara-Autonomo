-- Marco 084: o que cada pedido pago libera (por 30 dias), fila de e-mails e convites ligados ao pedido.
CREATE TABLE entitlement (
  id uuid PRIMARY KEY,
  order_id uuid NOT NULL UNIQUE REFERENCES purchase_order(id),
  email text NOT NULL,                                   -- vale para a conta com esse e-mail, existente ou futura
  plan_code text NOT NULL REFERENCES plan(code),
  frentes text[] NOT NULL CHECK (frentes <@ ARRAY['VIDEO3D','LINK','RADAR']),
  creditos_restantes integer NOT NULL DEFAULT 0 CHECK (creditos_restantes >= 0),   -- vídeos que ainda podem ser criados
  inicio timestamptz NOT NULL DEFAULT now(),
  expira_em timestamptz NOT NULL
);
CREATE INDEX entitlement_email ON entitlement(lower(email), expira_em);

CREATE TABLE email_outbox (
  id bigserial PRIMARY KEY,
  order_id uuid REFERENCES purchase_order(id),
  para text NOT NULL,
  assunto text NOT NULL,
  corpo text NOT NULL,
  link text,                                             -- convite pendente; apagado depois do envio
  status text NOT NULL DEFAULT 'PENDENTE' CHECK (status IN ('PENDENTE','ENVIADO','FALHOU')),
  tentativas integer NOT NULL DEFAULT 0,
  erro text,
  proximo_envio timestamptz NOT NULL DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now(),
  enviado_em timestamptz
);
CREATE INDEX email_outbox_fila ON email_outbox(proximo_envio) WHERE status = 'PENDENTE';
ALTER TABLE user_invite ADD COLUMN order_id uuid REFERENCES purchase_order(id);
