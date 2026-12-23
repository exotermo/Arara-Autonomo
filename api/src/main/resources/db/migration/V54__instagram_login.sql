-- Login pelo Instagram (API do Instagram com Login do Instagram): conexão própria, sem Página do Facebook.
ALTER TABLE social_connection DROP CONSTRAINT IF EXISTS social_connection_provider_check;
ALTER TABLE social_connection ADD CONSTRAINT social_connection_provider_check CHECK (provider IN ('GOOGLE','TIKTOK','META','INSTAGRAM'));
