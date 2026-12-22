-- Ideia de vídeo de cada produto do Radar, gerada por um modelo que olha a foto (marco 116).
ALTER TABLE radar_product
  ADD COLUMN ideia text CHECK (ideia IS NULL OR length(ideia) BETWEEN 10 AND 400),
  ADD COLUMN uso text CHECK (uso IS NULL OR length(uso) BETWEEN 10 AND 400),
  ADD COLUMN ideia_em timestamptz;
