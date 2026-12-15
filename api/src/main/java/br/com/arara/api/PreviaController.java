package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Prévia gratuita para quem ainda não comprou: o visitante confirma o e-mail, ocupa uma das vagas do dia, o pedido entra na esteira
 * normal (o operador aprova o roteiro, como em qualquer vídeo) e volta como vídeo reduzido com marca d'água. Uma por e-mail.
 * O código enviado por e-mail é a única chave da página; nada daqui aparece sem ele.
 */
@RestController
@RequestMapping("/api/v1/public/previas")
class PreviaController {
    private final JdbcTemplate db;
    private final ObjectMapper json;
    private final Pagamentos pagamentos;
    private final Autenticacao auth;
    private final EmailWorker email;
    private final String urlPublica;

    PreviaController(JdbcTemplate db, ObjectMapper json, Pagamentos pagamentos, Autenticacao auth, EmailWorker email, @Value("${ARARA_PUBLIC_URL:}") String urlPublica) {
        this.db = db; this.json = json; this.pagamentos = pagamentos; this.auth = auth; this.email = email; this.urlPublica = urlPublica.replaceAll("/+$", "");
    }

    record PreviaIn(@NotBlank @Email @Size(max = 200) String email, @NotBlank @Size(min = 2, max = 120) String produto,
                    @NotBlank @Size(min = 10, max = 300) String uso, @AssertTrue(message = "Aceite os termos para continuar") Boolean aceiteTermos) {}

    @GetMapping("/estado")
    Map<String, Object> estado() { return Map.of("disponivel", email.ativo(), "vagasRestantes", pagamentos.vagasRestantes(), "vagasDia", pagamentos.vagasDia()); }

