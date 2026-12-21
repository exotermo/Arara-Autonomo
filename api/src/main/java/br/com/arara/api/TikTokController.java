package br.com.arara.api;

import com.fasterxml.jackson.databind.JsonNode;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

/**
 * TikTok no painel: o dono manda um vídeo final dele para a caixa de entrada do app (video.upload; ele revisa e publica lá)
 * e vê os próprios vídeos com os números (video.list). O clique no botão é a aprovação; nada é enviado sozinho.
 * Sem transação em volta das chamadas ao TikTok: a linha do envio registra cada passo.
 */
@RestController
@RequestMapping("/api/v1/dashboard/tiktok")
class TikTokController {
    record Envio(@NotNull UUID fileId) {}

    private static final long MAX_BYTES = 64L * 1024 * 1024;   // acima disso o TikTok exige envio em partes
    private static final String CAMPOS = "id,title,video_description,duration,cover_image_url,share_url,create_time,view_count,like_count,comment_count,share_count";
    private final JdbcTemplate db;
    private final Conexoes conexoes;
    private final Acesso acesso;
    private final String api;
    private final Path base;

    TikTokController(JdbcTemplate db, Conexoes conexoes, Acesso acesso,
                     @Value("${ARARA_TIKTOK_API_URL:https://open.tiktokapis.com}") String api,
                     @Value("${ARARA_FILES_DIR:./arquivos}") String dir) {
        this.db = db; this.conexoes = conexoes; this.acesso = acesso;
        this.api = api.replaceAll("/+$", "");
        this.base = Path.of(dir).toAbsolutePath().normalize();
    }

    @GetMapping
    Map<String, Object> estado(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        UUID usuario = usuario(who);
        var conta = db.queryForList("SELECT conta FROM social_connection WHERE user_id=? AND provider='TIKTOK' AND status='ATIVA'", String.class, usuario);
        db.update("UPDATE tiktok_envio SET estado='FALHOU',erro='O envio foi interrompido; tente de novo',atualizado_em=now() WHERE user_id=? AND estado='ENVIANDO' AND criado_em<now()-interval '10 minutes'", usuario);
        if (!conta.isEmpty())
            for (var e : db.queryForList("SELECT id,publish_id FROM tiktok_envio WHERE user_id=? AND estado='PROCESSANDO' ORDER BY criado_em DESC LIMIT 3", usuario)) {
                try { conferir(usuario, (UUID) e.get("id"), (String) e.get("publish_id")); }
                catch (ResponseStatusException ignorado) { /* a tela mostra o último estado conhecido */ }
            }
        var r = new LinkedHashMap<String, Object>();
        r.put("conectado", !conta.isEmpty());
        if (!conta.isEmpty()) r.put("conta", conta.getFirst());
        r.put("envios", db.queryForList("""
            SELECT e.id,e.file_id AS "fileId",e.estado,e.erro,e.criado_em AS "criadoEm",left(c.topic,120) AS projeto
            FROM tiktok_envio e JOIN user_file f ON f.id=e.file_id LEFT JOIN content_project c ON c.id=f.project_id
            WHERE e.user_id=? ORDER BY e.criado_em DESC LIMIT 20""", usuario));
        return r;
    }

