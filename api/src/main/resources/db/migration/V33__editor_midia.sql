-- Marco 100: o que o editor mostra como clipes além da EDL: blocos de legenda, trechos de fala e picos da narração (forma de onda).
-- Publicado pelo worker a partir dos arquivos da produção; é só leitura para o painel.
CREATE TABLE edit_midia (
  package_id uuid PRIMARY KEY REFERENCES production_package(id) ON DELETE CASCADE,
  conteudo jsonb NOT NULL,
  atualizado_em timestamptz NOT NULL DEFAULT now()
);
