-- Presets de animação no banco (marco 106): os do sistema (dono_id NULL) e os que cada cliente cria.
-- O formato é o de producao-audiovisual/presets/schema.json (cópia em src/main/resources/preset-schema.json).
-- O vídeo pedido guarda uma cópia congelada do spec em content_project.brief.preset_spec: editar o preset depois
-- não muda vídeo já pedido.
CREATE TABLE animation_preset (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  dono_id uuid REFERENCES app_user(id) ON DELETE CASCADE,
  slug text NOT NULL CHECK (slug ~ '^[a-z0-9][a-z0-9_-]{1,39}$'),
  titulo text NOT NULL CHECK (length(titulo) BETWEEN 1 AND 80),
  motor text NOT NULL,
  spec jsonb NOT NULL CHECK (jsonb_typeof(spec) = 'object' AND length(spec::text) <= 16384),
  versao integer NOT NULL DEFAULT 1,
  ativo boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
-- Um slug por dono entre os ativos (apagar desativa; o slug pode ser reusado). Sistema: dono NULL.
CREATE UNIQUE INDEX animation_preset_slug_dono ON animation_preset (coalesce(dono_id, '00000000-0000-0000-0000-000000000000'::uuid), slug) WHERE ativo;
CREATE INDEX animation_preset_dono ON animation_preset (dono_id) WHERE ativo;

-- Sementes: os mesmos arquivos de producao-audiovisual/presets/*.json (testes/test_presets.py confere).
INSERT INTO animation_preset (slug, titulo, motor, spec) VALUES
  ('padrao', 'Episódio padrão', '3d_cartoon', '{"nome": "padrao", "titulo": "Episódio padrão", "descricao": "Problema, tentativas desastradas, produto em uso em close e quebra da quarta parede no fim."}'::jsonb),
  ('caos_total', 'Caos total', '3d_cartoon', '{"nome": "caos_total", "titulo": "Caos total", "descricao": "Reações exageradas, câmera tremendo e produto que sai da mão em seguida.", "gags": {"reacoes": ["susto", "raiva", "facepalm", "desmaiar"], "tremor": {"ativo": true, "intensidade": 0.02, "velocidade": 4.0}}, "produto": {"baixa_apos_s": 1.6}, "final": "olhar_camera"}'::jsonb),
  ('demonstracao_calma', 'Demonstração calma', '3d_cartoon', '{"nome": "demonstracao_calma", "titulo": "Demonstração calma", "descricao": "Poucas reações, câmera firme e produto mais tempo em close; fecha comemorando.", "gags": {"reacoes": ["sei_la", "comemorar"], "tremor": {"ativo": false, "intensidade": 0.0, "velocidade": 3.0}}, "produto": {"baixa_apos_s": 3.0, "ocupacao_close": 0.48}, "final": "comemorar"}'::jsonb),
  ('claude_livre', 'Claude escreve a cena', '3d_cartoon', '{"nome": "claude_livre", "titulo": "Claude escreve a cena", "descricao": "O Claude adapta a cena ao roteiro desde o início: mais sob medida e mais caro. Para gags fora dos outros presets.", "claude": "sempre"}'::jsonb);

-- Chaves de API ganham presets:read e presets:write (8 escopos ao todo).
ALTER TABLE api_key DROP CONSTRAINT api_key_escopos_check;
ALTER TABLE api_key ADD CONSTRAINT api_key_escopos_check CHECK (cardinality(escopos) BETWEEN 1 AND 8);
