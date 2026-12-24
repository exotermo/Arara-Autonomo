-- Relatório semanal de desempenho (domingo, na hora do resumo do cliente): uma vez por cliente e semana.
CREATE TABLE relatorio_semanal_enviado (
  user_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
  semana date NOT NULL,
  canais text NOT NULL DEFAULT '',
  enviado_em timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, semana)
);
