-- Webhooks de saída (marco 090): o usuário cadastra um endereço HTTPS (n8n, Zapier, Make, o próprio servidor) e recebe eventos assinados.
CREATE TABLE webhook_endpoint (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES app_user(id),
  url text NOT NULL CHECK (length(url) BETWEEN 10 AND 500),
  segredo_cifrado bytea NOT NULL,
  eventos text[] NOT NULL CHECK (cardinality(eventos) BETWEEN 1 AND 20),
  ativo boolean NOT NULL DEFAULT true,
  falhas_seguidas integer NOT NULL DEFAULT 0,
  desativado_motivo text,
  criado_em timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX webhook_endpoint_usuario ON webhook_endpoint(user_id);

CREATE TABLE webhook_event (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES app_user(id),
  tipo text NOT NULL,
  project_id uuid,
  dados jsonb NOT NULL DEFAULT '{}'::jsonb,
  criado_em timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE webhook_delivery (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  event_id bigint NOT NULL REFERENCES webhook_event(id),
  endpoint_id uuid NOT NULL REFERENCES webhook_endpoint(id) ON DELETE CASCADE,
  status text NOT NULL DEFAULT 'PENDENTE' CHECK (status IN ('PENDENTE','ENVIADO','FALHOU')),
  tentativas integer NOT NULL DEFAULT 0,
  proximo_envio timestamptz NOT NULL DEFAULT now(),
  http_status integer,
  erro text,
  criado_em timestamptz NOT NULL DEFAULT now(),
  enviado_em timestamptz,
  UNIQUE (event_id, endpoint_id)
);
CREATE INDEX webhook_delivery_fila ON webhook_delivery(proximo_envio) WHERE status = 'PENDENTE';
CREATE INDEX webhook_delivery_endpoint ON webhook_delivery(endpoint_id, id DESC);

-- Geração dos eventos por gatilhos: nenhum ponto do código que muda projetos precisa saber de webhooks.
-- O evento só nasce se o dono tem um endpoint ativo inscrito nele, e um erro aqui nunca derruba a operação que o causou.
CREATE FUNCTION arara_emitir(p_user uuid, p_tipo text, p_projeto uuid, p_dados jsonb) RETURNS void LANGUAGE plpgsql AS $$
DECLARE ev bigint;
BEGIN
  IF p_user IS NULL THEN RETURN; END IF;
  IF NOT EXISTS (SELECT 1 FROM webhook_endpoint e WHERE e.user_id = p_user AND e.ativo AND (p_tipo = ANY(e.eventos) OR '*' = ANY(e.eventos))) THEN RETURN; END IF;
  INSERT INTO webhook_event(user_id, tipo, project_id, dados) VALUES (p_user, p_tipo, p_projeto, p_dados) RETURNING id INTO ev;
  INSERT INTO webhook_delivery(event_id, endpoint_id)
    SELECT ev, e.id FROM webhook_endpoint e WHERE e.user_id = p_user AND e.ativo AND (p_tipo = ANY(e.eventos) OR '*' = ANY(e.eventos));
EXCEPTION WHEN OTHERS THEN
  RAISE WARNING 'webhook: evento % não registrado (%)', p_tipo, SQLERRM;
END $$;

CREATE FUNCTION arara_trg_projeto() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE t text;
BEGIN
  IF TG_OP = 'INSERT' THEN
    PERFORM arara_emitir(NEW.owner_id, 'project.created', NEW.id, jsonb_build_object('status', NEW.status, 'origin', NEW.origin));
    RETURN NEW;
  END IF;
  IF NEW.status IS DISTINCT FROM OLD.status THEN
    PERFORM arara_emitir(NEW.owner_id, 'project.status_changed', NEW.id, jsonb_build_object('status', NEW.status, 'previous', OLD.status));
    t := CASE NEW.status WHEN 'WAITING_SCRIPT_APPROVAL' THEN 'script.approval_requested' WHEN 'WAITING_VIDEO_APPROVAL' THEN 'video.ready'
                         WHEN 'VIDEO_APPROVED' THEN 'video.approved' WHEN 'VIDEO_REJECTED' THEN 'video.rejected' END;
    IF t IS NOT NULL THEN PERFORM arara_emitir(NEW.owner_id, t, NEW.id, jsonb_build_object('status', NEW.status)); END IF;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER arara_projeto AFTER INSERT OR UPDATE OF status ON content_project FOR EACH ROW EXECUTE FUNCTION arara_trg_projeto();

CREATE FUNCTION arara_trg_pacote() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE dono uuid;
BEGIN
  IF NEW.state IS DISTINCT FROM OLD.state AND NEW.state IN ('PRODUCED', 'PRODUCTION_FAILED') THEN
    SELECT owner_id INTO dono FROM content_project WHERE id = NEW.project_id;
    PERFORM arara_emitir(dono, CASE NEW.state WHEN 'PRODUCED' THEN 'production.finished' ELSE 'production.failed' END, NEW.project_id, jsonb_build_object('packageId', NEW.id));
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER arara_pacote AFTER UPDATE OF state ON production_package FOR EACH ROW EXECUTE FUNCTION arara_trg_pacote();

CREATE FUNCTION arara_trg_decisao() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.status = 'APROVADO' AND (TG_OP = 'INSERT' OR OLD.status IS DISTINCT FROM 'APROVADO') THEN
    PERFORM arara_emitir(NEW.user_id, 'radar.product.approved', NULL, jsonb_build_object('productId', NEW.product_id));
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER arara_decisao AFTER INSERT OR UPDATE OF status ON radar_decision FOR EACH ROW EXECUTE FUNCTION arara_trg_decisao();

CREATE FUNCTION arara_trg_plano() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE dono uuid;
BEGIN
  SELECT id INTO dono FROM app_user WHERE lower(email) = lower(NEW.email) AND disabled_at IS NULL;
  PERFORM arara_emitir(dono, 'plan.activated', NULL, jsonb_build_object('plano', NEW.plan_code, 'expiraEm', NEW.expira_em));
  RETURN NEW;
END $$;
CREATE TRIGGER arara_plano AFTER INSERT ON entitlement FOR EACH ROW EXECUTE FUNCTION arara_trg_plano();
