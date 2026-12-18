-- Preço acessível (beta de Natal): assinatura mensal com créditos de vídeo. Os planos antigos saem da vitrine,
-- mas pedidos e acessos já comprados continuam valendo.
ALTER TABLE plan
  ADD COLUMN creditos integer NOT NULL DEFAULT 0 CHECK (creditos BETWEEN 0 AND 1000),
  ADD COLUMN validade_dias integer NOT NULL DEFAULT 30 CHECK (validade_dias BETWEEN 1 AND 366),
  ADD COLUMN publico boolean NOT NULL DEFAULT true,       -- false: só aparece com ARARA_PLANO_TESTE=1
  ADD COLUMN destaque boolean NOT NULL DEFAULT false,
  ADD COLUMN inclui text[] NOT NULL DEFAULT '{}';
UPDATE plan SET creditos = 1 WHERE unidade = 'VIDEO';
UPDATE plan SET ativo = false WHERE code IN ('video-3d', 'video-link', 'radar-mensal');

INSERT INTO plan(code, nome, descricao, preco_centavos, frentes, unidade, ordem, creditos, validade_dias, publico, destaque, inclui) VALUES
 ('iniciante', 'Iniciante', 'Para quem está começando: 10 vídeos por mês a partir dos seus roteiros.', 3990, '{VIDEO3D}', 'MES', 1, 10, 30, true, false,
  '{"10 vídeos por mês (até 3 min)","Todos os presets de animação 3D e 2D","1ª correção de cada vídeo grátis","Editor de vídeo"}'),
 ('criador', 'Criador', 'Para quem posta todo dia: 25 vídeos por mês, busca de produto, link de afiliado e postagem.', 7990, '{VIDEO3D,LINK,RADAR}', 'MES', 2, 25, 30, true, true,
  '{"25 vídeos por mês (até 3 min)","Radar de produtos em alta","Link de afiliado e postagem nas redes","Todos os presets 3D e 2D","1ª correção de cada vídeo grátis"}'),
 ('avulso', 'Vídeo avulso', 'Um vídeo para testar, sem mensalidade. Vale por 90 dias.', 2490, '{VIDEO3D}', 'VIDEO', 3, 1, 90, true, false,
  '{"1 vídeo (até 3 min)","Todos os presets de animação","1ª correção grátis"}'),
 ('teste-1', 'Teste de pagamento', 'Plano interno para testar a compra de ponta a ponta.', 100, '{VIDEO3D}', 'VIDEO', 99, 1, 7, false, false,
  '{"1 vídeo (teste)"}');

-- Correção do 3D a partir da 2ª rodada gasta 1 crédito; volta para o mesmo plano se for recusada ou vencer.
ALTER TABLE edit_correcao
  ADD COLUMN creditos_debitados integer NOT NULL DEFAULT 0 CHECK (creditos_debitados >= 0),
  ADD COLUMN entitlement_id uuid REFERENCES entitlement(id);
