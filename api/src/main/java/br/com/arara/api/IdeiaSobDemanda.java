package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * Ideia de vídeo gerada na hora. Quem responde VIDEO n sobre um produto sem ideia deixa o projeto em rascunho com
 * brief.aguardaIdeia; o worker do host (fila "urgentes") grava a ideia e a aprovação do tema abre já com ela.
 * Se a ideia não vier em PRAZO_S (worker parado, foto ruim, Claude fora), a aprovação abre com a frase padrão.
 */
@Component
class IdeiaSobDemanda {
    static final String IDEIA_PADRAO = "O problema do dia a dia vai ficando caótico até o produto salvar a situação";
    static final int PRAZO_S = 240;
    private final JdbcTemplate db;
    private final ObjectMapper json;
    private final boolean ligado;

    IdeiaSobDemanda(JdbcTemplate db, ObjectMapper json, @Value("${ARARA_IDEIA_SOB_DEMANDA:true}") boolean ligado) {
        this.db = db; this.json = json; this.ligado = ligado;
    }

    /** Vale esperar: a geração está ligada na plataforma e o produto tem foto para o modelo olhar. */
    boolean vale(UUID produto) {
        if (!ligado) return false;
        var ativo = db.queryForList("SELECT ativo FROM radar_ideia_config WHERE id=1", Boolean.class);
        if (!ativo.isEmpty() && !ativo.getFirst()) return false;
        return !db.queryForList("SELECT 1 FROM radar_product WHERE id=? AND imagem_url IS NOT NULL", produto).isEmpty();
    }

    private static String cortar(String s, int n) { return s.length() <= n ? s : s.substring(0, n - 1).strip() + "…"; }

    /** Grava a ideia (ou a frase padrão, se vier nula) no projeto que esperava e abre a aprovação do tema. */
    void concluir(UUID projeto, String uso, String ideia) {
        try {
            var linha = db.queryForList("SELECT brief::text AS b FROM content_project WHERE id=? AND status='DRAFT' AND brief->>'aguardaIdeia'='true'", projeto);
            if (linha.isEmpty()) return;
            var b = (ObjectNode) json.readTree((String) linha.getFirst().get("b"));
            b.remove("aguardaIdeia");
            if (uso != null) b.put("uso", cortar(uso, 300));
            String i = ideia == null ? IDEIA_PADRAO : cortar(ideia, 300);
            b.put("ideia", i);
            db.update("UPDATE content_project SET topic=?,script_briefing=?,brief=?::jsonb WHERE id=? AND status='DRAFT'",
                cortar(b.path("produto").asText() + " — " + i, 500),
                cortar("Uso real: " + b.path("uso").asText() + ". Ideia: " + i + ". Tom: caotico.", 600),
                json.writeValueAsString(b), projeto);
            ProjectController.abrirAprovacaoTema(db, projeto);
        } catch (Exception e) { /* o próximo ciclo do prazo tenta de novo */ }
    }

    /** A ideia do produto chegou: libera todos os projetos que esperavam por ela. */
    void liberar(UUID produto, String uso, String ideia) {
        for (UUID p : db.queryForList("""
            SELECT c.id FROM radar_decision d JOIN content_project c ON c.id=d.projeto_id
            WHERE d.product_id=? AND c.status='DRAFT' AND c.brief->>'aguardaIdeia'='true'""", UUID.class, produto))
            concluir(p, uso, ideia);
    }

    @Scheduled(fixedDelayString = "${ARARA_IDEIA_PRAZO_POLL_MS:15000}", initialDelayString = "${ARARA_IDEIA_PRAZO_ATRASO_MS:60000}")
    void vencidos() {
        try {
            for (UUID p : db.queryForList("SELECT id FROM content_project WHERE status='DRAFT' AND brief->>'aguardaIdeia'='true' AND created_at<now()-make_interval(secs=>?)", UUID.class, (double) PRAZO_S))
                concluir(p, null, null);
        } catch (Exception e) { /* banco indisponível: tenta no próximo ciclo */ }
    }
}
