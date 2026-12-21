package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.sql.Timestamp;
import java.time.*;
import java.util.*;

/**
 * Agenda da coleta do Radar (marco 112), configurável pela plataforma: o administrador escolhe os horários, as fontes e
 * se o Lumi classifica. O serviço do host (`arara-radar`, worker-pesquisa/arara_pesquisa/radar/agendado.py) pergunta a
 * cada 5 minutos se é a vez; a API decide e entrega um lease de 3 h para não rodarem duas coletas juntas.
 */
@RestController
class RadarAgendaController {
    private static final List<String> ORDEM = List.of("shopee_feed", "shopee_api", "mercado_livre_api", "google_trends", "youtube", "amazon_br");
    static final List<String> FONTES = List.of("amazon_br", "shopee_feed", "shopee_api", "mercado_livre_api", "google_trends", "youtube");
    static final ZoneId SP = ZoneId.of("America/Sao_Paulo");
    static final Duration LEASE = Duration.ofHours(3);
    private final JdbcTemplate db;
    private final ObjectMapper json;

    record Agenda(@NotNull Boolean ativo, @NotNull @Size(min = 1, max = 6) List<@Pattern(regexp = "([01]\\d|2[0-3]):[0-5]\\d") String> horarios,
                  @NotNull @Size(min = 1, max = 6) List<@NotBlank String> fontes, @NotNull Boolean lumi) {}
    record Fim(@NotBlank @Pattern(regexp = "OK|PARCIAL|FALHOU|INTERROMPIDA") String status, @NotBlank @Size(max = 80) String dono, JsonNode resumo) {}
    record Vez(@NotBlank @Size(max = 80) String dono) {}
    record Progresso(@NotBlank @Size(max = 80) String dono, @NotNull JsonNode progresso) {}

    private final PomboComandos pombo;

    RadarAgendaController(JdbcTemplate db, ObjectMapper json, PomboComandos pombo) { this.db = db; this.json = json; this.pombo = pombo; }

