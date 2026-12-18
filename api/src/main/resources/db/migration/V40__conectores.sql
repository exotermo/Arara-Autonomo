-- Integrações plug and play (marco 110): conexões OAuth de vários provedores, credenciais de afiliado do cliente,
-- preferências do resumo diário e métricas dos vídeos publicados.

-- OAuth: além do Google, TikTok e Meta. O "segredo" guardado é o refresh token (Google, TikTok) ou o token longo do
-- usuário (Meta, que não tem refresh); o token curto fica em cache cifrado até expirar.
ALTER TABLE social_connection DROP CONSTRAINT IF EXISTS social_connection_provider_check;
ALTER TABLE social_connection ADD CONSTRAINT social_connection_provider_check CHECK (provider IN ('GOOGLE','TIKTOK','META'));
ALTER TABLE social_connection ADD COLUMN access_cifrado bytea;
ALTER TABLE social_connection ADD COLUMN expira_em timestamptz;
ALTER TABLE social_connection ADD COLUMN detalhes jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(detalhes) = 'object');
ALTER TABLE social_connection ADD COLUMN segredo_expira_em timestamptz;   -- Meta: o token longo vale ~60 dias

-- Afiliados e lojas: o cliente cola as próprias credenciais; validadas antes de salvar, cifradas em bloco.
CREATE TABLE credencial_cliente (
  user_id uuid NOT NULL REFERENCES app_user(id),
  provedor text NOT NULL CHECK (provedor IN ('SHOPEE','MERCADO_LIVRE','MAGALU','AMAZON','HOTMART','KIWIFY')),
  campos_cifrados bytea NOT NULL,
  conta text NOT NULL CHECK (length(conta) BETWEEN 1 AND 200),
  validado_em timestamptz NOT NULL DEFAULT now(),
  ultimo_erro text,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, provedor)
);

-- Resumo do dia (20h por padrão) e entrega no Drive.
CREATE TABLE preferencia_aviso (
  user_id uuid PRIMARY KEY REFERENCES app_user(id),
  resumo_whatsapp boolean NOT NULL DEFAULT true,
  resumo_email boolean NOT NULL DEFAULT true,
  hora smallint NOT NULL DEFAULT 20 CHECK (hora BETWEEN 6 AND 23),
  drive_entrega boolean NOT NULL DEFAULT false,
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE resumo_enviado (
  user_id uuid NOT NULL REFERENCES app_user(id),
  dia date NOT NULL,
  canais text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, dia)
);

-- Métricas por publicação e dia (o coletor sobrescreve o dia corrente) e vendas/comissões dos programas de afiliado.
CREATE TABLE metrica_video (
  publication_id uuid NOT NULL REFERENCES publication(id),
  dia date NOT NULL,
  provedor text NOT NULL,
  views bigint, likes bigint, comentarios bigint, compartilhamentos bigint,
  minutos_assistidos numeric, retencao_media numeric, inscritos bigint,
  extra jsonb NOT NULL DEFAULT '{}'::jsonb,
  coletado_em timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (publication_id, dia)
);
CREATE TABLE venda_afiliado (
  user_id uuid NOT NULL REFERENCES app_user(id),
  provedor text NOT NULL,
  pedido_ref text NOT NULL,
  produto text,
  produto_ref text,
  dia date NOT NULL,
  valor numeric, comissao numeric,
  status text,
  coletado_em timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, provedor, pedido_ref)
);
CREATE INDEX venda_afiliado_dia ON venda_afiliado(user_id, dia);

-- Kwai é assistido: o cliente posta e confirma; guardamos o link informado.
ALTER TABLE publication DROP CONSTRAINT IF EXISTS publication_state_check;
ALTER TABLE publication ADD CONSTRAINT publication_state_check CHECK (state IN
  ('WAITING_APPROVAL','APPROVED','REJECTED','PUBLISHING','PUBLISHED','REHEARSED','FAILED','UNKNOWN','NEEDS_HUMAN','ASSISTED'));

-- Link de afiliado: guarda a URL original quando um conector de loja a converte.
ALTER TABLE affiliate_link ADD COLUMN url_original text;
ALTER TABLE affiliate_link ADD COLUMN conversor text;

-- Entrega no Google Drive (pasta "Arara" criada pelo app): uma linha por arquivo final; nunca reenviado sozinho.
CREATE TABLE entrega_drive (
  file_id uuid PRIMARY KEY REFERENCES user_file(id),
  user_id uuid NOT NULL REFERENCES app_user(id),
  status text NOT NULL CHECK (status IN ('ENVIANDO','ENVIADO','FALHOU')),
  tentativas integer NOT NULL DEFAULT 1,
  drive_id text,
  link text,
  erro text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

-- Webhooks: publicação concluída (com o link) e postagem que espera o cliente (Kwai, rascunho do TikTok).
CREATE FUNCTION arara_trg_publicacao() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE dono uuid;
BEGIN
  IF NEW.state IS DISTINCT FROM OLD.state AND NEW.mode = 'LIVE' AND NEW.state IN ('PUBLISHED','ASSISTED') THEN
    SELECT owner_id INTO dono FROM content_project WHERE id = NEW.project_id;
    PERFORM arara_emitir(dono, CASE NEW.state WHEN 'PUBLISHED' THEN 'publication.published' ELSE 'publication.assisted' END, NEW.project_id,
      jsonb_strip_nulls(jsonb_build_object('publicationId', NEW.id, 'destination', NEW.destination, 'url', NEW.remote_url)));
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER publicacao_webhook AFTER UPDATE OF state ON publication FOR EACH ROW EXECUTE FUNCTION arara_trg_publicacao();