    @PostMapping("/enviar")
    Map<String, Object> enviar(@Valid @RequestBody Envio in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        UUID usuario = usuario(who);
        var rows = db.queryForList("SELECT caminho,bytes FROM user_file WHERE id=? AND excluido_em IS NULL AND (user_id=? OR (user_id IS NULL AND ?))",
            in.fileId(), usuario, who.isAdmin());
        if (rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Vídeo não encontrado nos seus arquivos");
        Path video = base.resolve((String) rows.getFirst().get("caminho")).normalize();
        if (!video.startsWith(base) || !Files.isRegularFile(video)) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "O arquivo do vídeo não está mais disponível");
        if (((Number) rows.getFirst().get("bytes")).longValue() > MAX_BYTES)
            throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE, "Vídeo maior que 64 MB: baixe em Arquivos e envie pelo app do TikTok");
        String token = token(usuario);
        UUID id;
        try { id = db.queryForObject("INSERT INTO tiktok_envio(user_id,file_id) VALUES(?,?) RETURNING id", UUID.class, usuario, in.fileId()); }
        catch (DuplicateKeyException e) { throw new ResponseStatusException(HttpStatus.CONFLICT, "Este vídeo já está sendo enviado"); }
        String publishId;
        try {
            long n = Files.size(video);
            JsonNode d = chamar(token, "/v2/post/publish/inbox/video/init/",
                "{\"source_info\":{\"source\":\"FILE_UPLOAD\",\"video_size\":" + n + ",\"chunk_size\":" + n + ",\"total_chunk_count\":1}}");
            publishId = d.path("publish_id").asText("");
            String url = d.path("upload_url").asText("");
            if (publishId.isEmpty() || url.isEmpty()) throw ClienteHttp.falha("o TikTok");
            int status = ClienteHttp.putVideo(url, video, "o TikTok");
            if (status < 200 || status >= 300) throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "O TikTok recusou o arquivo (HTTP " + status + ")");
        } catch (ResponseStatusException e) {
            falhou(id, e.getReason());
            throw e;
        } catch (IOException e) {
            falhou(id, "Não consegui ler o arquivo");
            throw new ResponseStatusException(HttpStatus.INTERNAL_SERVER_ERROR, "Não consegui ler o arquivo do vídeo");
        }
        db.update("UPDATE tiktok_envio SET estado='PROCESSANDO',publish_id=?,atualizado_em=now() WHERE id=?", publishId, id);
        String estado = "PROCESSANDO";
        try {
            for (int i = 0; i < 5 && "PROCESSANDO".equals(estado); i++) {
                Thread.sleep(i == 0 ? 500 : 3000);
                estado = conferir(usuario, id, publishId);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } catch (ResponseStatusException e) { /* o envio foi feito; a tela confere depois */ }
        var r = new LinkedHashMap<String, Object>();
        r.put("id", id); r.put("estado", estado);
        r.put("mensagem", switch (estado) {
            case "NA_CAIXA", "PUBLICADO" -> "Vídeo na sua caixa de entrada do TikTok: abra o app, toque no aviso, revise e publique.";
            case "FALHOU" -> "O TikTok não conseguiu processar este vídeo.";
            default -> "Enviado. O TikTok ainda está processando; o aviso chega no app em instantes.";
        });
        return r;
    }

    @GetMapping("/videos")
    Map<String, Object> videos(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        JsonNode d = chamar(token(usuario(who)), "/v2/video/list/?fields=" + CAMPOS, "{\"max_count\":20}");
        var itens = new ArrayList<Map<String, Object>>();
        for (var v : d.path("videos")) {
            var m = new LinkedHashMap<String, Object>();
            m.put("id", v.path("id").asText());
            String titulo = v.path("title").asText("");
            m.put("titulo", titulo.isBlank() ? v.path("video_description").asText("") : titulo);
            m.put("duracao", v.path("duration").asInt());
            m.put("capa", https(v.path("cover_image_url").asText("")));
            m.put("url", https(v.path("share_url").asText("")));
            if (v.hasNonNull("create_time")) m.put("publicadoEm", Instant.ofEpochSecond(v.path("create_time").asLong()).toString());
            m.put("views", v.path("view_count").asLong()); m.put("curtidas", v.path("like_count").asLong());
            m.put("comentarios", v.path("comment_count").asLong()); m.put("compartilhamentos", v.path("share_count").asLong());
            itens.add(m);
        }
        return Map.of("items", itens);
    }

    private UUID usuario(Principal who) {
        acesso.exigirFrente(who, "LINK");
        return who.exigirUsuario();
    }

    private String token(UUID usuario) { return conexoes.acesso(usuario, "TIKTOK").token(); }

    private static String https(String url) { return url.startsWith("https://") ? url : null; }

    private void falhou(UUID id, String erro) {
        db.update("UPDATE tiktok_envio SET estado='FALHOU',erro=?,atualizado_em=now() WHERE id=?", erro, id);
    }

    private String conferir(UUID usuario, UUID id, String publishId) {
        JsonNode d = chamar(token(usuario), "/v2/post/publish/status/fetch/", "{\"publish_id\":\"" + publishId.replaceAll("[^A-Za-z0-9._~:-]", "") + "\"}");
        String estado = switch (d.path("status").asText("")) {
            case "SEND_TO_USER_INBOX" -> "NA_CAIXA";
            case "PUBLISH_COMPLETE" -> "PUBLICADO";
            case "FAILED" -> "FALHOU";
            default -> "PROCESSANDO";
        };
        db.update("UPDATE tiktok_envio SET estado=?,erro=?,atualizado_em=now() WHERE id=?", estado,
            "FALHOU".equals(estado) ? "O TikTok não processou o vídeo" : null, id);
        return estado;
    }

    /** POST na API do TikTok; traduz os erros que o cliente consegue resolver. */
    private JsonNode chamar(String token, String caminho, String corpo) {
        var r = ClienteHttp.postJson(api + caminho, corpo, ClienteHttp.bearer(token), "o TikTok");
        String codigo = r.corpo().path("error").path("code").asText("");
        if (r.ok() && (codigo.isEmpty() || "ok".equals(codigo))) return r.corpo().path("data");
        if (r.status() == 401 || "access_token_invalid".equals(codigo) || "scope_not_authorized".equals(codigo))
            throw new ResponseStatusException(HttpStatus.CONFLICT, "O TikTok recusou o acesso: desconecte e conecte de novo em Integrações");
        if ("spam_risk_too_many_pending_share".equals(codigo))
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "Há rascunhos demais esperando no seu TikTok (limite de 5 em 24 horas). Publique ou descarte e tente depois");
        if (r.status() == 429 || "rate_limit_exceeded".equals(codigo))
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "O TikTok pediu para esperar um pouco antes de tentar de novo");
        throw ClienteHttp.falha("o TikTok");
    }
}
