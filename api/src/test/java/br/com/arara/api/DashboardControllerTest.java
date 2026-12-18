package br.com.arara.api;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class DashboardControllerTest {
    static DashboardController.Brief brief(String apelido,String ideia) {
        return new DashboardController.Brief("Fita de velcro","prender os cabos atrás da TV da sala",ideia,apelido,
            "caotico","9:16",30,"padrao",null,null);
    }
    @Test void topicJoinsProductAndIdeaWithinLimit() {
        assertEquals("Fita de velcro — os cabos fazem greve",DashboardController.topic(brief(null,"os cabos fazem greve")));
        assertEquals(500,DashboardController.topic(brief(null,"x".repeat(600))).length());
    }
    @Test void briefingCarriesUseIdeaToneAndOptionalNickname() {
        String b=DashboardController.briefing(brief(" Zé dos Fios ","os cabos fazem greve"));
        assertTrue(b.startsWith("Uso real: prender os cabos atrás da TV da sala. Ideia: os cabos fazem greve. Tom: caotico."),b);
        assertTrue(b.endsWith("Apelido sugerido: Zé dos Fios."),b);
        assertFalse(DashboardController.briefing(brief("  ","os cabos fazem greve")).contains("Apelido"));
        assertTrue(DashboardController.briefing(brief("Zé","y".repeat(300))).length()<=600);
    }
}
