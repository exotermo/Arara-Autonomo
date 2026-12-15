package br.com.arara.api;

import org.springframework.security.crypto.argon2.Argon2PasswordEncoder;
import java.util.Set;

/**
 * Senhas com Argon2id (OWASP: m=19 MiB, t=2, p=1). Cada hash leva um sal aleatório de 16 bytes próprio, embutido no
 * texto `$argon2id$v=19$m=19456,t=2,p=1$<sal>$<hash>`: duas senhas iguais nunca geram o mesmo hash.
 */
final class Senhas {
    private static final Argon2PasswordEncoder ARGON = new Argon2PasswordEncoder(16, 32, 1, 19456, 2);
    /** Hash de uma senha qualquer, para gastar o mesmo tempo quando o e-mail não existe (sem revelar contas). */
    static final String FALSO = ARGON.encode("senha-falsa-so-para-igualar-o-tempo");
    private static final Set<String> COMUNS = Set.of("123456789012", "senha1234567", "password1234", "qwertyuiop12",
        "administrador", "1234567890123", "arara1234567", "abcdefghijkl", "111111111111", "000000000000");

    private Senhas() {}

    static String hash(String senha) { return ARGON.encode(senha); }

    static boolean confere(String senha, String hash) {
        try { return ARGON.matches(senha, hash); } catch (RuntimeException e) { return false; }
    }

    /** Mensagem de erro para o usuário, ou null se a senha serve. */
    static String problema(String senha, String email) {
        if (senha == null || senha.length() < 12) return "A senha precisa ter pelo menos 12 caracteres.";
        if (senha.length() > 128) return "A senha pode ter no máximo 128 caracteres.";
        if (senha.chars().distinct().count() < 5) return "Use caracteres mais variados.";
        String baixa = senha.toLowerCase();
        if (COMUNS.contains(baixa)) return "Essa senha é muito comum.";
        if (email != null && !email.isBlank()) {
            String local = email.toLowerCase().split("@")[0];
            if (local.length() >= 4 && baixa.contains(local)) return "A senha não pode conter o seu e-mail.";
        }
        return null;
    }
}
