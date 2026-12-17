-- Marco 098: o vídeo montado pelo editor (qualidade total) vai para Arquivos do usuário, como o vídeo final aprovado.
-- Fica um arquivo ativo por pacote e tipo: uma exportação nova substitui a anterior.
ALTER TABLE user_file DROP CONSTRAINT user_file_tipo_check;
ALTER TABLE user_file ADD CONSTRAINT user_file_tipo_check CHECK (tipo IN ('VIDEO_FINAL','VIDEO_EDITADO'));
ALTER TABLE edit_job ADD COLUMN file_id uuid REFERENCES user_file(id) ON DELETE SET NULL;
