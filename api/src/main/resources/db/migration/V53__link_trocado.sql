-- Troca consentida do link de afiliado na tela de postagem: guarda o link que veio do fluxo para poder voltar a ele.
ALTER TABLE affiliate_link ADD COLUMN url_fluxo text;
