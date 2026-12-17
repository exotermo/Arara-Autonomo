-- Marco 093: editor de vídeo (timeline). A edição é uma lista de decisões (EDL) sobre a placa 3D já renderizada;
-- exportar não chama IA nem Blender, só o ffmpeg do worker. Um job por (pacote, hash da EDL): clicar 10 vezes exporta 1 vez.
CREATE TABLE edit_decision (
    package_id  uuid PRIMARY KEY REFERENCES production_package(id) ON DELETE CASCADE,
    edl         jsonb NOT NULL,
    edl_hash    text NOT NULL,
    updated_by  uuid REFERENCES app_user(id) ON DELETE SET NULL,
    updated_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE edit_job (
    id          uuid PRIMARY KEY,
    package_id  uuid NOT NULL REFERENCES production_package(id) ON DELETE CASCADE,
    edl_hash    text NOT NULL,
    edl         jsonb NOT NULL,
    state       text NOT NULL DEFAULT 'PENDING' CHECK (state IN ('PENDING','RUNNING','DONE','FAILED')),
    attempts    integer NOT NULL DEFAULT 0,
    lease_until timestamptz,
    worker_id   text,
    error       text,
    bytes       bigint,
    preview     bytea,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (package_id, edl_hash)
);
CREATE INDEX edit_job_fila_idx ON edit_job (state, created_at);

-- Catálogo de músicas e efeitos que o worker publica (só metadados: o arquivo de áudio fica na máquina do worker).
CREATE TABLE editor_catalogo (
    id          smallint PRIMARY KEY CHECK (id = 1),
    conteudo    jsonb NOT NULL,
    atualizado_em timestamptz NOT NULL DEFAULT now()
);
