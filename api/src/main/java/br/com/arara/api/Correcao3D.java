package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.jdbc.core.JdbcTemplate;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;

/**
 * Rodada de correção no 3D (marco 103). O pedido vira uma aprovação CORRECAO_3D no WhatsApp com o custo estimado; aprovada,
 * nasce a versão seguinte do pacote (mesmo roteiro e mesma pasta de cena, com os pedidos em "correcao") que volta ao
 * gateway de cena; a prévia nova chega depois como aprovação VIDEO normal. Rejeitada ou vencida, a rodada é devolvida.
 */
final class Correcao3D {
    private Correcao3D() {}
    static final String SEM_DADO_USD = "3.60", SEM_DADO_MIN = "20";

    /** Custo estimado a partir do que este vídeo já gastou (Claude e GPU); sem medição, a média da plataforma ou o padrão. */
    static Map<String, Object> estimar(JdbcTemplate db, UUID pacote, BigDecimal tetoVideo) {
        BigDecimal cena = db.queryForObject("SELECT COALESCE(sum(custo_usd),0) FROM usage_event WHERE kind='CLAUDE' AND package_id=?", BigDecimal.class, pacote);
        BigDecimal media = db.queryForObject("SELECT COALESCE(sum(custo_usd)/NULLIF(count(DISTINCT package_id),0),0) FROM usage_event WHERE kind='CLAUDE'", BigDecimal.class);
        BigDecimal ref = cena.signum() > 0 ? cena : media.signum() > 0 ? media : new BigDecimal(SEM_DADO_USD);
        // Corrigir pede ler a cena, mudar a animação e testar de novo: custa mais que escrever do preset. Faixa: 1× a 3× a referência.
        BigDecimal min = ref.max(new BigDecimal("0.50")).setScale(2, RoundingMode.HALF_UP);
        BigDecimal max = ref.multiply(BigDecimal.valueOf(3)).max(new BigDecimal("1.50")).setScale(2, RoundingMode.HALF_UP);
        var gpu = db.queryForList("SELECT quantidade, custo_usd FROM usage_event WHERE kind='GPU' AND package_id=? ORDER BY at DESC LIMIT 1", pacote);
        BigDecimal mediaGpu = db.queryForObject("SELECT COALESCE(avg(quantidade),0) FROM usage_event WHERE kind='GPU' AND unidade='segundos'", BigDecimal.class);
        BigDecimal seg = !gpu.isEmpty() ? (BigDecimal) gpu.getFirst().get("quantidade") : mediaGpu.signum() > 0 ? mediaGpu : new BigDecimal(SEM_DADO_MIN).multiply(BigDecimal.valueOf(60));
        BigDecimal gpuUsd = gpu.isEmpty() ? BigDecimal.ZERO : (BigDecimal) gpu.getFirst().get("custo_usd");
        BigDecimal gasto = db.queryForObject("SELECT COALESCE(sum(e.custo_usd),0) FROM usage_event e JOIN production_package k ON k.project_id=e.project_id WHERE e.kind='CLAUDE' AND k.id=?", BigDecimal.class, pacote);
        var out = new LinkedHashMap<String, Object>();
        out.put("iaMinUsd", min); out.put("iaMaxUsd", max); out.put("cenaAtualUsd", cena.setScale(2, RoundingMode.HALF_UP));
        out.put("renderMin", seg.divide(BigDecimal.valueOf(60), 0, RoundingMode.UP)); out.put("renderUsd", gpuUsd.setScale(2, RoundingMode.HALF_UP));
        out.put("gastoVideoUsd", gasto.setScale(2, RoundingMode.HALF_UP)); out.put("tetoVideoUsd", tetoVideo);
        out.put("medido", cena.signum() > 0);
        return out;
    }

    static String usd(Object v) { return "US$ " + new BigDecimal(String.valueOf(v)).setScale(2, RoundingMode.HALF_UP).toPlainString().replace('.', ','); }