    /** Sempre a mesma resposta, exista o e-mail ou não: a rota não serve para descobrir quem já pediu. */
    @PostMapping @ResponseStatus(HttpStatus.ACCEPTED)
    Map<String, Object> pedir(@Valid @RequestBody PreviaIn in, HttpServletRequest req) {
        if (!auth.csrfOk(req)) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        if (!email.ativo()) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "A prévia gratuita ainda não está disponível");
        String ip = Autenticacao.ip(req), para = Autenticacao.normalizarEmail(in.email());
        if (db.queryForObject("SELECT count(*) FROM preview_request WHERE ip=? AND created_at>now()-interval '1 hour'", Integer.class, ip) >= 5)
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "Muitos pedidos seguidos. Tente de novo mais tarde");
        String token = Sessoes.novoToken();
        var antigo = db.queryForList("SELECT id,status,created_at<now()-interval '15 minutes' AS velho FROM preview_request WHERE lower(email)=?", para);
        UUID id;
        if (antigo.isEmpty()) {
            id = UUID.randomUUID();
            db.update("INSERT INTO preview_request(id,token_hash,email,produto,uso,ip,aceite_termos_em) VALUES(?,?,?,?,?,?,now())",
                id, Sessoes.sha256(token), para, in.produto().strip(), in.uso().strip(), ip);
        } else if ("AGUARDANDO_EMAIL".equals(antigo.getFirst().get("status")) && Boolean.TRUE.equals(antigo.getFirst().get("velho"))) {
            id = (UUID) antigo.getFirst().get("id");   // não chegou? reenvia com código novo (o anterior deixa de valer)
            db.update("UPDATE preview_request SET token_hash=?,produto=?,uso=?,created_at=now() WHERE id=?", Sessoes.sha256(token), in.produto().strip(), in.uso().strip(), id);
        } else return Map.of("ok", true);
        String link = (urlPublica.isEmpty() ? "" : urlPublica + "/") + "#/previa/" + token;
        db.update("INSERT INTO email_outbox(preview_id,para,assunto,corpo,link) VALUES(?,?,?,?,?)", id, para, "Confirme sua prévia gratuita no Arara",
            "Recebemos o seu pedido de prévia para \"" + in.produto().strip() + "\".\n\nConfirme pelo link abaixo (vale 24 horas). Ele também é a página onde a sua prévia aparece:\n\n" + link
            + "\n\nSe não foi você, ignore esta mensagem.", link);
        return Map.of("ok", true);
    }

    private Map<String, Object> carregar(String token) {
        var rows = db.queryForList("""
            SELECT id,status,produto,project_id,confirmado_em,confirmado_em>now()-interval '7 days' AS vigente,created_at>now()-interval '24 hours' AS recente
            FROM preview_request WHERE token_hash=?""", Sessoes.sha256(token));
        if (rows.isEmpty() || ("AGUARDANDO_EMAIL".equals(rows.getFirst().get("status")) && !Boolean.TRUE.equals(rows.getFirst().get("recente"))))
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return rows.getFirst();
    }

    /** O clique do botão (não o link do e-mail, que programas de segurança abrem sozinhos): confirma e ocupa a vaga do dia, se houver. */
    @PostMapping("/{token}/iniciar") @Transactional
    Map<String, Object> iniciar(@PathVariable @Size(min = 20, max = 100) String token, HttpServletRequest req) {
        if (!auth.csrfOk(req)) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        var r = carregar(token);
        UUID id = (UUID) r.get("id");
        db.queryForObject("SELECT pg_advisory_xact_lock(8301)", Object.class);   // o mesmo bloqueio das compras: ninguém passa do limite do dia
        var atual = db.queryForMap("SELECT status,email,produto,uso FROM preview_request WHERE id=? FOR UPDATE", id);
        String st = (String) atual.get("status");
        if (("AGUARDANDO_EMAIL".equals(st) || "ESGOTADO".equals(st)) && pagamentos.vagasOcupadas() < pagamentos.vagasDia()) {
            UUID projeto = UUID.randomUUID();
            String produto = (String) atual.get("produto"), uso = (String) atual.get("uso");
            var brief = json.createObjectNode();
            brief.put("produto", produto); brief.put("uso", uso); brief.put("ideia", "Prévia gratuita pedida por um visitante"); brief.put("tom", "caotico");
            brief.put("formato", "9:16"); brief.put("duracao", 30); brief.put("preset", "padrao");
            String topico = ("Prévia gratuita: " + produto), briefing = "Uso real: " + uso + ". Tom: caotico.";
            db.update("INSERT INTO content_project(id,topic,status,script_briefing,brief,origin) VALUES(?,?,'DRAFT',?,?::jsonb,'CLIENTE')",
                projeto, topico.length() > 500 ? topico.substring(0, 500) : topico, briefing.length() > 600 ? briefing.substring(0, 600) : briefing, brief.toString());
            db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,'PROJECT_CREATED')", projeto);
            db.update("UPDATE preview_request SET status='NA_FILA',project_id=?,dia_cota=" + Pagamentos.DIA + ",confirmado_em=COALESCE(confirmado_em,now()) WHERE id=?", projeto, id);
        } else if ("AGUARDANDO_EMAIL".equals(st)) {
            db.update("UPDATE preview_request SET status='ESGOTADO',confirmado_em=now() WHERE id=?", id);
        }
        return visao(token);
    }

    @GetMapping("/{token}")
    Map<String, Object> ver(@PathVariable @Size(min = 20, max = 100) String token) { return visao(token); }

    private Map<String, Object> visao(String token) {
        var r = carregar(token);
        UUID id = (UUID) r.get("id"), projeto = (UUID) r.get("project_id");
        String st = (String) r.get("status");
        boolean video = projeto != null && Boolean.TRUE.equals(r.get("vigente")) && temVideo(projeto);
        if ("NA_FILA".equals(st) && video) { db.update("UPDATE preview_request SET status='PRONTO' WHERE id=? AND status='NA_FILA'", id); st = "PRONTO"; }
        var v = new LinkedHashMap<String, Object>();
        v.put("status", st); v.put("produto", r.get("produto")); v.put("videoDisponivel", video);
        v.put("vagasRestantes", pagamentos.vagasRestantes()); v.put("vagasDia", pagamentos.vagasDia());
        if (r.get("confirmado_em") != null) v.put("expiraEm", db.queryForObject("SELECT confirmado_em+interval '7 days' FROM preview_request WHERE id=?", java.sql.Timestamp.class, id));
        if (projeto != null && !video) {
            var g = db.queryForList("""
                SELECT g.pct,g.texto FROM production_progress g JOIN production_package k ON k.id=g.package_id WHERE k.project_id=? ORDER BY g.updated_at DESC LIMIT 1""", projeto);
            if (!g.isEmpty()) { v.put("progressoPct", g.getFirst().get("pct")); v.put("progressoTexto", g.getFirst().get("texto")); }
        }
        return v;
    }

    private boolean temVideo(UUID projeto) {
        return Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM package_preview_marca m JOIN production_package k ON k.id=m.package_id WHERE k.project_id=?)", Boolean.class, projeto));
    }

    @GetMapping(value = "/{token}/video", produces = "video/mp4")
    ResponseEntity<byte[]> video(@PathVariable @Size(min = 20, max = 100) String token) {
        var r = carregar(token);
        if (r.get("project_id") == null || !Boolean.TRUE.equals(r.get("vigente"))) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var rows = db.queryForList("""
            SELECT m.content,m.sha256 FROM package_preview_marca m JOIN production_package k ON k.id=m.package_id WHERE k.project_id=? ORDER BY k.version DESC LIMIT 1""", r.get("project_id"));
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return ResponseEntity.ok().contentType(MediaType.parseMediaType("video/mp4")).header("X-Content-Type-Options", "nosniff")
            .header("Content-Disposition", "inline").cacheControl(CacheControl.maxAge(Duration.ofMinutes(10)).cachePrivate()).eTag("\"" + rows.getFirst().get("sha256") + "\"")
            .body((byte[]) rows.getFirst().get("content"));
    }
}
