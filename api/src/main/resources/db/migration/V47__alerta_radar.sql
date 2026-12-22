-- Alerta diário do Radar (marco 114): de manhã, depois da busca, os melhores achados novos no WhatsApp de cada cliente com a frente RADAR.
ALTER TABLE preferencia_aviso
  ADD COLUMN alerta_radar boolean NOT NULL DEFAULT true,
  ADD COLUMN alerta_radar_hora smallint NOT NULL DEFAULT 8 CHECK (alerta_radar_hora BETWEEN 6 AND 12);
CREATE TABLE alerta_radar_enviado (
  user_id uuid NOT NULL REFERENCES app_user(id),
  dia date NOT NULL,
  achados smallint NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, dia)
);
-- produtos já avisados: o resumo das 20h não repete e o alerta de amanhã também não
CREATE TABLE alerta_radar_produto (
  user_id uuid NOT NULL REFERENCES app_user(id),
  product_id uuid NOT NULL REFERENCES radar_product(id),
  dia date NOT NULL,
  PRIMARY KEY (user_id, product_id)
);
