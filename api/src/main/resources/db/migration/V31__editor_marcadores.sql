-- Marco 095: marcadores na timeline. Camada 1 = ajuste de edição (grátis), 3 = pedido de correção no 3D (usa IA, em lote, até 2 rodadas por vídeo).
CREATE TABLE edit_marker (
    id          uuid PRIMARY KEY,
    package_id  uuid NOT NULL REFERENCES production_package(id) ON DELETE CASCADE,
    t_ms        integer NOT NULL CHECK (t_ms BETWEEN 0 AND 3600000),
    texto       text NOT NULL CHECK (char_length(texto) BETWEEN 1 AND 300),
    camada      smallint NOT NULL CHECK (camada IN (1, 3)),
    estado      text NOT NULL DEFAULT 'ABERTO' CHECK (estado IN ('ABERTO','APLICADO','IGNORADO','ENVIADO')),
    rodada      smallint,
    created_by  uuid REFERENCES app_user(id) ON DELETE SET NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX edit_marker_pacote_idx ON edit_marker (package_id, t_ms);

CREATE TABLE edit_correcao (
    id          uuid PRIMARY KEY,
    package_id  uuid NOT NULL REFERENCES production_package(id) ON DELETE CASCADE,
    rodada      smallint NOT NULL CHECK (rodada BETWEEN 1 AND 2),
    pedidos     jsonb NOT NULL,
    created_by  uuid REFERENCES app_user(id) ON DELETE SET NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (package_id, rodada)
);
