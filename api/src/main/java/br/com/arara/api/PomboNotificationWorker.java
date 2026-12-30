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
    private final PomboCliente pombo;
    private final PainelWhatsapp painel;
    private final HttpClient http=HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
    PomboNotificationWorker(JdbcTemplate db,ObjectMapper mapper,PomboCliente pombo,PainelWhatsapp painel,
        @Value("${POMBO_BASE_URL}") String base,@Value("${POMBO_CLIENT_ID}") String clientId,
        @Value("${POMBO_CLIENT_SECRET}") String clientSecret,@Value("${POMBO_CHANNEL_ID}") String channel,
        @Value("${POMBO_OPERATOR_PHONE}") String phone,
        @Value("${POMBO_CF_ACCESS_CLIENT_ID:}") String cfId,
        @Value("${POMBO_CF_ACCESS_CLIENT_SECRET:}") String cfSecret,
        @Value("${ARARA_PUBLIC_URL:}") String publicUrl) {
        this.publicUrl=publicUrl==null?"":publicUrl.strip().replaceAll("/+$","");
        this.db=db;this.mapper=mapper;this.pombo=pombo;this.painel=painel;this.base=base.replaceAll("/+$","");this.clientId=clientId;this.clientSecret=clientSecret;this.channel=channel;this.phone=phone;
        URI uri=URI.create(this.base);
        this.cloudflare=new CloudflareAccess(uri,cfId,cfSecret);
        if (!"http".equals(uri.getScheme()) && !"https".equals(uri.getScheme())) throw new IllegalArgumentException("URL Pombo inválida");
        if (clientId.isBlank()||clientSecret.isBlank()||channel.isBlank()||phone.isBlank()) throw new IllegalArgumentException("Configuração Pombo incompleta");
    }
    private final String publicUrl;
    @Scheduled(fixedDelayString="${ARARA_POMBO_POLL_MS:5000}")
    void poll() {
        db.update("UPDATE job SET status='FAILED' WHERE kind IN ('NOTIFY_APPROVAL','NOTIFY_ALERT','NOTIFY_FINAL') AND attempts>="+MAX_TENTATIVAS+" AND ((status='LEASED' AND lease_until<now()) OR status='READY')");
        var jobs=db.queryForList("UPDATE job SET status='LEASED',attempts=attempts+1,lease_until=now()+interval '180 seconds' WHERE id=(SELECT id FROM job WHERE kind IN ('NOTIFY_APPROVAL','NOTIFY_ALERT','NOTIFY_FINAL') AND attempts<5 AND ((status='READY' AND available_at<=now()) OR (status='LEASED' AND lease_until<now())) ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING id,attempts,kind,payload->>'approval_id' AS approval_id,payload->>'text' AS alert_text,payload->>'painel' AS painel,payload->>'anexo_b64' AS anexo_b64,payload->>'anexo_nome' AS anexo_nome,payload->>'anexo_tipo' AS anexo_tipo,payload->>'package_id' AS package_id,payload->>'reenvio' AS reenvio");
        if (jobs.isEmpty()) return;
        var job=jobs.getFirst(); UUID id=(UUID)job.get("id"); int attempt=((Number)job.get("attempts")).intValue(); String approvalId=(String)job.get("approval_id");
        try {
            if ("NOTIFY_ALERT".equals(job.get("kind"))) {
                String text=(String)job.get("alert_text");
                if (text==null || text.isBlank()) { finish(id,attempt,"FAILED"); return; }
                Map<String,Object> anexo=job.get("anexo_b64")==null?null:Map.of("filename",String.valueOf(job.get("anexo_nome")),"contentType",String.valueOf(job.get("anexo_tipo")),"contentBase64",(String)job.get("anexo_b64"));
                complete(id,attempt,send(cut(text,1500),"arara-alert-"+id,anexo,"true".equals(job.get("painel"))));
                return;
            }
            if ("NOTIFY_FINAL".equals(job.get("kind"))) {
                var fin=db.queryForList("SELECT f.sha256,f.bytes,f.content,f.local_path,k.version,k.package::text AS package,k.result->'metadados' AS meta FROM package_final f JOIN production_package k ON k.id=f.package_id WHERE f.package_id=?::uuid",(String)job.get("package_id"));
                if (fin.isEmpty()) { finish(id,attempt,"FAILED"); return; }
                var f=fin.getFirst();
                String text=finalText(mapper.readTree((String)f.get("package")),(Integer)f.get("version"),
                    f.get("meta")==null?null:mapper.readTree(f.get("meta").toString()),(String)f.get("local_path"),f.get("content")!=null,((Number)f.get("bytes")).longValue());
                Map<String,Object> anexo=f.get("content")==null?null:Map.of("filename","video-final-v"+f.get("version")+".mp4","contentType","video/mp4",
                    "contentBase64",Base64.getEncoder().encodeToString((byte[])f.get("content")));
                complete(id,attempt,send(text,"arara-final-"+job.get("package_id"),anexo));
                return;
            }
            var rows=db.queryForList("SELECT a.kind,a.expires_at,a.project_id,a.project_version,p.topic,c.name,c.product_url,c.price_text,c.availability_text,c.source_url,l.url AS affiliate_url FROM approval_request a JOIN content_project p ON p.id=a.project_id LEFT JOIN product_candidate c ON c.project_id=p.id AND c.superseded_approval_id IS NULL LEFT JOIN affiliate_link l ON l.project_id=p.id WHERE a.id=?::uuid AND a.status='PENDING' AND a.expires_at>clock_timestamp() AND p.version=a.project_version AND p.status=CASE a.kind WHEN 'TOPIC' THEN 'WAITING_TOPIC_APPROVAL' WHEN 'PRODUCT' THEN 'WAITING_PRODUCT_APPROVAL' WHEN 'LINK' THEN 'WAITING_LINK_APPROVAL' WHEN 'SCRIPT' THEN 'WAITING_SCRIPT_APPROVAL' WHEN 'VIDEO' THEN 'WAITING_VIDEO_APPROVAL' WHEN 'PUBLICATION' THEN 'VIDEO_APPROVED' WHEN 'CORRECAO_3D' THEN p.status END",approvalId);
            if (rows.isEmpty()) { finish(id,attempt,"DONE"); return; }
            var item=rows.getFirst();
            Map<String,Object> attachment=null;
            String detail=switch((String)item.get("kind")) {
                case "SCRIPT" -> scriptDetail(approvalId);
                case "VIDEO" -> {
                    var video=db.queryForMap("SELECT k.id,k.version,k.package::text AS package,k.result->'metadados' AS meta,v.content FROM production_package k JOIN package_preview v ON v.package_id=k.id WHERE k.project_id=? AND k.version=?",item.get("project_id"),item.get("project_version"));
                    attachment=Map.of("filename","previa-v"+video.get("version")+".mp4","contentType","video/mp4","contentBase64",Base64.getEncoder().encodeToString((byte[])video.get("content")));
                    yield videoText(mapper.readTree((String)video.get("package")),(Integer)video.get("version"),video.get("meta")==null?null:mapper.readTree(video.get("meta").toString()));
                }
                case "PUBLICATION" -> {
                    var pub=db.queryForMap("SELECT x.destination,x.visibility,k.version,t.metadata::text AS metadata,x.texto_corrigido::text AS corrigido,x.thumb_corrigida,EXISTS(SELECT 1 FROM edit_job j JOIN user_file f ON f.id=j.file_id AND f.excluido_em IS NULL WHERE j.package_id=x.package_id AND j.state='DONE') AS editado,(SELECT count(*) FROM publication_correcao c WHERE c.publication_id=x.id AND c.estado='FEITA') AS correcoes_feitas,t.thumb_vertical,t.thumb_horizontal FROM publication x JOIN publication_kit t ON t.package_id=x.package_id JOIN production_package k ON k.id=x.package_id WHERE x.approval_id=?::uuid",approvalId);
                    String dest=(String)pub.get("destination");
                    byte[] thumb=(byte[])(pub.get("thumb_corrigida")!=null?pub.get("thumb_corrigida"):dest.startsWith("YOUTUBE")?pub.get("thumb_horizontal"):pub.get("thumb_vertical"));
                    boolean png=thumb.length>1 && (thumb[0]&0xff)==0x89;
                    // Imagem vai como documento no WhatsApp (o Pombo só manda mp4 como mídia): serve para conferir a thumb.
                    attachment=Map.of("filename","thumb-"+dest.toLowerCase(java.util.Locale.ROOT)+(png?".png":".jpg"),"contentType",png?"image/png":"image/jpeg",
                        "contentBase64",Base64.getEncoder().encodeToString(thumb));
                    var meta=pub.get("corrigido")!=null?mapper.readTree((String)pub.get("corrigido")):mapper.readTree((String)pub.get("metadata")).path(dest);
                    String codigo=item.get("project_id").toString().substring(0,8), curto=PublicarFluxo.CURTO.getOrDefault(dest,dest);
                    yield (((Number)pub.get("correcoes_feitas")).intValue()>0?"✏️ Versão corrigida a seu pedido.\n":"")
                        +publicationText(dest,(String)pub.get("visibility"),(Integer)pub.get("version"),meta)
                        +(Boolean.TRUE.equals(pub.get("editado"))?"\n🎞️ Vídeo: o exportado no editor.":"\n⚠️ Vídeo: o original, sem exportar no editor (sem música).")
                        +"\n\nNão quer assim?\nEVITAR "+codigo+" "+curto+"\nCORRIGIR "+codigo+" "+curto+" THUMB <o que mudar>\nCORRIGIR "+codigo+" "+curto+" DESCRICAO <o que mudar>";
                }
                case "CORRECAO_3D" -> Correcao3D.texto(mapper,db.queryForMap("""
                    SELECT c.rodada,c.pedidos::text AS pedidos,c.custo_estimado::text AS custo,k.version AS versao,
                           COALESCE(k.package #>> '{roteiro,titulo}','vídeo') AS titulo
                    FROM edit_correcao c JOIN production_package k ON k.id=c.package_id WHERE c.approval_id=?::uuid""",approvalId));
                case "PRODUCT" -> "Produto: "+item.get("name")+"\nPreço: "+item.get("price_text")+"\nDisponibilidade: "+item.get("availability_text")+"\nProduto: "+item.get("product_url")+"\nFonte: "+item.get("source_url");
                case "LINK" -> "Link afiliado informado: "+item.get("affiliate_url")+"\nProduto: "+item.get("name")+"\nConfira o destino e a atribuição manualmente.";
                default -> temaTexto((String)item.get("topic"));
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
            // O roteiro vai inteiro (até 1.400 caracteres de narração); os demais avisos são resumidos.
            int limit=java.util.Set.of("SCRIPT","PUBLICATION","CORRECAO_3D").contains(item.get("kind"))?4000:1500;
            if (detail.length()>limit) detail=detail.substring(0,limit)+"…";
            var expires=((java.sql.Timestamp)item.get("expires_at")).toInstant().atZone(java.time.ZoneId.of("America/Sao_Paulo"));
            String deadline=java.time.format.DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm z",java.util.Locale.forLanguageTag("pt-BR")).format(expires);
            String text=cabecalho((String)item.get("kind"),item.get("project_id").toString(),publicUrl)+"\n\n"+detail.strip()+"\n\n✅ Para aprovar, responda:\nAPROVAR "+approvalId+"\n\n❌ Para recusar, responda:\nREJEITAR "+approvalId+"\n\n⏰ Prazo: "+deadline;
            complete(id,attempt,send(text,(job.get("reenvio")==null?"arara-approval-":"arara-r"+job.get("reenvio")+"-")+approvalId,attachment));     // "reenvio": mesma aprovação, mensagem nova
        } catch (Exception e) {
            // O motivo vai ao log (classe e mensagem, nunca o corpo da mensagem). Espera crescente (30 s, 2 min, 4,5 min, 8 min e
            // depois a cada 10 min) por até 12 tentativas: cobre ~1 h 20 de queda da internet, do túnel ou do Pombo.
            var causa=new StringBuilder(e.toString());
            for (Throwable c=e.getCause(); c!=null && causa.length()<600; c=c.getCause()) causa.append(" <- ").append(c);
            log.warn("Falha ao enfileirar notificação Pombo (job {}, tentativa {}): {}",id,attempt,causa);
            db.update("UPDATE job SET status=CASE WHEN attempts>=? THEN 'FAILED' ELSE 'READY' END,available_at=now()+?*interval '1 second',lease_until=NULL WHERE id=? AND status='LEASED' AND attempts=?",MAX_TENTATIVAS,esperaSegundos(attempt),id,attempt);
            if (attempt>=MAX_TENTATIVAS) log.error("Notificação Pombo desistiu após {} tentativas (job {}): o aviso não chegou ao WhatsApp",attempt,id);
        }
    }
    /** Cabeçalho do aviso no WhatsApp, para o operador saber de relance o que está aprovando. */
    static String titulo(String kind) {
        return "*"+switch(kind==null?"":kind) {
            case "TOPIC" -> "📝 Aprovar tema";
            case "PRODUCT" -> "🛒 Aprovar produto";
            case "LINK" -> "🔗 Aprovar link de afiliado";
            case "SCRIPT" -> "🎬 Aprovar roteiro";
            case "VIDEO" -> "🎞️ Aprovar vídeo";
            case "PUBLICATION" -> "📤 Aprovar publicação";
            case "CORRECAO_3D" -> "🛠️ Aprovar correção";
            default -> "Aprovação pendente";
        }+"*";
    }
    /** Título + código curto do projeto (para ROTEIRO <código>) e o link do projeto no painel, se a URL pública estiver configurada. */
    static String cabecalho(String kind,String projectId,String publicUrl) {
        String h=titulo(kind)+" · projeto "+projectId.substring(0,8);
        if (publicUrl!=null && !publicUrl.isBlank()) h+="\n🔎 "+publicUrl.strip().replaceAll("/+$","")+"/#/projeto/"+projectId;
        return h;
    }
    /** "Produto — ideia" vira duas linhas rotuladas; sem o travessão, vai inteiro. */
    static String temaTexto(String topic) {
        if (topic==null) return "";
        int i=topic.indexOf(" — ");
        if (i<0) return "*Tema:* "+topic;
        String prod=topic.substring(0,i).strip();
        if (prod.length()>90) prod=prod.substring(0,89)+"…";
        return "*Produto:* "+prod+"\n*Ideia:* "+topic.substring(i+3).strip();
    }
    /** Envia ao WhatsApp do operador pelo Pombo; um anexo (a prévia mp4) vai como vídeo. Devolve o id da mensagem no Pombo. */
    private UUID send(String text,String idempotencyKey,Map<String,Object> attachment) throws Exception {
        return send(text,idempotencyKey,attachment,false);
    }
    /** Só o andamento (progresso da produção, STATUS, AJUDA) vai para o painel que se edita; o resto é mensagem própria, que nada sobrescreve. */
    private UUID send(String text,String idempotencyKey,Map<String,Object> attachment,boolean noPainel) throws Exception {
        return noPainel ? painel.publicar(channel,phone,text,idempotencyKey,attachment) : painel.separada(channel,phone,text,idempotencyKey,attachment);
    }
    // Persistir o identificador na mesma atualização que conclui o lease.
    // Repetir a chave idempotente recupera a mesma mensagem após uma falha.
    private void complete(UUID id,int attempt,UUID messageId) {
        db.update("UPDATE job SET status='DONE',pombo_message_id=?,lease_until=NULL WHERE id=? AND status='LEASED' AND attempts=?",messageId,id,attempt);
    }
    /** Entrega do vídeo aprovado: vai sem pedido de decisão; a qualidade original fica no arquivo local. */
    static String finalText(com.fasterxml.jackson.databind.JsonNode pkg,int version,com.fasterxml.jackson.databind.JsonNode meta,String path,boolean attached,long bytes) {
        var out=new StringBuilder("✅ Vídeo final aprovado (v").append(version).append(")");
        String title=pkg.at("/roteiro/titulo").asText("");
        if (!title.isBlank()) out.append(": ").append(cut(title,120));
        if (meta!=null && meta.path("resolucao").isArray()) out.append("\nResolução: ").append(meta.path("resolucao").get(0).asText()).append("×").append(meta.path("resolucao").get(1).asText());
        if (meta!=null && meta.path("duracao_s").isNumber()) out.append(String.format(java.util.Locale.ROOT," · %.1f s",meta.path("duracao_s").asDouble()));
        out.append(String.format(java.util.Locale.ROOT," · %.1f MB",bytes/1e6));
        out.append(attached?"\nO WhatsApp recomprime o vídeo; o original fica em: ":"\nGrande demais para o WhatsApp; o arquivo está em: ").append(cut(path,300));
        out.append("\nNada foi publicado.");
        return out.toString();
    }
    /** Pedido de publicação: o operador aprova exatamente este texto, neste destino, com esta visibilidade. */
    static String publicationText(String destination,String visibility,int version,com.fasterxml.jackson.databind.JsonNode meta) {
        String vis=switch(visibility){ case "PUBLIC" -> "PÚBLICO"; case "UNLISTED" -> "não listado"; default -> "privado"; };
        var out=new StringBuilder("📣 Publicar o vídeo v").append(version).append(" em ").append(PublicationController.NAMES.getOrDefault(destination,destination))
            .append("? Visibilidade: ").append(vis).append(".");
        String title=meta.path("titulo").asText("");
        if (!title.isBlank()) out.append("\nTítulo: ").append(title);
        out.append("\nTexto:\n").append(cut(meta.path("texto").asText(""),2600));
        out.append("\nThumb em anexo. Aprovar publica de verdade nesta plataforma.");
        return out.toString();
    }
    /** Legenda da prévia: o que está sendo aprovado é o vídeo final desta versão; a prévia é só reduzida. */
    static String videoText(com.fasterxml.jackson.databind.JsonNode pkg,int version,com.fasterxml.jackson.databind.JsonNode meta) {
        var out=new StringBuilder("Vídeo v").append(version).append(" pronto para aprovação (prévia em baixa resolução; o final é o mesmo vídeo em resolução cheia).");
        String title=pkg.at("/roteiro/titulo").asText("");
        if (!title.isBlank()) out.append("\nTítulo: ").append(cut(title,120));
        String nickname=pkg.at("/roteiro/apelido/nome").asText("");
        if (!nickname.isBlank()) out.append("\nApelido: ").append(pkg.at("/roteiro/apelido/artigo").asText("")).append(" ").append(nickname);
        if (meta!=null && meta.path("duracao_s").isNumber()) out.append("\nDuração: ").append(String.format(java.util.Locale.ROOT,"%.1f",meta.path("duracao_s").asDouble())).append(" s");
        if (meta!=null && meta.path("resolucao").isArray()) out.append("\nFinal: ").append(meta.path("resolucao").get(0).asText()).append("×").append(meta.path("resolucao").get(1).asText());
        out.append("\nMúsica: ainda não incluída.");
        return out.toString();
    }
    /** Texto integral da narração e o apelido escolhido; a decisão vale para esta versão exata. */
    String scriptDetail(String approvalId) throws Exception {
        var row=db.queryForMap("SELECT version,scene_status,project_id::text AS project,package::text AS package FROM production_package WHERE approval_id=?::uuid",approvalId);
        var pkg=mapper.readTree((String)row.get("package"));
        String text=scriptText(pkg,(Integer)row.get("version"),(String)row.get("scene_status"));
        text=text.replaceFirst("(?m)^(Roteiro v\\d+ para aprovação\\.)",java.util.regex.Matcher.quoteReplacement("$1")+"\n"+java.util.regex.Matcher.quoteReplacement(estiloLinha(pkg,(String)row.get("project"))));
        if ("roteiro_modelo".equals(pkg.at("/geracao/origem").asText("")))
            text+="\n\nPara mudar as falas, mande: ROTEIRO "+((String)row.get("project")).substring(0,8)+" e, na linha de baixo, o roteiro corrigido (o mesmo projeto, sem repetir produto e link).";
        return text;
    }
    /** Estilo da animação (preset) e tipo de vídeo, para o dono saber 2D, 3D ou 2.5D antes de aprovar o roteiro. */
    private String estiloLinha(com.fasterxml.jackson.databind.JsonNode pkg,String project) {
        String slug=pkg.at("/visual/preset").asText("padrao");
        var rows=db.queryForList("SELECT p.titulo,p.motor,p.spec->>'claude' AS claude FROM animation_preset p JOIN content_project c ON c.id=?::uuid WHERE p.slug=? AND p.ativo AND (p.dono_id IS NULL OR p.dono_id=c.owner_id) ORDER BY p.dono_id NULLS LAST LIMIT 1",project,slug);
        if (rows.isEmpty()) return "🎨 Estilo: "+slug;
        String motor=(String)rows.getFirst().get("motor");
        String tipo=switch(motor==null?"":motor) {
            case "3d_cartoon" -> "vídeo 3D cartoon";
            case "3d_explicativo" -> "vídeo 3D explicativo";
            case "lowpoly_quiz" -> "vídeo 3D low-poly (quiz)";
            case "2d_papel" -> "vídeo 2D de papel recortado";
            case "25d_camadas" -> "vídeo 2.5D (ator desenhado em camadas, cenário 3D)";
            default -> motor;
        };
        boolean proprio="roteiro_modelo".equals(pkg.at("/geracao/origem").asText(""));
        return "🎨 Estilo: "+rows.getFirst().get("titulo")+" — "+tipo+(proprio?"\n(Para mudar o estilo: ROTEIRO "+project.substring(0,8)+" com a linha \"Estilo: …\" no roteiro.)":"\n(Para outro estilo, recuse este roteiro e peça o vídeo de novo escolhendo o estilo no painel.)");
    }
    static String scriptText(com.fasterxml.jackson.databind.JsonNode pkg,int version,String sceneStatus) {
        var beats=pkg.at("/roteiro/beats");
        boolean twoVoices=beats.isArray() && !beats.isEmpty() && beats.get(0).hasNonNull("quem");
        var out=new StringBuilder("Roteiro v").append(version).append(" para aprovação.");
        if (twoVoices) {
            String premise=pkg.at("/roteiro/premissa").asText("");
            if (!premise.isBlank()) out.append("\nPremissa: ").append(cut(premise,200));
            out.append("\nTexto exato, fala por fala:");
            for (var b:beats) {
                String quem=b.path("quem").asText();
                boolean character=!"narrador".equals(quem);     // personagem ou ator do elenco (roteiro em modelo)
                String who="Personagem";
                for(var a:pkg.at("/elenco/atores")) if(quem.equals(a.path("quem").asText()) && !a.path("nome").asText("").isBlank()) who=a.path("nome").asText();
                out.append("\n").append(character?"🗣️ "+who+": \"":"🎙️ Narrador: ").append(b.path("trecho").asText())
                    .append(character?"\"":"");
                if (b.path("mostra_produto").asBoolean(false)) out.append("  [mostra o produto]");
            }
            String look=pkg.at("/produto/visual").asText("");
            if (!look.isBlank()) out.append("\nProduto na tela: ").append(cut(look,200));
            var review=pkg.at("/roteiro/revisao");
            if (review.hasNonNull("nota")) out.append("\nNota de coerência do revisor: ").append(review.path("nota").asInt())
                .append("/5 — ").append(cut(review.path("motivo").asText(""),160));
            out.append("\n");
        } else {
            out.append(" Texto exato da narração:\n").append(pkg.at("/roteiro/texto_narracao").asText()).append("\n");
        }
        String nickname=pkg.at("/roteiro/apelido/nome").asText("");
        if (!nickname.isBlank()) out.append("\nApelido: ").append(pkg.at("/roteiro/apelido/artigo").asText("")).append(" ").append(nickname);
        String scenario=pkg.at("/roteiro/cenario").asText("");
        if (!scenario.isBlank()) out.append("\nCenário: ").append(scenario);
        boolean ownerScript="roteiro_modelo".equals(pkg.at("/geracao/origem").asText(""));
        if (ownerScript) out.append("\nCena: montada pelo motor do estilo escolhido, sem custo de IA; o vídeo só sai depois da sua aprovação.");
        else if ("NEEDS_SCENE".equals(sceneStatus)) out.append("\nCena: ainda será escrita pelo Claude depois da aprovação; o vídeo não sai antes disso.");
        var claims=pkg.at("/produto/afirmacoes");
        if (claims.isArray() && !claims.isEmpty()) {
            out.append("\nAfirmações sobre o produto:");
            for (var claim:claims) out.append("\n- ").append(cut(claim.path("texto").asText(),160)).append(" (").append(claim.path("fontes").size()).append(" fonte(s))");
        }
        var cautions=pkg.at("/roteiro/ressalvas");
        if (cautions.isArray() && !cautions.isEmpty()) {
            out.append("\nRessalvas para revisar:");
            int n=0; for (var c:cautions) if (n++<6) out.append("\n- ").append(cut(c.asText(),200));
        }
        if (ownerScript) out.append("\nFalas escritas por você; nenhum agente de texto mexeu nelas.");
        else if (pkg.at("/geracao/modelo").isTextual()) out.append("\nProposta gerada por ").append(pkg.at("/geracao/modelo").asText()).append(": sugestão, não aprovação.");
        return out.toString();
    }
    private static String cut(String s,int n) { return s.length()<=n?s:s.substring(0,n)+"…"; }
    static final int MAX_TENTATIVAS=12;
    static int esperaSegundos(int tentativa) { return Math.min(tentativa*tentativa*30,600); }

    private void finish(UUID id,int attempt,String status) { db.update("UPDATE job SET status=?,lease_until=NULL WHERE id=? AND status='LEASED' AND attempts=?",status,id,attempt); }
}
