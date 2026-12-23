package br.com.arara.api;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.util.Map;

/** Destinos de publicação para o painel (a borda só deixa passar /dashboard): ligar, modo e visibilidade, só para o admin. */
@RestController
@RequestMapping("/api/v1/dashboard/publicacao/destinos")
class DestinosPublicacaoController {
    private final PublicationController publicacoes;

    DestinosPublicacaoController(PublicationController publicacoes) { this.publicacoes = publicacoes; }

    private static void soAdmin(Principal who) {
        if (who == null || !(who.isAdmin() || who.isService())) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Só o administrador configura os destinos");
    }

    @GetMapping
    Map<String, Object> listar(@RequestAttribute(Principal.ATRIBUTO) Principal who) {
        soAdmin(who);
        return publicacoes.destinations();
    }

    @PutMapping("/{code}")
    Map<String, Object> configurar(@PathVariable String code, @Valid @RequestBody PublicationController.Destination in,
                                   @RequestAttribute(Principal.ATRIBUTO) Principal who) {
        soAdmin(who);
        return publicacoes.configure(code, in);
    }
}
