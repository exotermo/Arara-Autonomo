-- Correção de texto e thumb de uma publicação, pedida pelo dono (WhatsApp ou painel): vale só para aquela rede.
ALTER TABLE publication ADD COLUMN texto_corrigido jsonb;
ALTER TABLE publication ADD COLUMN thumb_corrigida bytea;

CREATE TABLE publication_correcao (
  id uuid PRIMARY KEY,
  publication_id uuid NOT NULL REFERENCES publication(id) ON DELETE CASCADE,
  tipo text NOT NULL CHECK (tipo IN ('THUMB','DESCRICAO')),
  pedido text NOT NULL CHECK (length(pedido) BETWEEN 3 AND 600),
  estado text NOT NULL DEFAULT 'PENDENTE' CHECK (estado IN ('PENDENTE','FEITA','FALHOU','CANCELADA')),
  erro text,
  criado_em timestamptz NOT NULL DEFAULT now(),
  concluido_em timestamptz
);
CREATE INDEX publication_correcao_pendente ON publication_correcao (criado_em) WHERE estado='PENDENTE';
CREATE INDEX publication_correcao_pub ON publication_correcao (publication_id);
