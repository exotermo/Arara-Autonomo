-- Painel único no WhatsApp: cada destinatário tem uma mensagem viva, editada enquanto a janela do WhatsApp (15 min) está aberta
-- e trocada por uma nova (apagando a antiga) depois disso.
CREATE TABLE painel_whatsapp (
  destino text PRIMARY KEY,
  mensagem_id uuid NOT NULL,
  enviada_em timestamptz NOT NULL DEFAULT now(),
  atualizada_em timestamptz NOT NULL DEFAULT now(),
  texto_hash text NOT NULL
);
