package br.com.arara.api;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.UUID;

/**
 * Relatório semanal de desempenho: no domingo, na hora do resumo do cliente (padrão 20h), uma mensagem com os números
 * dos últimos 7 dias por WhatsApp e e-mail, com o caminho para baixar o PDF no painel. Semana sem vídeo nem venda: não manda.
 * Segue o mesmo interruptor (ARARA_RESUMO_ATIVO) e as mesmas preferências do resumo do dia.
 */
@Component
class RelatorioSemanalWorker {
    private static final ZoneId SP = ZoneId.of("America/Sao_Paulo");
    private final JdbcTemplate db;
    private final DesempenhoController desempenho;
    private final ResumoDiarioWorker resumo;
    private final String painel;
    private final boolean ativo;

    RelatorioSemanalWorker(JdbcTemplate db, DesempenhoController desempenho, ResumoDiarioWorker resumo,
                           @Value("${ARARA_PUBLIC_URL:}") String painel, @Value("${ARARA_RESUMO_ATIVO:false}") boolean ativo) {
        this.db = db; this.desempenho = desempenho; this.resumo = resumo; this.painel = painel.replaceAll("/+$", ""); this.ativo = ativo;
    }

    @Scheduled(fixedDelayString = "${ARARA_RESUMO_POLL_MS:300000}", initialDelay = 120_000)
    void ciclo() { if (ativo) rodar(LocalDate.now(SP), LocalTime.now(SP).getHour()); }

    /** Devolve quantos relatórios saíram. Só roda no domingo. */
    int rodar(LocalDate hoje, int horaAgora) {
        if (hoje.getDayOfWeek() != DayOfWeek.SUNDAY) return 0;
        var clientes = db.queryForList("""
            SELECT u.id,u.email,u.nome,coalesce(a.resumo_whatsapp,true) AS wpp,coalesce(a.resumo_email,true) AS mail
            FROM app_user u LEFT JOIN preferencia_aviso a ON a.user_id=u.id
            WHERE u.disabled_at IS NULL AND coalesce(a.hora,20)<=? AND (coalesce(a.resumo_whatsapp,true) OR coalesce(a.resumo_email,true))
              AND NOT EXISTS (SELECT 1 FROM relatorio_semanal_enviado r WHERE r.user_id=u.id AND r.semana=?)
            LIMIT 50""", horaAgora, hoje);
        int n = 0;
        for (var c : clientes) if (enviar((UUID) c.get("id"), (String) c.get("email"), (String) c.get("nome"),
            Boolean.TRUE.equals(c.get("wpp")), Boolean.TRUE.equals(c.get("mail")), hoje)) n++;
        return n;
    }

    boolean enviar(UUID usuario, String email, String nome, boolean wpp, boolean mail, LocalDate hoje) {
        if (db.update("INSERT INTO relatorio_semanal_enviado(user_id,semana,canais) VALUES(?,?,'') ON CONFLICT DO NOTHING", usuario, hoje) != 1) return false;
        var d = desempenho.calcular(usuario, 7);
        @SuppressWarnings("unchecked") var t = (java.util.Map<String, Object>) d.get("totais");
        @SuppressWarnings("unchecked") var v = (java.util.Map<String, Object>) d.get("vendas");
        if (((Number) t.get("videos")).longValue() == 0 && ((Number) v.get("pedidos")).longValue() == 0) return false;
        String primeiro = nome == null || nome.isBlank() ? "" : " " + nome.strip().split("\\s+")[0];
        String texto = "Oi" + primeiro + "! Seu relatório da semana no Arara:\n\n" + DesempenhoController.resumoTexto(d, 7)
            + "\n\nO relatório completo em PDF fica no painel: Início → Desempenho → Baixar relatório." + (painel.isEmpty() ? "" : "\nPainel: " + painel)
            + "\n\nPara mudar a hora ou desligar os avisos: Integrações → Avisos.";
        var canais = resumo.entregar(email, wpp, mail, "Arara: seu relatório da semana", texto);
        db.update("UPDATE relatorio_semanal_enviado SET canais=? WHERE user_id=? AND semana=?", String.join(",", canais), usuario, hoje);
        return true;
    }
}
