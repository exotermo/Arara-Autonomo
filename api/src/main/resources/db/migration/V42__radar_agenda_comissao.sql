-- Radar sempre atualizado (marco 112): agenda da coleta configurável pela plataforma, origem da comissão e o plano
-- "Radar + Afiliado" (busca de produtos e link de afiliado, sem vídeo).

CREATE TABLE radar_agenda (
  id            smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1),
  ativo         boolean NOT NULL DEFAULT true,
  horarios      text[] NOT NULL DEFAULT '{04:30}' CHECK (cardinality(horarios) BETWEEN 1 AND 6),
  fontes        text[] NOT NULL DEFAULT '{amazon_br,shopee_feed,shopee_api,mercado_livre_api,google_trends,youtube}',
  lumi          boolean NOT NULL DEFAULT true,
  pedir_agora   boolean NOT NULL DEFAULT false,
  rodando_desde timestamptz,
  dono          text,
  ultima_inicio timestamptz,
  ultima_fim    timestamptz,
  ultima_status text CHECK (ultima_status IS NULL OR ultima_status IN ('OK','PARCIAL','FALHOU','INTERROMPIDA')),
  ultima_resumo jsonb,
  atualizado_em timestamptz NOT NULL DEFAULT now(),
  atualizado_por uuid REFERENCES app_user(id)
);
INSERT INTO radar_agenda(id) VALUES (1);

-- De onde veio a comissão: API oficial (Shopee), central de afiliados (Mercado Livre) ou tabela pública (Amazon, estimativa).
ALTER TABLE radar_product ADD COLUMN comissao_origem text
  CHECK (comissao_origem IS NULL OR comissao_origem IN ('API','CENTRAL','TABELA'));
UPDATE radar_product SET comissao_origem = CASE WHEN marketplace = 'MERCADO_LIVRE' THEN 'CENTRAL' ELSE 'API' END
  WHERE comissao_pct IS NOT NULL;

-- Amazon: Comissão Padrão Fixa por categoria (associados.amazon.com.br, "Regulamento de Comissões Padrão", lido em
-- 18/12/2026; mesma tabela de worker-pesquisa/arara_pesquisa/radar/comissao_amazon.json). Estimativa até a próxima coleta.
UPDATE radar_product SET comissao_origem = 'TABELA', comissao_pct = CASE score_detalhe->>'departamento'
    WHEN 'beauty' THEN 13 WHEN 'baby-products' THEN 13 WHEN 'pet-products' THEN 11
    WHEN 'home' THEN 8 WHEN 'kitchen' THEN 8 WHEN 'hi' THEN 8 WHEN 'electronics' THEN 8 WHEN 'computers' THEN 8 WHEN 'office' THEN 8
    WHEN 'sports' THEN 8 WHEN 'lawn-and-garden' THEN 8 WHEN 'toys' THEN 8 WHEN 'appliances' THEN 8 WHEN 'videogames' THEN 8
    WHEN 'musical-instruments' THEN 8 WHEN 'furniture' THEN 8
    ELSE 7 END                                   -- automotivo, moda (roupas 11 %, calçados e bolsas 7 %: fica o menor) e Outros
  WHERE marketplace = 'AMAZON' AND comissao_pct IS NULL;

-- Plano Radar + Afiliado: R$ 19,90/mês, sem vídeo, à venda (decisão do usuário em 18/12/2026).
UPDATE plan SET ordem = ordem + 1 WHERE code IN ('criador', 'avulso');
INSERT INTO plan(code, nome, descricao, preco_centavos, frentes, unidade, ordem, creditos, validade_dias, publico, destaque, inclui) VALUES
 ('radar-afiliado', 'Radar + Afiliado', 'Para quem divulga produtos: o Radar acha o que está vendendo, mostra quanto você ganha e gera o seu link de afiliado.',
  1990, '{RADAR,LINK}', 'MES', 2, 0, 30, true, false,
  '{"Busca diária de produtos em alta","Comissão estimada em R$ de cada produto","Seu link de afiliado em 1 clique","Achados do dia no WhatsApp","Sem vídeos (assine o Criador para ter)"}');
