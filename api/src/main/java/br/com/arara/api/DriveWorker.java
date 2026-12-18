package br.com.arara.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Map;
import java.util.UUID;

/**
 * Entrega no Google Drive (marco 110): o vídeo final de quem ligou o Google com a permissão do Drive e marcou
 * "entregar no Drive" sobe para a pasta "Arara" que o próprio app cria (drive.file: o app não enxerga o resto do Drive).
 * Uma tentativa por arquivo; falha fica registrada e aparece no resumo do dia, sem reenvio automático.
 */
@Component
class DriveWorker {
    private static final Logger log = LoggerFactory.getLogger(DriveWorker.class);
    private static final ZoneId SP = ZoneId.of("America/Sao_Paulo");
    private final JdbcTemplate db;
    private final Conexoes conexoes;
    private final Path base;
    private final String api, upload;
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(10)).build();
    private final ObjectMapper json = new ObjectMapper();

    DriveWorker(JdbcTemplate db, Conexoes conexoes, @Value("${ARARA_FILES_DIR:./arquivos}") String dir,
                @Value("${ARARA_GOOGLE_DRIVE_URL:https://www.googleapis.com}") String drive) {
        this.db = db; this.conexoes = conexoes; this.base = Path.of(dir).toAbsolutePath().normalize();
        String b = drive.replaceAll("/+$", "");
        ClienteHttp.exigirHttps(b);
        this.api = b + "/drive/v3"; this.upload = b + "/upload/drive/v3";
    }

    @Scheduled(fixedDelayString = "${ARARA_DRIVE_POLL_MS:120000}", initialDelay = 45_000)
    void ciclo() {
        db.update("UPDATE entrega_drive SET status='FALHOU',erro='interrompido',updated_at=now() WHERE status='ENVIANDO' AND updated_at<now()-interval '1 hour'");
        var fila = db.queryForList("""
            SELECT f.id,f.user_id,f.caminho,p.topic FROM user_file f JOIN content_project p ON p.id=f.project_id
            JOIN preferencia_aviso a ON a.user_id=f.user_id AND a.drive_entrega
            JOIN social_connection s ON s.user_id=f.user_id AND s.provider='GOOGLE' AND s.status='ATIVA' AND position('drive.file' in s.escopos)>0
            LEFT JOIN entrega_drive d ON d.file_id=f.id
            WHERE f.excluido_em IS NULL AND d.file_id IS NULL AND f.criado_em>greatest(now()-interval '7 days',a.updated_at-interval '1 day')
            ORDER BY f.criado_em LIMIT 3""");
        for (var f : fila) {
            UUID arquivo = (UUID) f.get("id"), usuario = (UUID) f.get("user_id");
            if (db.update("INSERT INTO entrega_drive(file_id,user_id,status) VALUES(?,?,'ENVIANDO') ON CONFLICT DO NOTHING", arquivo, usuario) != 1) continue;
            try {
                var r = enviar(usuario, (String) f.get("caminho"), (String) f.get("topic"));
                db.update("UPDATE entrega_drive SET status='ENVIADO',drive_id=?,link=?,erro=NULL,updated_at=now() WHERE file_id=?", r.get("id"), r.get("link"), arquivo);
            } catch (RuntimeException | IOException e) {
                String erro = e instanceof ResponseStatusException rs ? rs.getReason() : e.getClass().getSimpleName();
                log.warn("Drive: entrega de {} falhou ({})", arquivo, erro);
                db.update("UPDATE entrega_drive SET status='FALHOU',erro=?,updated_at=now() WHERE file_id=?", erro == null ? "falha" : erro, arquivo);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return;
            }
        }
    }

    Map<String, String> enviar(UUID usuario, String caminho, String titulo) throws IOException, InterruptedException {
        Path arquivo = base.resolve(caminho).normalize();
        if (!arquivo.startsWith(base) || !Files.isRegularFile(arquivo)) throw new IllegalStateException("arquivo final não encontrado");
        var a = conexoes.acesso(usuario, "GOOGLE");
        String pasta = a.detalhes().path("drive_pasta").asText("");
        if (pasta.isEmpty()) {
            pasta = criarPasta(a.token());
            conexoes.anotar(usuario, "GOOGLE", "drive_pasta", pasta);
        }
        String nome = limpar(titulo) + " (" + LocalDate.now(SP) + ").mp4";
        var meta = json.createObjectNode().put("name", nome).put("mimeType", "video/mp4");
        meta.putArray("parents").add(pasta);
        long bytes = Files.size(arquivo);
        var ini = http.send(HttpRequest.newBuilder(URI.create(upload + "/files?uploadType=resumable&fields=id,webViewLink")).timeout(Duration.ofSeconds(30))
            .header("Authorization", "Bearer " + a.token()).header("Content-Type", "application/json; charset=UTF-8")
            .header("X-Upload-Content-Type", "video/mp4").header("X-Upload-Content-Length", String.valueOf(bytes))
            .POST(HttpRequest.BodyPublishers.ofString(meta.toString())).build(), HttpResponse.BodyHandlers.ofString());
        if (ini.statusCode() == 404) {   // a pasta foi apagada: cria outra na próxima
            conexoes.anotar(usuario, "GOOGLE", "drive_pasta", "");
            throw new IllegalStateException("pasta Arara não encontrada no Drive; será recriada");
        }
        String sessao = ini.headers().firstValue("Location").orElse("");
        if (ini.statusCode() != 200 || sessao.isEmpty()) throw new IllegalStateException("Drive recusou o envio (HTTP " + ini.statusCode() + ")");
        var fim = http.send(HttpRequest.newBuilder(URI.create(sessao)).timeout(Duration.ofMinutes(10)).header("Content-Type", "video/mp4")
            .PUT(HttpRequest.BodyPublishers.ofFile(arquivo)).build(), HttpResponse.BodyHandlers.ofString());
        if (fim.statusCode() != 200 && fim.statusCode() != 201) throw new IllegalStateException("Drive não confirmou o envio (HTTP " + fim.statusCode() + ")");
        var r = json.readTree(fim.body());
        return Map.of("id", r.path("id").asText(""), "link", r.path("webViewLink").asText(""));
    }

    private String criarPasta(String token) throws IOException, InterruptedException {
        var corpo = json.createObjectNode().put("name", "Arara").put("mimeType", "application/vnd.google-apps.folder").toString();
        var r = http.send(HttpRequest.newBuilder(URI.create(api + "/files?fields=id")).timeout(Duration.ofSeconds(30))
            .header("Authorization", "Bearer " + token).header("Content-Type", "application/json; charset=UTF-8")
            .POST(HttpRequest.BodyPublishers.ofString(corpo)).build(), HttpResponse.BodyHandlers.ofString());
        String id = r.statusCode() == 200 ? json.readTree(r.body()).path("id").asText("") : "";
        if (id.isEmpty()) throw new IllegalStateException("não consegui criar a pasta Arara no Drive (HTTP " + r.statusCode() + ")");
        return id;
    }

    private static String limpar(String s) {
        String t = s == null ? "Vídeo Arara" : s.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]+", " ").replaceAll("\\s+", " ").strip();
        if (t.isEmpty()) t = "Vídeo Arara";
        return t.length() > 80 ? t.substring(0, 80).strip() : t;
    }
}
