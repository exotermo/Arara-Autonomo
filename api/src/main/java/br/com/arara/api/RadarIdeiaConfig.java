package br.com.arara.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Como o Radar gera a ideia de vídeo de cada produto (marco 116), configurável pelo administrador na plataforma:
 * liga/desliga, quantos produtos por rodada, modelo e orientações de estilo. O worker lê tudo no começo de cada rodada.
 */
@RestController
class RadarIdeiaConfig {
    private final JdbcTemplate db;
    RadarIdeiaConfig(JdbcTemplate db) { this.db = db; }

    record Config(@NotNull Boolean ativo, @NotNull @Min(1) @Max(30) Integer maxPorRodada,
                  @NotNull @Pattern(regexp = "haiku|sonnet|opus") String modelo,
                  @NotBlank @Size(max = 200) String tom, @NotNull @Size(max = 1000) String orientacoes) {}
    record Refazer(Boolean todos) {}

    private static void admin(Principal p) { if (!p.isAdmin()) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Só administrador mexe nas ideias do Radar"); }

    Map<String, Object> estado() {
        var a = db.queryForMap("SELECT ativo,max_por_rodada,modelo,tom,orientacoes,atualizado_em FROM radar_ideia_config WHERE id=1");
        var r = new LinkedHashMap<String, Object>();
        r.put("ativo", a.get("ativo")); r.put("maxPorRodada", a.get("max_por_rodada")); r.put("modelo", a.get("modelo"));
        r.put("tom", a.get("tom")); r.put("orientacoes", a.get("orientacoes")); r.put("atualizadoEm", a.get("atualizado_em"));
        r.put("modelosDisponiveis", java.util.List.of("haiku", "sonnet", "opus"));
        r.put("comIdeia", db.queryForObject("SELECT count(*) FROM radar_product WHERE ideia IS NOT NULL", Integer.class));
        r.put("semIdeia", db.queryForObject("SELECT count(*) FROM radar_product WHERE ideia IS NULL AND imagem_url IS NOT NULL AND score>0 AND ultimo_visto>now()-interval '7 days'", Integer.class));
        return r;
    }

    @GetMapping("/api/v1/dashboard/admin/radar/ideias")
    Map<String, Object> ler(@RequestAttribute(Principal.ATRIBUTO) Principal who) { admin(who); return estado(); }

    @PutMapping("/api/v1/dashboard/admin/radar/ideias")
    Map<String, Object> salvar(@Valid @RequestBody Config c, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        admin(who);
        db.update("UPDATE radar_ideia_config SET ativo=?,max_por_rodada=?,modelo=?,tom=?,orientacoes=?,atualizado_em=now(),atualizado_por=? WHERE id=1",
            c.ativo(), c.maxPorRodada(), c.modelo(), c.tom().strip(), c.orientacoes().strip(), who.exigirUsuario());
        return estado();
    }

    /** Apaga as ideias dos produtos vistos nos últimos 7 dias (ou de todos) para a próxima coleta gerar de novo com a configuração atual. */
    @PostMapping("/api/v1/dashboard/admin/radar/ideias/refazer")
    Map<String, Object> refazer(@RequestBody(required = false) Refazer in, @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        admin(who);
        boolean todos = in != null && Boolean.TRUE.equals(in.todos());
        // produto que já virou vídeo mantém a ideia: o projeto já foi criado com ela
        int n = db.update("""
            UPDATE radar_product SET ideia=NULL,uso=NULL,ideia_em=NULL WHERE ideia IS NOT NULL AND (?::boolean OR ultimo_visto>now()-interval '7 days')
              AND NOT EXISTS (SELECT 1 FROM radar_decision d WHERE d.product_id=radar_product.id AND d.status='VIROU_VIDEO')""", todos);
        var r = estado(); r.put("apagadas", n);
        return r;
    }

    /** O worker lê a configuração no começo de cada rodada. */
    @GetMapping("/api/v1/radar/ideias/config")
    Map<String, Object> config(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        if (!who.isService()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        var r = estado(); r.remove("modelosDisponiveis"); r.remove("comIdeia"); r.remove("semIdeia"); r.remove("atualizadoEm");
        return r;
    }
}
