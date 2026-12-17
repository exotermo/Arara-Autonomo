package br.com.arara.api;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.math.BigDecimal;
import java.util.*;

/**
 * Teto de gasto com IA (marco 096). O gateway de cena pergunta antes de chamar o Claude: se o gasto de hoje (ou o do vídeo)
 * já passou do teto, ele não abre nova tentativa e o operador é avisado uma vez por dia. Usa o registro de uso que já existe
 * (usage_event, kind CLAUDE). Zero desliga o teto. Só o token de serviço chama.
 */
@RestController
class IaTetoController {
    private final JdbcTemplate db;
    private final BigDecimal tetoDia, tetoVideo;

    IaTetoController(JdbcTemplate db, @Value("${ARARA_IA_TETO_DIA_USD:25}") BigDecimal tetoDia, @Value("${ARARA_IA_TETO_VIDEO_USD:12}") BigDecimal tetoVideo) {
        this.db = db; this.tetoDia = tetoDia; this.tetoVideo = tetoVideo;
    }

    record Resposta(boolean liberado, String motivo, BigDecimal hojeUsd, BigDecimal tetoDiaUsd, BigDecimal videoUsd, BigDecimal tetoVideoUsd) {}

    @GetMapping("/api/v1/ia/gasto")
    Map<String, Object> gasto(@RequestParam(required = false) UUID pacote, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        BigDecimal hoje = db.queryForObject("SELECT COALESCE(sum(custo_usd),0) FROM usage_event WHERE kind='CLAUDE' AND at>=(date_trunc('day', now() AT TIME ZONE 'America/Sao_Paulo') AT TIME ZONE 'America/Sao_Paulo')", BigDecimal.class);
        BigDecimal video = pacote == null ? BigDecimal.ZERO
            : db.queryForObject("SELECT COALESCE(sum(e.custo_usd),0) FROM usage_event e JOIN production_package k ON k.project_id=e.project_id WHERE e.kind='CLAUDE' AND k.id=?", BigDecimal.class, pacote);
        String motivo = null;
        if (tetoDia.signum() > 0 && hoje.compareTo(tetoDia) >= 0) motivo = "DIA";
        else if (tetoVideo.signum() > 0 && pacote != null && video.compareTo(tetoVideo) >= 0) motivo = "VIDEO";
        var r = new LinkedHashMap<String, Object>();
        r.put("liberado", motivo == null); r.put("motivo", motivo);
        r.put("hojeUsd", hoje); r.put("tetoDiaUsd", tetoDia); r.put("videoUsd", video); r.put("tetoVideoUsd", tetoVideo);
        return r;
    }

    /** Avisa o operador no WhatsApp, uma vez por dia e por motivo, que a IA parou no teto. */
    @PostMapping("/api/v1/ia/teto-atingido")
    Map<String, Object> avisar(@RequestParam(required = false) UUID pacote, @RequestParam String motivo, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        if (!motivo.equals("DIA") && !motivo.equals("VIDEO")) throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        UUID projeto = pacote == null ? null : db.queryForList("SELECT project_id FROM production_package WHERE id=?", UUID.class, pacote).stream().findFirst().orElse(null);
        String texto = motivo.equals("DIA")
            ? "⚠️ Arara: o teto de gasto com IA de hoje (US$ " + tetoDia.toPlainString() + ") foi atingido. Nenhuma cena nova será escrita pelo Claude até amanhã. Para liberar antes, aumente ARARA_IA_TETO_DIA_USD."
            : "⚠️ Arara: este vídeo já gastou o teto de IA por vídeo (US$ " + tetoVideo.toPlainString() + "). O Claude não abre nova tentativa nele. Para liberar, aumente ARARA_IA_TETO_VIDEO_USD.";
        String chave = "teto-ia:" + motivo + ":" + java.time.LocalDate.now(java.time.ZoneId.of("America/Sao_Paulo")) + (motivo.equals("VIDEO") ? ":" + pacote : "");
        int n = db.update("INSERT INTO job(id,kind,dedupe_key,payload) VALUES(?,'NOTIFY_ALERT',?,jsonb_build_object('project_id',?::text,'text',?::text)) ON CONFLICT (dedupe_key) DO NOTHING",
            UUID.randomUUID(), chave, projeto == null ? null : projeto.toString(), texto);
        return Map.of("avisado", n == 1);
    }
}
