package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;
import java.util.Map;
import java.util.UUID;

@Component
@ConditionalOnProperty(name="arara.pombo.outbound-enabled", havingValue="true")
class PomboNotificationWorker {
    private static final Logger log=LoggerFactory.getLogger(PomboNotificationWorker.class);
    private final JdbcTemplate db; private final ObjectMapper mapper; private final String base,clientId,clientSecret,channel,phone;
    private final CloudflareAccess cloudflare;
    private final HttpClient http=HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
    PomboNotificationWorker(JdbcTemplate db,ObjectMapper mapper,
        @Value("${POMBO_BASE_URL}") String base,@Value("${POMBO_CLIENT_ID}") String clientId,
        @Value("${POMBO_CLIENT_SECRET}") String clientSecret,@Value("${POMBO_CHANNEL_ID}") String channel,
        @Value("${POMBO_OPERATOR_PHONE}") String phone,
        @Value("${POMBO_CF_ACCESS_CLIENT_ID:}") String cfId,
        @Value("${POMBO_CF_ACCESS_CLIENT_SECRET:}") String cfSecret) {
        this.db=db;this.mapper=mapper;this.base=base.replaceAll("/+$","");this.clientId=clientId;this.clientSecret=clientSecret;this.channel=channel;this.phone=phone;
        URI uri=URI.create(this.base);
        this.cloudflare=new CloudflareAccess(uri,cfId,cfSecret);
        if (!"http".equals(uri.getScheme()) && !"https".equals(uri.getScheme())) throw new IllegalArgumentException("URL Pombo inválida");
        if (clientId.isBlank()||clientSecret.isBlank()||channel.isBlank()||phone.isBlank()) throw new IllegalArgumentException("Configuração Pombo incompleta");
    }
    @Scheduled(fixedDelayString="${ARARA_POMBO_POLL_MS:5000}")
    void poll() {
        db.update("UPDATE job SET status='FAILED' WHERE kind='NOTIFY_APPROVAL' AND attempts>=5 AND ((status='LEASED' AND lease_until<now()) OR status='READY')");
        var jobs=db.queryForList("UPDATE job SET status='LEASED',attempts=attempts+1,lease_until=now()+interval '60 seconds' WHERE id=(SELECT id FROM job WHERE kind='NOTIFY_APPROVAL' AND attempts<5 AND ((status='READY' AND available_at<=now()) OR (status='LEASED' AND lease_until<now())) ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING id,attempts,payload->>'approval_id' AS approval_id");
        if (jobs.isEmpty()) return;
        var job=jobs.getFirst(); UUID id=(UUID)job.get("id"); int attempt=((Number)job.get("attempts")).intValue(); String approvalId=(String)job.get("approval_id");
        try {
            var rows=db.queryForList("SELECT a.kind,a.expires_at,p.topic,c.name,c.product_url,c.price_text,c.availability_text,c.source_url,l.url AS affiliate_url FROM approval_request a JOIN content_project p ON p.id=a.project_id LEFT JOIN product_candidate c ON c.project_id=p.id AND c.superseded_approval_id IS NULL LEFT JOIN affiliate_link l ON l.project_id=p.id WHERE a.id=?::uuid AND a.status='PENDING' AND a.expires_at>clock_timestamp() AND p.version=a.project_version AND p.status=CASE a.kind WHEN 'TOPIC' THEN 'WAITING_TOPIC_APPROVAL' WHEN 'PRODUCT' THEN 'WAITING_PRODUCT_APPROVAL' WHEN 'LINK' THEN 'WAITING_LINK_APPROVAL' WHEN 'SCRIPT' THEN 'WAITING_SCRIPT_APPROVAL' END",approvalId);
            if (rows.isEmpty()) { finish(id,attempt,"DONE"); return; }
            var item=rows.getFirst();
            String detail=switch((String)item.get("kind")) {
                case "SCRIPT" -> "Roteiro para aprovação:\n"+db.queryForObject("SELECT package #>> '{roteiro,texto_narracao}' FROM production_package WHERE approval_id=?::uuid",String.class,approvalId);
                case "PRODUCT" -> "Produto: "+item.get("name")+"\nPreço: "+item.get("price_text")+"\nDisponibilidade: "+item.get("availability_text")+"\nProduto: "+item.get("product_url")+"\nFonte: "+item.get("source_url");
                case "LINK" -> "Link afiliado informado: "+item.get("affiliate_url")+"\nProduto: "+item.get("name")+"\nConfira o destino e a atribuição manualmente.";
                default -> "Tema: "+item.get("topic");
            };
            if ("TOPIC".equals(item.get("kind"))) {
                var evidences=db.queryForList("SELECT jsonb_array_length(evidence) AS n, evidence->0->>'url' AS url1, evidence->1->>'url' AS url2, analysis->>'decision' AS decision, analysis->>'justification' AS justification, analysis->>'cautions' AS cautions FROM research_submission WHERE project_id=(SELECT project_id FROM approval_request WHERE id=?::uuid)",approvalId);
                if (!evidences.isEmpty()) {
                    var evidence=evidences.getFirst();
                    detail+="\nFontes: "+evidence.get("n")+". "+evidence.get("url1");
                    if (evidence.get("url2")!=null) detail+="\n"+evidence.get("url2");
                    if (evidence.get("decision")!=null) {
                        String why=(String)evidence.get("justification");
                        detail+="\nLumi (sugestão, não aprovação): "+evidence.get("decision")+" — "+why.substring(0,Math.min(250,why.length()));
                        String cautions=(String)evidence.get("cautions");
                        detail+="\nRessalvas: "+cautions.substring(0,Math.min(180,cautions.length()));
                    }
                    detail+="\nEvidências completas disponíveis na API Arara.";
                }
            }
            if (detail.length()>1500) detail=detail.substring(0,1500)+"…";
            var expires=((java.sql.Timestamp)item.get("expires_at")).toInstant().atZone(java.time.ZoneId.of("America/Sao_Paulo"));
            String deadline=java.time.format.DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm z",java.util.Locale.forLanguageTag("pt-BR")).format(expires);
            String text=detail+"\nResponda APROVAR "+approvalId+" ou REJEITAR "+approvalId+". Prazo: "+deadline+".";
            String basic=Base64.getEncoder().encodeToString((clientId+":"+clientSecret).getBytes(StandardCharsets.UTF_8));
            HttpRequest auth=cloudflare.addHeaders(HttpRequest.newBuilder(URI.create(base+"/oauth/token"))).header("User-Agent","Arara-Autonomo/1.0").timeout(Duration.ofSeconds(10)).header("Authorization","Basic "+basic).header("Content-Type","application/x-www-form-urlencoded").POST(HttpRequest.BodyPublishers.ofString("grant_type=client_credentials")).build();
            var authResponse=http.send(auth,HttpResponse.BodyHandlers.ofString());
            if (authResponse.statusCode()!=200) throw new IllegalStateException("Falha ao autenticar no Pombo");
            String token=mapper.readTree(authResponse.body()).path("access_token").asText();
            if (token.isBlank()) throw new IllegalStateException("Token Pombo ausente");
            String body=mapper.writeValueAsString(Map.of("channelIdentityId",channel,"to",phone,"text",text));
            HttpRequest send=cloudflare.addHeaders(HttpRequest.newBuilder(URI.create(base+"/api/v1/messages"))).header("User-Agent","Arara-Autonomo/1.0").timeout(Duration.ofSeconds(10)).header("Authorization","Bearer "+token).header("Content-Type","application/json").header("Idempotency-Key","arara-approval-"+approvalId).POST(HttpRequest.BodyPublishers.ofString(body)).build();
            var response=http.send(send,HttpResponse.BodyHandlers.ofString());
            if (response.statusCode()!=202) throw new IllegalStateException("Pombo recusou envio: HTTP "+response.statusCode());
            // Persistir o identificador na mesma atualização que conclui o lease.
            // Repetir a chave idempotente recupera a mesma mensagem após uma falha.
            UUID messageId=UUID.fromString(mapper.readTree(response.body()).path("id").asText());
            db.update("UPDATE job SET status='DONE',pombo_message_id=?,lease_until=NULL WHERE id=? AND status='LEASED' AND attempts=?",messageId,id,attempt);
        } catch (Exception e) {
            log.warn("Falha ao enfileirar notificação Pombo (job {}, tentativa {})",id,attempt);
            db.update("UPDATE job SET status=CASE WHEN attempts>=5 THEN 'FAILED' ELSE 'READY' END,available_at=now()+interval '30 seconds',lease_until=NULL WHERE id=? AND status='LEASED' AND attempts=?",id,attempt);
        }
    }
    private void finish(UUID id,int attempt,String status) { db.update("UPDATE job SET status=?,lease_until=NULL WHERE id=? AND status='LEASED' AND attempts=?",status,id,attempt); }
}
