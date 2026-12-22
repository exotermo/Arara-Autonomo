package br.com.arara.api;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Piloto de afiliado, assistido (marco 113). Para quem liga: todo dia, depois da busca do Radar, o sistema pega os melhores
 * achados do cliente (respeitando as preferências dele) e cria o rascunho do vídeo de cada um, já pedindo a aprovação do tema.
 * Nunca publica e nunca gasta crédito sozinho: o cliente aprova o tema, escolhe o preset e publica. Exige as frentes RADAR e VIDEO3D.
 * O envio automático fica desligado até ARARA_PILOTO_ATIVO=true.
 */
@RestController
class Piloto {
    private static final ZoneId SP = ZoneId.of("America/Sao_Paulo");
    private final int horaMinima; // a busca do Radar roda de madrugada
    private final JdbcTemplate db;
    private final Acesso acesso;
    private final PomboComandos comandos;
    private final boolean ligado;

    Piloto(JdbcTemplate db, Acesso acesso, PomboComandos comandos, @Value("${ARARA_PILOTO_ATIVO:false}") boolean ligado,
          @Value("${ARARA_PILOTO_HORA_MIN:6}") int horaMinima) {
        this.horaMinima = horaMinima; this.db = db; this.acesso = acesso; this.comandos = comandos; this.ligado = ligado;
    }

    record Config(boolean ativo, Integer videosPorDia) {}

    @GetMapping("/api/v1/dashboard/piloto")
    Map<String, Object> ler(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        acesso.exigirFrente(who, "RADAR");
        return ler(who.exigirUsuario());
    }

    Map<String, Object> ler(UUID user) {
        var r = db.queryForList("SELECT ativo,videos_por_dia AS \"videosPorDia\",ultimo_dia AS \"ultimoDia\" FROM piloto WHERE user_id=?", user);
        var m = new LinkedHashMap<String, Object>(r.isEmpty() ? Map.of("ativo", false, "videosPorDia", 1) : r.getFirst());
        m.put("disponivel", ligado);
        return m;
    }

    @PutMapping("/api/v1/dashboard/piloto")
    Map<String, Object> gravar(@RequestAttribute(Principal.ATRIBUTO) Principal who, @RequestBody Config in) {
        acesso.exigirFrente(who, "RADAR");
        acesso.exigirFrente(who, "VIDEO3D");
        int n = in.videosPorDia() == null ? 1 : in.videosPorDia();
        if (n < 1 || n > 3) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Escolha de 1 a 3 vídeos por dia");
        UUID user = who.exigirUsuario();
        db.update("""
            INSERT INTO piloto(user_id,ativo,videos_por_dia) VALUES(?,?,?)
            ON CONFLICT (user_id) DO UPDATE SET ativo=EXCLUDED.ativo,videos_por_dia=EXCLUDED.videos_por_dia,updated_at=now()""", user, in.ativo(), n);
        return ler(user);
    }

    @Scheduled(fixedDelayString = "${ARARA_PILOTO_POLL_MS:600000}", initialDelayString = "${ARARA_PILOTO_ATRASO_MS:90000}")
    void ciclo() { if (ligado) rodar(LocalDate.now(SP), LocalTime.now(SP).getHour()); }

    /** Contas com o piloto ligado que ainda não rodaram hoje. Devolve quantos vídeos foram preparados. */
    int rodar(LocalDate hoje, int hora) {
        if (hora < horaMinima) return 0;
        var contas = db.queryForList("""
            SELECT p.user_id,p.videos_por_dia,u.email FROM piloto p JOIN app_user u ON u.id=p.user_id
            WHERE p.ativo AND u.disabled_at IS NULL AND (p.ultimo_dia IS NULL OR p.ultimo_dia<?)
              AND 'RADAR'=ANY(SELECT unnest(u.frentes) UNION SELECT unnest(e.frentes) FROM entitlement e WHERE lower(e.email)=lower(u.email) AND e.expira_em>now())
              AND 'VIDEO3D'=ANY(SELECT unnest(u.frentes) UNION SELECT unnest(e.frentes) FROM entitlement e WHERE lower(e.email)=lower(u.email) AND e.expira_em>now())
            LIMIT 50""", hoje);
        int total = 0;
        for (var c : contas) total += preparar((UUID) c.get("user_id"), ((Number) c.get("videos_por_dia")).intValue(), (String) c.get("email"), hoje);
        return total;
    }

    int preparar(UUID user, int quantos, String email, LocalDate hoje) {
        // marca o dia antes: se algo falhar no meio, não repete e não cria vídeo em dobro
        if (db.update("UPDATE piloto SET ultimo_dia=?,updated_at=now() WHERE user_id=? AND (ultimo_dia IS NULL OR ultimo_dia<?)", hoje, user, hoje) != 1) return 0;
        var itens = db.queryForList("""
            SELECT p.id,p.nome FROM radar_product p LEFT JOIN radar_niche n ON n.id=p.nicho_id
            WHERE NOT EXISTS (SELECT 1 FROM radar_decision d WHERE d.user_id=? AND d.product_id=p.id)""" + RadarPreferenciaController.FILTRO + """
            ORDER BY p.score DESC NULLS LAST,p.ultimo_visto DESC LIMIT ?""", user, user, quantos);
        var nomes = new java.util.ArrayList<String>();
        for (var i : itens) {
            String nome = ((String) i.get("nome")).strip();
            if (comandos.criarVideo(user, (UUID) i.get("id"), nome) != null) nomes.add(nome.length() > 60 ? nome.substring(0, 59) + "…" : nome);
        }
        if (nomes.isEmpty()) return 0;
        var tel = db.queryForList("""
            SELECT telefone FROM purchase_order WHERE lower(email)=lower(?) AND telefone IS NOT NULL AND aceite_whatsapp_em IS NOT NULL
            ORDER BY created_at DESC LIMIT 1""", String.class, email);
        if (!tel.isEmpty()) {
            var lista = new StringBuilder();
            for (int k = 0; k < nomes.size(); k++) lista.append(k + 1).append(". ").append(nomes.get(k)).append('\n');
            String t = "*🤖 Piloto do Radar*\n\nPreparei " + nomes.size() + (nomes.size() == 1 ? " vídeo" : " vídeos") + " para hoje:\n\n" + lista
                + "\n✅ O tema de cada um espera a sua aprovação. Vou mandar uma mensagem por vídeo.\n🔒 Nada é publicado sem você e nenhum crédito foi gasto.";
            db.update("INSERT INTO email_outbox(canal,para,assunto,corpo) VALUES('WHATSAPP',?,?,?)", tel.getFirst(), "Arara: vídeos do Radar prontos para aprovar", t);
        }
        return nomes.size();
    }
}
