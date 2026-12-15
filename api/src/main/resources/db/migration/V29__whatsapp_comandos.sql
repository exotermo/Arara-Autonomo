-- Marco 092: comandos pelo WhatsApp (RADAR, VIDEO n) e resumo diário do Radar.
-- Cada pedido de sugestões grava um lote numerado; "VIDEO 2" olha o lote mais recente do operador.
CREATE TABLE whatsapp_sugestao (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    lote        uuid NOT NULL,
    numero      smallint NOT NULL CHECK (numero BETWEEN 1 AND 5),
    product_id  uuid NOT NULL REFERENCES radar_product(id) ON DELETE CASCADE,
    criado_em   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (lote, numero)
);
CREATE INDEX whatsapp_sugestao_user_idx ON whatsapp_sugestao (user_id, criado_em DESC);

-- Um resumo por dia, mesmo que a API reinicie no horário.
CREATE TABLE whatsapp_resumo (dia date PRIMARY KEY, enviado_em timestamptz NOT NULL DEFAULT now());
