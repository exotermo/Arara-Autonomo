-- Marco 081: frentes contratadas por usuário. Quem já existe mantém acesso a tudo (nenhuma mudança de comportamento).
ALTER TABLE app_user ADD COLUMN frentes text[] NOT NULL DEFAULT '{VIDEO3D,LINK,RADAR}'
  CHECK (frentes <@ ARRAY['VIDEO3D','LINK','RADAR']);
ALTER TABLE user_invite ADD COLUMN frentes text[] NOT NULL DEFAULT '{VIDEO3D}'
  CHECK (frentes <@ ARRAY['VIDEO3D','LINK','RADAR']);
