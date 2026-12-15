package br.com.arara.api;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Limpeza do Radar a cada 30 horas: tira o que ficou velho e mantém o novo. Um produto revisto numa coleta renova o
 * `ultimo_visto` e nunca é apagado por idade; o que o operador aprovou ou virou vídeo fica para sempre.
 */
@Component
class RadarLimpeza {
    private static final Logger log = LoggerFactory.getLogger(RadarLimpeza.class);
    static final int MIN_DIAS = 7;
    private final JdbcTemplate db;
    private final int dias;

    RadarLimpeza(JdbcTemplate db, @Value("${ARARA_RADAR_RETENCAO_DIAS:30}") int dias) { this.db = db; this.dias = Math.max(MIN_DIAS, dias); }

    @Scheduled(initialDelayString = "${ARARA_RADAR_LIMPEZA_INICIO_MS:600000}", fixedDelayString = "${ARARA_RADAR_LIMPEZA_MS:108000000}")
    void agendada() {
        try { log.info("Limpeza do Radar: {}", limpar(dias)); } catch (RuntimeException e) { log.warn("Limpeza do Radar falhou: {}", e.getClass().getSimpleName()); }
    }

    /** Ordem: sinais velhos, produtos sem aprovação não revistos, coletas velhas (menos a última de cada fonte), nichos sugeridos desligados que a sugestão não renova há mais que a retenção. */
    Map<String, Object> limpar(int dias) {
        if (dias < MIN_DIAS) throw new IllegalArgumentException("mínimo de " + MIN_DIAS + " dias");
        String corte = dias + " days";
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("dias", dias);
        r.put("sinais", db.update("DELETE FROM radar_signal WHERE coletado_em < now() - ?::interval", corte));
        r.put("produtos", db.update("""
            DELETE FROM radar_product p WHERE p.ultimo_visto < now() - ?::interval AND p.status IN ('NOVO','DESCARTADO') AND p.projeto_id IS NULL
              AND NOT EXISTS (SELECT 1 FROM radar_decision d WHERE d.product_id=p.id AND d.status IN ('APROVADO','VIROU_VIDEO'))""", corte));
        r.put("coletas", db.update("""
            DELETE FROM radar_run r WHERE r.iniciado_em < now() - ?::interval AND r.status <> 'RODANDO'
              AND r.id <> (SELECT x.id FROM radar_run x WHERE x.fonte=r.fonte ORDER BY x.iniciado_em DESC LIMIT 1)""", corte));
        r.put("nichosSugeridos", db.update("""
            DELETE FROM radar_niche n WHERE n.origem='SUGERIDO' AND NOT n.ativo AND n.updated_at < now() - ?::interval
              AND NOT EXISTS (SELECT 1 FROM radar_product p WHERE p.nicho_id=n.id OR p.subnicho_id=n.id) AND NOT EXISTS (SELECT 1 FROM radar_run u WHERE u.nicho_id=n.id)
              AND NOT EXISTS (SELECT 1 FROM radar_follow f WHERE f.niche_id=n.id)""", corte));
        return r;
    }
}
