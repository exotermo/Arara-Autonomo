-- Briefing do operador para o roteiro: onde e como o produto é usado de verdade (vai ao Lumi como dado).
ALTER TABLE content_project ADD COLUMN script_briefing text CHECK (script_briefing IS NULL OR length(script_briefing) BETWEEN 10 AND 600);
