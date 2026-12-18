-- Marco 107: o motor 2D papel ficou pronto; semeia o preset de sistema dele (conteúdo = presets/papel_2d.json).
INSERT INTO animation_preset (slug, titulo, motor, spec) VALUES
  ('papel_2d', '2D papel', '2d_papel', '{"versao": 2, "nome": "papel_2d", "titulo": "2D papel", "descricao": "Desenho chapado de boneco recortado, corte a cada 1,3 s, lupa e ✓ no produto, legenda no topo com palavra-chave em destaque.", "motor": "2d_papel", "gags": {"reacoes": ["susto", "facepalm", "sei_la", "comemorar"]}, "final": "olhar_camera"}'::jsonb);