    /** Texto do pedido de aprovação (o rodapé APROVAR/REJEITAR e o prazo vêm do worker de notificação). */
    static String texto(ObjectMapper json, Map<String, Object> c) throws Exception {
        var custo = json.readTree(String.valueOf(c.get("custo")));
        var pedidos = json.readTree(String.valueOf(c.get("pedidos")));
        var s = new StringBuilder("🎬 Arara: aprovar correção no 3D?\nVídeo: \"").append(c.get("titulo")).append("\" (versão ").append(c.get("versao"))
            .append(")\nRodada ").append(c.get("rodada")).append(" de ").append(EditorController.MAX_RODADAS).append(". Pedidos:");
        for (var p : pedidos) {
            int ms = p.path("tMs").asInt();
            s.append(String.format("\n• %d:%02d  %s", ms / 60000, ms / 1000 % 60, p.path("texto").asText()));
        }
        s.append("\n\nCusto estimado para refazer:")
         .append("\n• IA (Claude reescreve a cena): ").append(usd(custo.path("iaMinUsd").asText())).append(" a ").append(usd(custo.path("iaMaxUsd").asText()))
         .append(custo.path("medido").asBoolean() ? " (a cena atual custou " + usd(custo.path("cenaAtualUsd").asText()) + ")" : " (sem medição deste vídeo; estimativa da plataforma)")
         .append("\n• Render: cerca de ").append(custo.path("renderMin").asText()).append(" min de GPU")
         .append(new BigDecimal(custo.path("renderUsd").asText()).signum() > 0 ? " (" + usd(custo.path("renderUsd").asText()) + ")" : " (máquina local, sem custo direto)");
        if (new BigDecimal(custo.path("tetoVideoUsd").asText()).signum() > 0)
            s.append("\n• Teto de IA deste vídeo: ").append(usd(custo.path("tetoVideoUsd").asText())).append(", já gastos ").append(usd(custo.path("gastoVideoUsd").asText()));
        s.append("\n\nSe aprovar: nasce a versão ").append(((Number) c.get("versao")).intValue() + 1)
         .append(", a cena é refeita e a prévia nova chega aqui para aprovar. A prévia atual deixa de valer.")
         .append("\nSe rejeitar: nada é gasto e a rodada volta para você.");
        return s.toString();
    }

    /** Correções aguardando cuja aprovação venceu (ou deixou de valer) voltam para o usuário. */
    static void devolverVencidas(JdbcTemplate db, UUID projeto) {
        for (var c : db.queryForList("""
            SELECT c.id, a.id AS approval FROM edit_correcao c JOIN approval_request a ON a.id=c.approval_id
            WHERE c.project_id=? AND c.estado='AGUARDANDO_APROVACAO' AND (a.status<>'PENDING' OR a.expires_at<=clock_timestamp())""", projeto)) {
            // O vencimento agendado (ApprovalExpiry) pode ainda não ter passado: marca aqui para liberar o próximo pedido.
            db.update("UPDATE approval_request SET status='EXPIRED' WHERE id=? AND status='PENDING'", c.get("approval"));
            devolver(db, (UUID) c.get("id"));
        }
    }

    private static void devolver(JdbcTemplate db, UUID correcao) {
        var c = db.queryForMap("SELECT package_id, rodada, project_id, creditos_debitados, entitlement_id FROM edit_correcao WHERE id=?", correcao);
        if (db.update("UPDATE edit_correcao SET estado='REJEITADA', decidida_em=now() WHERE id=? AND estado='AGUARDANDO_APROVACAO'", correcao) == 1
            && c.get("entitlement_id") != null)   // a rodada paga não aconteceu: o crédito volta
            db.update("UPDATE entitlement SET creditos_restantes=creditos_restantes+? WHERE id=? AND expira_em>now()", c.get("creditos_debitados"), c.get("entitlement_id"));
        db.update("UPDATE edit_marker SET estado='ABERTO', rodada=NULL WHERE package_id=? AND rodada=? AND estado='ENVIADO'", c.get("package_id"), c.get("rodada"));
    }

