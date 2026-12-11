-- Marco 045: depois do VIDEO aprovado, o worker envia o vídeo final e o Pombo o entrega ao operador.
CREATE TABLE package_final (
  package_id uuid PRIMARY KEY REFERENCES production_package(id),
  sha256 text NOT NULL CHECK (sha256 ~ '^[a-f0-9]{64}$'),
  bytes bigint NOT NULL CHECK (bytes > 0),
  -- NULL quando o arquivo passa do limite do WhatsApp: o operador recebe só o caminho local.
  content bytea CHECK (content IS NULL OR octet_length(content) <= 14000000),
  local_path text NOT NULL CHECK (length(local_path) BETWEEN 1 AND 1000),
  created_at timestamptz NOT NULL DEFAULT now()
);
