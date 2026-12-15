package br.com.arara.api;

import org.junit.jupiter.api.Test;
import java.util.UUID;
import static org.junit.jupiter.api.Assertions.*;

class ApiKeysTest {
    @Test void limitePorChaveBloqueiaDepoisDeSessentaNaJanela() {
        var k = new ApiKeys(null); UUID a = UUID.randomUUID(), b = UUID.randomUUID();
        for (int i = 0; i < ApiKeys.LIMITE_POR_MINUTO; i++) assertTrue(k.dentroDoLimite(a), "pedido " + i);
        assertFalse(k.dentroDoLimite(a));
        assertTrue(k.dentroDoLimite(b), "outra chave tem a sua própria janela");
    }

    @Test void hashNaoGuardaAChaveEEEstavel() {
        String chave = "ak_AbCd1234_" + "x".repeat(43);
        assertEquals(64, ApiKeys.hash(chave).length());
        assertNotEquals(chave, ApiKeys.hash(chave));
        assertEquals(ApiKeys.hash(chave), ApiKeys.hash(chave));
    }

    @Test void principalDeChaveNuncaEAdmin() {
        var sessaoAdmin = new Principal(Principal.Tipo.USER, UUID.randomUUID(), "ADMIN", UUID.randomUUID());
        var chaveAdmin = new Principal(Principal.Tipo.USER, sessaoAdmin.userId(), "ADMIN", null, java.util.Set.of("projects:read"));
        assertTrue(sessaoAdmin.isAdmin());
        assertFalse(chaveAdmin.isAdmin());
        assertTrue(chaveAdmin.temEscopo("projects:read"));
        assertFalse(chaveAdmin.temEscopo("projects:write"));
        assertTrue(sessaoAdmin.temEscopo("qualquer"));
    }
}
