-- Arquivar só esconde o projeto da lista do painel; não muda estado, aprovações nem produção.
ALTER TABLE content_project ADD COLUMN archived_at timestamptz;
CREATE INDEX content_project_archived ON content_project(archived_at);