    private static void admin(Principal p) { if (!p.isAdmin()) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Só administrador mexe na agenda do Radar"); }
    private static void servico(Principal p) { if (!p.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN); }

    @GetMapping("/api/v1/dashboard/admin/radar/agenda")
    Map<String, Object> ler(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        admin(who);
        return estado();
    }

    @PutMapping("/api/v1/dashboard/admin/radar/agenda")
    Map<String, Object> salvar(@Valid @RequestBody Agenda a, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        admin(who);
        for (String f : a.fontes()) if (!FONTES.contains(f)) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Fonte desconhecida: " + f);
        var horarios = new TreeSet<>(a.horarios());
        db.update("UPDATE radar_agenda SET ativo=?,horarios=?::text[],fontes=?::text[],lumi=?,atualizado_em=now(),atualizado_por=? WHERE id=1",
            a.ativo(), arr(horarios), arr(new LinkedHashSet<>(a.fontes())), a.lumi(), who.exigirUsuario());
        return estado();
    }

    @PostMapping("/api/v1/dashboard/admin/radar/rodar-agora")
    Map<String, Object> rodarAgora(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        admin(who);
        db.update("UPDATE radar_agenda SET pedir_agora=true,atualizado_em=now() WHERE id=1");
        return estado();
    }

    /** O serviço pergunta se é a vez; se for, pega o lease e recebe as fontes. */
    @PostMapping("/api/v1/radar/agenda/vez") @Transactional
    Map<String, Object> vez(@Valid @RequestBody Vez v, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        servico(who);
        var a = db.queryForMap("SELECT * FROM radar_agenda WHERE id=1 FOR UPDATE");
        Instant agora = Instant.now();
        Timestamp rodando = (Timestamp) a.get("rodando_desde");
        if (rodando != null && rodando.toInstant().plus(LEASE).isAfter(agora)) return Map.of("rodar", false, "motivo", "outra coleta em andamento");
        boolean pedido = Boolean.TRUE.equals(a.get("pedir_agora"));
        if (!pedido && !Boolean.TRUE.equals(a.get("ativo"))) return Map.of("rodar", false, "motivo", "agenda desligada");
        Timestamp ultima = (Timestamp) a.get("ultima_inicio");
        if (!pedido && !ehAVez(horarios(a), ultima == null ? null : ultima.toInstant(), agora)) return Map.of("rodar", false, "motivo", "fora do horário");
        if (rodando != null)   // lease vencido: a coleta anterior morreu no meio
            db.update("UPDATE radar_agenda SET ultima_status='INTERROMPIDA',ultima_fim=now() WHERE id=1");
        db.update("UPDATE radar_agenda SET rodando_desde=now(),dono=?,pedir_agora=false,ultima_inicio=now(),progresso=NULL WHERE id=1", v.dono());
        return Map.of("rodar", true, "fontes", lista(a.get("fontes")), "lumi", a.get("lumi"), "pedido", pedido);
    }

    @PostMapping("/api/v1/radar/agenda/fim")
    Map<String, Object> fim(@Valid @RequestBody Fim f, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        servico(who);
        String resumo = f.resumo() == null ? null : json.writeValueAsString(f.resumo());
        if (resumo != null && resumo.length() > 8000) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Resumo grande demais");
        if (db.update("UPDATE radar_agenda SET rodando_desde=NULL,dono=NULL,progresso=NULL,ultima_fim=now(),ultima_status=?,ultima_resumo=?::jsonb WHERE id=1 AND dono=?",
                f.status(), resumo, f.dono()) == 0)
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Esta coleta não tem o lease (venceu ou é de outro)");
        if ("OK".equals(f.status()) || "PARCIAL".equals(f.status())) {
            // o aviso é só informativo: se falhar, a coleta continua encerrada
            try { pombo.avisarColeta(); }
            catch (Exception e) { org.slf4j.LoggerFactory.getLogger(getClass()).warn("aviso de fim da coleta não enviado: {}", e.getClass().getSimpleName()); }
        }
        return Map.of("ok", true);
    }

    /** Etapa em andamento, informada pelo serviço do host a cada passo: {etapa, indice, total, passos:{rotulo:{status,s}}}. */
    @PostMapping("/api/v1/radar/agenda/progresso")
    Map<String, Object> progresso(@Valid @RequestBody Progresso p, @RequestAttribute(Principal.ATRIBUTO) Principal who) throws Exception {
        servico(who);
        String txt = json.writeValueAsString(p.progresso());
        if (txt.length() > 8000) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Progresso grande demais");
        if (db.update("UPDATE radar_agenda SET progresso=?::jsonb WHERE id=1 AND dono=? AND rodando_desde IS NOT NULL", txt, p.dono()) == 0)
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Esta coleta não tem o lease (venceu ou é de outro)");
        return Map.of("ok", true);
    }

    /** Algum horário de hoje (São Paulo) já passou e a última coleta começou antes dele. */
    static boolean ehAVez(List<String> horarios, Instant ultima, Instant agora) {
        LocalDate hoje = agora.atZone(SP).toLocalDate();
        Instant alvo = null;
        for (String h : horarios) {
            Instant t = hoje.atTime(LocalTime.parse(h)).atZone(SP).toInstant();
            if (!t.isAfter(agora) && (alvo == null || t.isAfter(alvo))) alvo = t;
        }
        if (alvo == null) return false;
        return ultima == null || ultima.isBefore(alvo);
    }

    private Map<String, Object> estado() {
        var a = db.queryForMap("SELECT * FROM radar_agenda WHERE id=1");
        var r = new LinkedHashMap<String, Object>();
        r.put("ativo", a.get("ativo"));
        r.put("horarios", horarios(a));
        // na ordem em que o serviço roda (rápidas primeiro, Amazon por último), para a lista de etapas do painel
        r.put("fontes", lista(a.get("fontes")).stream().sorted(java.util.Comparator.comparingInt(ORDEM::indexOf)).toList());
        r.put("fontesDisponiveis", FONTES);
        r.put("lumi", a.get("lumi"));
        r.put("pedirAgora", a.get("pedir_agora"));
        r.put("rodandoDesde", a.get("rodando_desde"));
        r.put("ultimaInicio", a.get("ultima_inicio"));
        r.put("ultimaFim", a.get("ultima_fim"));
        r.put("ultimaStatus", a.get("ultima_status"));
        try { r.put("ultimaResumo", a.get("ultima_resumo") == null ? null : json.readTree(a.get("ultima_resumo").toString())); }
        catch (Exception e) { r.put("ultimaResumo", null); }
        r.put("proxima", proxima(horarios(a), Instant.now()));
        // Durante a coleta: etapa atual e quantos produtos já foram gravados ou atualizados desde o início, por loja.
        Object desde = a.get("rodando_desde");
        if (desde != null) {
            try { r.put("progresso", a.get("progresso") == null ? null : json.readTree(a.get("progresso").toString())); }
            catch (Exception e) { r.put("progresso", null); }
            var porLoja = new LinkedHashMap<String, Object>();
            for (var x : db.queryForList("SELECT marketplace,count(*) AS n FROM radar_product WHERE ultimo_visto>=? GROUP BY 1 ORDER BY 1", desde))
                porLoja.put((String) x.get("marketplace"), x.get("n"));
            r.put("atualizadosPorLoja", porLoja);
        } else { r.put("progresso", null); r.put("atualizadosPorLoja", Map.of()); }
        return r;
    }

    static String proxima(List<String> horarios, Instant agora) {
        ZonedDateTime z = agora.atZone(SP);
        for (int d = 0; d < 2; d++) {
            LocalDate dia = z.toLocalDate().plusDays(d);
            var candidatos = new TreeSet<Instant>();
            for (String h : horarios) { Instant t = dia.atTime(LocalTime.parse(h)).atZone(SP).toInstant(); if (t.isAfter(agora)) candidatos.add(t); }
            if (!candidatos.isEmpty()) return candidatos.first().toString();
        }
        return null;
    }

    private static List<String> horarios(Map<String, Object> a) { return lista(a.get("horarios")); }

    @SuppressWarnings("unchecked")
    private static List<String> lista(Object o) {
        try {
            if (o instanceof java.sql.Array arr) return new ArrayList<>(Arrays.asList((String[]) arr.getArray()));
        } catch (java.sql.SQLException e) { throw new IllegalStateException(e); }
        return o == null ? List.of() : (List<String>) o;
    }

    private static String arr(Collection<String> xs) {
        return "{" + String.join(",", xs.stream().map(x -> "\"" + x.replace("\"", "") + "\"").toList()) + "}";
    }
}
