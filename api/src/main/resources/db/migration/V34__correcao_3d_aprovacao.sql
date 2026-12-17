-- Marco 103: a rodada de correção no 3D vira um pedido de aprovação no WhatsApp com o custo estimado.
-- Aprovada, nasce uma nova versão do pacote (mesmo roteiro, mesma pasta de cena) que volta ao gateway de cena com os
-- pedidos; rejeitada, a rodada é devolvida (não conta das 2) e os marcadores voltam a ficar abertos.
ALTER TABLE approval_request DROP CONSTRAINT approval_request_kind_check;
ALTER TABLE approval_request ADD CONSTRAINT approval_request_kind_check
  CHECK (kind IN ('TOPIC','PRODUCT','LINK','SCRIPT','VIDEO','PUBLICATION','CORRECAO_3D'));
-- A correção convive com a aprovação de vídeo pendente da mesma versão (ela a encerra quando aprovada).
DROP INDEX one_pending_topic_approval;
CREATE UNIQUE INDEX one_pending_topic_approval ON approval_request(project_id)
  WHERE status='PENDING' AND kind NOT IN ('PUBLICATION','CORRECAO_3D');
CREATE UNIQUE INDEX one_pending_correcao ON approval_request(project_id) WHERE status='PENDING' AND kind='CORRECAO_3D';

ALTER TABLE edit_correcao ADD COLUMN approval_id uuid UNIQUE REFERENCES approval_request(id);
ALTER TABLE edit_correcao ADD COLUMN estado text NOT NULL DEFAULT 'APROVADA'
  CHECK (estado IN ('AGUARDANDO_APROVACAO','APROVADA','REJEITADA'));
ALTER TABLE edit_correcao ADD COLUMN novo_package_id uuid REFERENCES production_package(id);
ALTER TABLE edit_correcao ADD COLUMN custo_estimado jsonb;
ALTER TABLE edit_correcao ADD COLUMN decidida_em timestamptz;
-- Rodadas valem por projeto (a correção cria outro pacote); a rejeitada não ocupa o número.
ALTER TABLE edit_correcao DROP CONSTRAINT edit_correcao_package_id_rodada_key;
ALTER TABLE edit_correcao ADD COLUMN project_id uuid REFERENCES content_project(id);
UPDATE edit_correcao c SET project_id=k.project_id FROM production_package k WHERE k.id=c.package_id;
ALTER TABLE edit_correcao ALTER COLUMN project_id SET NOT NULL;
CREATE UNIQUE INDEX edit_correcao_rodada ON edit_correcao(project_id, rodada) WHERE estado<>'REJEITADA';
-- Rodadas de antes deste marco só geraram um aviso e nunca foram executadas: são devolvidas (marcadores reabertos)
-- para o usuário pedir de novo e receber a mensagem de aprovação com o custo.
UPDATE edit_marker m SET estado='ABERTO', rodada=NULL FROM edit_correcao c
  WHERE c.novo_package_id IS NULL AND c.approval_id IS NULL AND m.package_id=c.package_id AND m.rodada=c.rodada AND m.estado='ENVIADO';
UPDATE edit_correcao SET estado='REJEITADA' WHERE approval_id IS NULL AND novo_package_id IS NULL;
