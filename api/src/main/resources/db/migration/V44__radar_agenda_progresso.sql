-- Progresso da coleta em andamento (marco 112): o serviço do host informa a etapa; o painel mostra "Etapa 2 de 8".
ALTER TABLE radar_agenda ADD COLUMN progresso jsonb;
