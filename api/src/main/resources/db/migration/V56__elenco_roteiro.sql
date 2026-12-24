-- Elenco (atores 2D, 2.5D, 3D e criados por IA), vozes (dubladores), cenários e roteiro em modelo (marco 120).
-- owner_id NULL = do sistema (todos veem); com dono = do usuário.
CREATE TABLE ator (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_id uuid REFERENCES app_user(id) ON DELETE CASCADE,
  nome text NOT NULL CHECK (char_length(nome) BETWEEN 2 AND 60),
  chave text NOT NULL,
  descricao text CHECK (char_length(descricao) <= 600),
  aparencia text CHECK (char_length(aparencia) <= 600),
  personalidade text CHECK (char_length(personalidade) <= 600),
  tipo text NOT NULL CHECK (tipo IN ('2D','2.5D','3D','IA')),
  voz text,
  etapas_feitas text[] NOT NULL DEFAULT '{}',
  status text NOT NULL DEFAULT 'EM_CRIACAO' CHECK (status IN ('PRONTO','EM_CRIACAO')),
  origem text NOT NULL DEFAULT 'PAINEL' CHECK (origem IN ('SISTEMA','WHATSAPP','PAINEL')),
  criado_em timestamptz NOT NULL DEFAULT now(),
  atualizado_em timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ator_dono_chave_uq ON ator (coalesce(owner_id, '00000000-0000-0000-0000-000000000000'::uuid), chave);

CREATE TABLE dublador (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_id uuid REFERENCES app_user(id) ON DELETE CASCADE,
  slug text NOT NULL,
  nome text NOT NULL CHECK (char_length(nome) BETWEEN 2 AND 60),
  motor text NOT NULL CHECK (motor IN ('kokoro','clone')),
  descricao text CHECK (char_length(descricao) <= 300),
  status text NOT NULL DEFAULT 'PRONTO' CHECK (status IN ('PRONTO','EM_CRIACAO')),
  criado_em timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX dublador_dono_slug_uq ON dublador (coalesce(owner_id, '00000000-0000-0000-0000-000000000000'::uuid), slug);

CREATE TABLE cenario (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_id uuid REFERENCES app_user(id) ON DELETE CASCADE,
  slug text NOT NULL,
  nome text NOT NULL CHECK (char_length(nome) BETWEEN 2 AND 80),
  descricao text CHECK (char_length(descricao) <= 300),
  palavras text[] NOT NULL DEFAULT '{}',
  status text NOT NULL DEFAULT 'PRONTO' CHECK (status IN ('PRONTO','EM_CRIACAO')),
  criado_em timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX cenario_dono_slug_uq ON cenario (coalesce(owner_id, '00000000-0000-0000-0000-000000000000'::uuid), slug);

-- Roteiro escrito no modelo (WhatsApp ou painel): o texto original e o que foi entendido, ligado ao projeto criado.
CREATE TABLE roteiro_modelo (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
  texto text NOT NULL CHECK (char_length(texto) <= 6000),
  dados jsonb NOT NULL,
  status text NOT NULL DEFAULT 'RASCUNHO' CHECK (status IN ('RASCUNHO','PROJETO')),
  projeto_id uuid REFERENCES content_project(id) ON DELETE SET NULL,
  criado_em timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX roteiro_modelo_user_idx ON roteiro_modelo (user_id, criado_em DESC);
CREATE INDEX roteiro_modelo_projeto_idx ON roteiro_modelo (projeto_id);

-- Conversa guiada do WhatsApp (menu do CRIAR ATOR): uma por usuário, expira em 30 minutos.
CREATE TABLE conversa_whatsapp (
  user_id uuid PRIMARY KEY REFERENCES app_user(id) ON DELETE CASCADE,
  fluxo text NOT NULL,
  passo text NOT NULL,
  dados jsonb NOT NULL DEFAULT '{}'::jsonb,
  atualizada_em timestamptz NOT NULL DEFAULT now()
);

INSERT INTO ator(owner_id,nome,chave,descricao,aparencia,personalidade,tipo,voz,etapas_feitas,status,origem) VALUES
  (NULL,'Protagonista','protagonista','O boneco fixo da série: ganha um apelido novo a cada episódio.','Boneco 3D, moletom laranja com capuz (há mais 3 figurinos).','Caótico e exagerado, reclama de tudo até o produto salvar o dia.','3D','pm_santa',
   ARRAY['FICHA','MODELO','VOZ','APROVACAO'],'PRONTO','SISTEMA');

INSERT INTO dublador(owner_id,slug,nome,motor,descricao) VALUES
  (NULL,'pm_santa','Santa','kokoro','Voz masculina do canal (Kokoro local, português do Brasil).'),
  (NULL,'pm_alex','Alex','kokoro','Voz masculina mais neutra (Kokoro local, português do Brasil).'),
  (NULL,'pf_dora','Dora','kokoro','Voz feminina (Kokoro local, português do Brasil).');

INSERT INTO cenario(owner_id,slug,nome,descricao,palavras) VALUES
  (NULL,'banheiro','Banheiro','Banheiro com pia, box e espelho.',ARRAY['banheiro','lavabo','chuveiro','box','privada']),
  (NULL,'cozinha','Cozinha','Cozinha com fogão, pia e geladeira.',ARRAY['cozinha','fogao','pia','geladeira','panela']),
  (NULL,'escritorio','Escritório','Home office com mesa, cadeira e computador.',ARRAY['escritorio','home office','mesa de trabalho','trabalho','computador']),
  (NULL,'garagem','Garagem','Garagem com bancada, ferramentas e carro.',ARRAY['garagem','oficina','mecanica','borracharia','carro','ferramenta','bancada']),
  (NULL,'parque','Parque','Área externa com árvores, banco e grama.',ARRAY['parque','praca','jardim','ao ar livre','banco de praca']),
  (NULL,'quarto','Quarto','Quarto com cama, guarda-roupa e criado-mudo.',ARRAY['quarto','cama','dormitorio','guarda roupa']),
  (NULL,'sala','Sala','Sala de estar com sofá, TV e estante.',ARRAY['sala','sofa','tv','estar','estante']);
