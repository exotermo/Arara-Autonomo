package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;

class ProductionControllerTest {
    @Test void restrictsExperimentPaths() {
        assertTrue(ProductionController.experimentPath("experimentos/cena/cena.py"));
        for (String path : new String[]{"/tmp/test.py","experimentos/../fora.py","experimentos/a//b.py","experimentos/./b.py"})
            assertFalse(ProductionController.experimentPath(path),path);
    }
    @Test void requiresSourceForEachProductClaim() {
        var body=new ObjectMapper().createObjectNode();
        body.putObject("roteiro").put("texto_narracao","Texto aprovado");
        var claim=body.putObject("produto").putArray("afirmacoes").addObject();
        assertThrows(ResponseStatusException.class,()->ProductionController.validateContent(body));
        claim.putArray("fontes").add("Fonte conferida");
        assertDoesNotThrow(()->ProductionController.validateContent(body));
    }
    @Test void progressKeySeparatesVersionStageAndBand() {
        var id=java.util.UUID.fromString("354fd9ef-400d-4659-8724-330f694b09cd");
        assertEquals("progresso:354fd9ef-400d-4659-8724-330f694b09cd:11:render:2",ProductionController.progressKey(id,11,"render",2));
        assertNotEquals(ProductionController.progressKey(id,11,"render",2),ProductionController.progressKey(id,12,"render",2));
        assertTrue(ProductionController.PROGRESS_LIMIT>=8 && ProductionController.PROGRESS_LIMIT<=15);
    }
}
