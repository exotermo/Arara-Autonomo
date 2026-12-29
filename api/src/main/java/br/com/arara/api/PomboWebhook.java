package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.HexFormat;
import java.util.Locale;
import java.util.UUID;

@RestController
class PomboWebhook {
    private final JdbcTemplate db;
    private final PomboComandos comandos;
    private final ObjectMapper mapper;
    private final String secret, tenant, integration, channel, contact;
    PomboWebhook(JdbcTemplate db, PomboComandos comandos, ObjectMapper mapper,
                 @Value("${POMBO_WEBHOOK_SECRET:}") String secret,
                 @Value("${POMBO_TENANT_ID:}") String tenant,
                 @Value("${POMBO_INTEGRATION_ID:}") String integration,
                 @Value("${POMBO_CHANNEL_ID:}") String channel,
                 @Value("${POMBO_OPERATOR_CONTACT_ID:}") String contact) {
        this.db=db; this.comandos=comandos; this.mapper=mapper; this.secret=secret; this.tenant=tenant;
        this.integration=integration; this.channel=channel; this.contact=contact;
    }
    static boolean verify(String secret, String timestamp, String signature, byte[] body, long now) {
        if (secret == null || secret.isBlank() || timestamp == null || signature == null) return false;
        try {
            long sent = Long.parseLong(timestamp);
            if (sent < now - 300 || sent > now + 300) return false;
            Mac mac=Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8),"HmacSHA256"));
            mac.update((timestamp+".").getBytes(StandardCharsets.UTF_8));
            byte[] expected=mac.doFinal(body);
            if (!signature.startsWith("sha256=")) return false;
            return MessageDigest.isEqual(expected,HexFormat.of().parseHex(signature.substring(7)));
        } catch (Exception e) { return false; }
    }
    @PostMapping(value="/api/v1/pombo/webhook", consumes="application/json")
    @Transactional
    @ResponseStatus(HttpStatus.ACCEPTED)
    void receive(@RequestBody byte[] body, HttpServletRequest request) throws Exception {
        if (secret.isBlank() || tenant.isBlank() || integration.isBlank())
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"Webhook não configurado");
        String timestamp=request.getHeader("X-Webhook-Timestamp"), signature=request.getHeader("X-Signature"), delivery=request.getHeader("X-Webhook-Id");
        if (delivery == null || delivery.isBlank() || delivery.length()>200 || !verify(secret,timestamp,signature,body,Instant.now().getEpochSecond()))
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        JsonNode event=mapper.readTree(body);
        String eventId=event.path("eventId").asText();
        if (eventId.isBlank() || eventId.length()>200) throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        if (!tenant.equals(event.path("tenantId").asText()) || !integration.equals(event.path("integrationId").asText()))
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        if ("WEBHOOK_TEST".equals(event.path("eventType").asText())) {
            db.update("INSERT INTO pombo_inbox(webhook_id,event_id,result) VALUES(?,?,'TESTED') ON CONFLICT DO NOTHING",delivery,eventId);
            return;
        }
        if (channel.isBlank() || contact.isBlank())
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"Contato ou canal não configurado");
        if (!"MESSAGE_RECEIVED".equals(event.path("eventType").asText()) ||
            !channel.equals(event.path("channel").path("id").asText()) || !"WHATSAPP".equals(event.path("channel").path("type").asText()))
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        // Cliente que recebeu o comprovante e respondeu: contato liberado no Pombo, mas não é o operador. Nunca vira comando;
        // responde sem erro (registrado como ignorado) para o Pombo não repetir a entrega.
        if (!contact.equals(event.path("contact").path("id").asText())) {
            db.update("INSERT INTO pombo_inbox(webhook_id,event_id,result) VALUES(?,?,'IGNORED') ON CONFLICT DO NOTHING",delivery,eventId);
            return;
        }
        int inserted=db.update("INSERT INTO pombo_inbox(webhook_id,event_id,result) VALUES(?,?,'IGNORED') ON CONFLICT DO NOTHING",delivery,eventId);
        if (inserted==0) return;
        String texto=event.path("message").path("text").asText();
        if (comandos.tratar(texto)) { db.update("UPDATE pombo_inbox SET result='COMANDO' WHERE webhook_id=?",delivery); return; }
        String[] parts=texto.trim().split("\\s+");
        if (parts.length!=2) return;
        String action=parts[0].toUpperCase(Locale.ROOT);
        if (!action.equals("APROVAR") && !action.equals("REJEITAR")) return;
        UUID approval;
        try { approval=UUID.fromString(parts[1]); } catch (IllegalArgumentException e) { return; }
        String status=action.equals("APROVAR") ? "APPROVED" : "REJECTED";
        var rows=db.queryForList("UPDATE approval_request a SET status=?,decided_at=now(),decided_by=? FROM content_project p WHERE a.id=? AND a.project_id=p.id AND a.status='PENDING' AND a.expires_at>clock_timestamp() AND p.version=a.project_version AND p.status=CASE a.kind WHEN 'TOPIC' THEN 'WAITING_TOPIC_APPROVAL' WHEN 'PRODUCT' THEN 'WAITING_PRODUCT_APPROVAL' WHEN 'LINK' THEN 'WAITING_LINK_APPROVAL' WHEN 'SCRIPT' THEN 'WAITING_SCRIPT_APPROVAL' WHEN 'VIDEO' THEN 'WAITING_VIDEO_APPROVAL' WHEN 'PUBLICATION' THEN 'VIDEO_APPROVED' WHEN 'CORRECAO_3D' THEN p.status END RETURNING a.project_id,a.kind",status,contact,approval);
        if (rows.isEmpty()) return;
        UUID project=(UUID)rows.getFirst().get("project_id");
        String kind=(String)rows.getFirst().get("kind");
        // Publicação: a decisão vale só para aquele destino; o projeto continua no vídeo aprovado.
        if ("PUBLICATION".equals(kind)) {
            db.update("UPDATE publication SET state=?,updated_at=now() WHERE approval_id=? AND state='WAITING_APPROVAL'",status,approval);
            db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,?)",project,"PUBLICATION_"+status);
            db.update("UPDATE pombo_inbox SET result=? WHERE webhook_id=?",status,delivery);
            return;
        }
        // Correção no 3D: aprovada, nasce a versão seguinte do pacote; rejeitada, a rodada volta ao usuário (Correcao3D).
        if ("CORRECAO_3D".equals(kind)) {
            Correcao3D.decidir(db,mapper,approval,"APPROVED".equals(status),project);
            db.update("UPDATE pombo_inbox SET result=? WHERE webhook_id=?",status,delivery);
            return;
        }
        // Vídeo rejeitado não encerra o projeto como os demais: o pacote e o roteiro aprovado continuam consultáveis.
        String next=action.equals("APROVAR")?kind+"_APPROVED":("VIDEO".equals(kind)?"VIDEO_REJECTED":"REJECTED");
        db.update("UPDATE content_project SET status=?,updated_at=now() WHERE id=?",next,project);
        db.update("INSERT INTO audit_event(project_id,event_type) VALUES(?,?)",project,kind+"_"+status);
        // Link aprovado: a tarefa de roteiro nasce na mesma transação da decisão (outbox).
        if ("LINK".equals(kind) && "APPROVED".equals(status)) ScriptTaskController.createFor(db,project,"pombo");
        // Tema aprovado de um projeto nascido no Radar: o produto já é conhecido, então o pedido de aprovação do produto sai daqui.
        if ("TOPIC".equals(kind) && "APPROVED".equals(status) && comandos!=null) comandos.candidatoDoRadar(project);
        // Produto aprovado: o link de afiliado é o próximo passo; sem isto o projeto ficava parado sem aviso.
        if ("PRODUCT".equals(kind) && "APPROVED".equals(status) && comandos!=null) comandos.aoAprovarProduto(project);
        db.update("UPDATE pombo_inbox SET result=? WHERE webhook_id=?",status,delivery);
    }
}
