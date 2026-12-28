-- Fila de criação do visual dos atores 2.5D (marco 121): o serviço do computador pega o ator, faz a arte em camadas e a
-- profundidade, e sobe os arquivos. O dono aprova ou pede para refazer. Os arquivos ficam no banco (poucas centenas de KB).
ALTER TABLE ator
  ADD COLUMN visual_estado text NOT NULL DEFAULT 'AGUARDANDO' CHECK (visual_estado IN ('AGUARDANDO','PRODUZINDO','REVISAO','APROVADO','FALHOU')),
  ADD COLUMN visual_tentativas int NOT NULL DEFAULT 0,
  ADD COLUMN visual_lease_ate timestamptz,
  ADD COLUMN visual_erro text CHECK (char_length(visual_erro) <= 1000),
  ADD COLUMN visual_nota text CHECK (char_length(visual_nota) <= 600),
  ADD COLUMN visual_versao int NOT NULL DEFAULT 0;

CREATE TABLE ator_arquivo (
  ator_id uuid NOT NULL REFERENCES ator(id) ON DELETE CASCADE,
  nome text NOT NULL CHECK (nome ~ '^[a-z0-9][a-z0-9_.-]{0,58}$'),
  tipo text NOT NULL CHECK (tipo IN ('image/png','video/mp4','application/json')),
  conteudo bytea NOT NULL CHECK (octet_length(conteudo) BETWEEN 1 AND 8000000),
  enviado_em timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (ator_id, nome)
);

-- O protagonista do sistema já tem visual: nada a produzir.
UPDATE ator SET visual_estado='APROVADO' WHERE status='PRONTO';
