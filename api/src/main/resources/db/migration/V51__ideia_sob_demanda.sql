-- Ideia de vídeo gerada na hora: quando alguém responde VIDEO n e o produto ainda não tem ideia, o projeto espera
-- (brief.aguardaIdeia) até o worker gravar a ideia ou até o prazo, e só então abre a aprovação do tema.
ALTER TABLE radar_product ADD COLUMN ideia_pedida_em timestamptz;
