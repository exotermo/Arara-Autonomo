package br.com.arara.api;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.Map;

/**
 * Disparo manual das tarefas periódicas das integrações (token de serviço, fora da borda): para o operador conferir sem
 * esperar o relógio e para os testes. O resumo manual respeita a hora de cada cliente e o "uma vez por dia".
 */
@RestController
@RequestMapping("/api/v1/integracoes/tarefas")
class TarefasIntegracoesController {
    private static final ZoneId SP = ZoneId.of("America/Sao_Paulo");
    private final ResumoDiarioWorker resumo;
    private final MetricasWorker metricas;
    private final DriveWorker drive;
    private final RelatorioSemanalWorker semanal;

    TarefasIntegracoesController(ResumoDiarioWorker resumo, MetricasWorker metricas, DriveWorker drive, RelatorioSemanalWorker semanal) {
        this.semanal = semanal; this.resumo = resumo; this.metricas = metricas; this.drive = drive;
    }

    @PostMapping("/{tarefa}")
    Map<String, Object> rodar(@PathVariable String tarefa, @RequestParam(required = false) Integer hora, @RequestParam(required = false) LocalDate dia,
                              @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        LocalDate hoje = LocalDate.now(SP);
        return switch (tarefa) {
            case "resumo" -> Map.of("enviados", resumo.rodar(hoje, hora == null ? LocalTime.now(SP).getHour() : Math.max(0, Math.min(23, hora))));
            case "semanal" -> Map.of("enviados", semanal.rodar(dia == null ? hoje : dia, hora == null ? LocalTime.now(SP).getHour() : Math.max(0, Math.min(23, hora))));
            case "metricas" -> { int n = metricas.coletarVideos(hoje, 200); metricas.coletarVendas(hoje); yield Map.of("videos", n); }
            case "drive" -> { drive.ciclo(); yield Map.of("ok", true); }
            default -> throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        };
    }
}
