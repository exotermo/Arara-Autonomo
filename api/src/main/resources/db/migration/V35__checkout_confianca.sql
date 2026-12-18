-- Checkout que passa confiança (beta de Natal): WhatsApp do comprador, código do pedido, comprovante verificável
-- e a fila de mensagens ao cliente passa a ter canal (e-mail ou WhatsApp, enviados pelo Pombo ou por SMTP).
ALTER TABLE purchase_order
  ADD COLUMN telefone text CHECK (telefone ~ '^55[1-9][0-9]9?[0-9]{8}$'),
  ADD COLUMN aceite_whatsapp_em timestamptz,
  ADD COLUMN codigo text UNIQUE CHECK (codigo ~ '^ARA-[0-9A-HJKMNP-TV-Z]{4}-[0-9A-HJKMNP-TV-Z]{4}$'),
  ADD COLUMN comprovante text CHECK (comprovante ~ '^[0-9A-F]{64}$');

ALTER TABLE email_outbox
  ADD COLUMN canal text NOT NULL DEFAULT 'EMAIL' CHECK (canal IN ('EMAIL','WHATSAPP'));
