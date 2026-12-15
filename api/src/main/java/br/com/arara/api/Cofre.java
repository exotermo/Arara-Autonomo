package br.com.arara.api;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import java.security.SecureRandom;
import java.util.Base64;

/** Cifra segredos em repouso (segredo TOTP, depois tokens OAuth) com AES-256-GCM. A chave vem só do ambiente. */
@Component
class Cofre {
    private static final SecureRandom RNG = new SecureRandom();
    private final SecretKeySpec chave;

    Cofre(@Value("${ARARA_VAULT_KEY:}") String base64) {
        if (base64 == null || base64.isBlank()) { chave = null; return; }
        byte[] k;
        try { k = Base64.getDecoder().decode(base64.trim()); } catch (IllegalArgumentException e) { throw new IllegalArgumentException("ARARA_VAULT_KEY não é base64 válido"); }
        if (k.length != 32) throw new IllegalArgumentException("ARARA_VAULT_KEY precisa ter 32 bytes (openssl rand -base64 32)");
        chave = new SecretKeySpec(k, "AES");
    }

    boolean disponivel() { return chave != null; }

    byte[] cifrar(byte[] claro) {
        exigir();
        try {
            byte[] nonce = new byte[12]; RNG.nextBytes(nonce);
            Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            c.init(Cipher.ENCRYPT_MODE, chave, new GCMParameterSpec(128, nonce));
            byte[] ct = c.doFinal(claro);
            byte[] out = new byte[12 + ct.length];
            System.arraycopy(nonce, 0, out, 0, 12); System.arraycopy(ct, 0, out, 12, ct.length);
            return out;
        } catch (java.security.GeneralSecurityException e) { throw new IllegalStateException("Falha ao cifrar"); }
    }

    byte[] decifrar(byte[] cifrado) {
        exigir();
        try {
            Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            c.init(Cipher.DECRYPT_MODE, chave, new GCMParameterSpec(128, cifrado, 0, 12));
            return c.doFinal(cifrado, 12, cifrado.length - 12);
        } catch (java.security.GeneralSecurityException | RuntimeException e) { throw new IllegalStateException("Falha ao decifrar (chave errada ou dado alterado)"); }
    }

    private void exigir() {
        if (chave == null) throw new IllegalStateException("ARARA_VAULT_KEY não configurada: defina no ambiente (openssl rand -base64 32)");
    }
}