    /** Decisão do WhatsApp (a aprovação já foi marcada pelo webhook, na mesma transação). */
    static void decidir(JdbcTemplate db, ObjectMapper json, UUID approval, boolean aprovado, UUID projeto) throws Exception {
        var rows = db.queryForList("SELECT id, package_id, rodada, pedidos::text AS pedidos FROM edit_correcao WHERE approval_id=? AND estado='AGUARDANDO_APROVACAO' FOR UPDATE", approval);
        if (rows.isEmpty()) return;
        var c = rows.getFirst(); UUID correcao = (UUID) c.get("id");
        if (!aprovado) {
            devolver(db, correcao);
            db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'EDIT_CORRECTION_REJECTED')", projeto);
            return;
        }
        var p = db.queryForMap("SELECT version FROM content_project WHERE id=? FOR UPDATE", projeto);
        int versao = (Integer) p.get("version");
        var antigo = db.queryForMap("SELECT id, version, package::text AS package FROM production_package WHERE id=?", c.get("package_id"));
        if (!Integer.valueOf(versao).equals(antigo.get("version"))) { devolver(db, correcao); return; }
        UUID novo = UUID.randomUUID();
        ObjectNode pk = (ObjectNode) json.readTree((String) antigo.get("package"));
        pk.put("id", novo.toString()); pk.put("versao", versao + 1);
        ObjectNode cor = pk.putObject("correcao");
        cor.put("rodada", ((Number) c.get("rodada")).intValue()); cor.put("de_versao", versao);
        cor.set("pedidos", json.readTree((String) c.get("pedidos")));
        var motivo = new StringBuilder("CORRECAO_3D rodada " + c.get("rodada") + " pedida pelo usuário no editor (mude só isso, mantenha narração, tempos e cenário):");
        for (var x : json.readTree((String) c.get("pedidos")))
            motivo.append(String.format("\n- em %.1f s: %s", x.path("tMs").asInt() / 1000.0, x.path("texto").asText()));
        String m = motivo.length() > 2000 ? motivo.substring(0, 2000) : motivo.toString();
        db.update("INSERT INTO production_package(id,project_id,version,approval_id,package,scene_status,scene_last_error) VALUES(?,?,?,?,?::jsonb,'NEEDS_SCENE',?)",
            novo, projeto, versao + 1, approval, json.writeValueAsString(pk), m);
        // A prévia da versão anterior deixa de valer: a aprovação de vídeo pendente é encerrada.
        int encerradas = db.update("UPDATE approval_request SET status='REJECTED', decided_at=now() WHERE project_id=? AND project_version=? AND kind='VIDEO' AND status='PENDING'", projeto, versao);
        db.update("UPDATE content_project SET version=?, status='SCRIPT_APPROVED', updated_at=now() WHERE id=?", versao + 1, projeto);
        // A edição feita na timeline continua valendo na versão nova (mesma narração e duração).
        db.update("INSERT INTO edit_decision(package_id,edl,edl_hash,updated_by) SELECT ?,edl,edl_hash,updated_by FROM edit_decision WHERE package_id=?", novo, antigo.get("id"));
        db.update("UPDATE edit_correcao SET estado='APROVADA', novo_package_id=?, decidida_em=now() WHERE id=?", novo, correcao);
        if (encerradas > 0) db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'VIDEO_SUPERSEDED_BY_CORRECTION')", projeto);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'EDIT_CORRECTION_APPROVED')", projeto);
    }

    /** Rodadas do projeto (todas as versões), com o estado para o painel. */
    static List<Map<String, Object>> listar(JdbcTemplate db, UUID projeto) {
        return db.queryForList("""
            SELECT c.id, c.rodada, c.estado, c.pedidos::text AS pedidos, c.custo_estimado::text AS custo, c.created_at AS "criadaEm", c.decidida_em AS "decididaEm",
                   a.expires_at AS "venceEm", n.version AS "novaVersao", n.state AS "pacoteEstado", n.scene_status AS "cenaEstado",
                   (SELECT x.status FROM approval_request x WHERE x.project_id=n.project_id AND x.project_version=n.version AND x.kind='VIDEO' ORDER BY x.created_at DESC LIMIT 1) AS "videoAprovacao"
            FROM edit_correcao c LEFT JOIN approval_request a ON a.id=c.approval_id LEFT JOIN production_package n ON n.id=c.novo_package_id
            WHERE c.project_id=? ORDER BY c.created_at""", projeto);
    }
}
