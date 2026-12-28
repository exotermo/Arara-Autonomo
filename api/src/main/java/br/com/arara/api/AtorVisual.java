package br.com.arara.api;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

import java.util.*;

/**
 * Fila de criação do visual dos atores 2.5D. Estados: AGUARDANDO (na fila) → PRODUZINDO (o serviço do computador pegou, com
 * prazo) → REVISAO (arte e profundidade prontas; espera o dono) → APROVADO. FALHOU depois de {@link #TENTATIVAS} tentativas.
 * "Refazer" volta à fila com uma nota para quem produz. Os arquivos da versão em produção substituem os da anterior.
 */
@Component
class AtorVisual {
    static final int TENTATIVAS = 3;
    static final int PRAZO_MINUTOS = 30;
    static final Set<String> TIPOS = Set.of("image/png", "video/mp4", "application/json");
    private final JdbcTemplate db;
    private final Elenco elenco;

    AtorVisual(JdbcTemplate db, Elenco elenco) { this.db = db; this.elenco = elenco; elenco.visual = this::resumo; }

    /** Atores 2.5D com a ficha pronta que esperam produção (ou cujo prazo venceu), o mais antigo primeiro. */
    List<Map<String, Object>> fila() {
        return db.queryForList("""
            SELECT id,nome,descricao,aparencia,personalidade,visual_nota AS nota,visual_erro AS erro,visual_tentativas AS tentativas,visual_versao AS versao
              FROM ator
             WHERE tipo='2.5D' AND 'FICHA'=ANY(etapas_feitas) AND visual_tentativas<?
               AND (visual_estado='AGUARDANDO' OR (visual_estado='PRODUZINDO' AND visual_lease_ate<now()))
             ORDER BY atualizado_em LIMIT 5""", TENTATIVAS);
    }

    /** O serviço assume o ator: marca PRODUZINDO com prazo. 409 se outro já pegou. A versão sobe e os arquivos antigos saem. */
    Map<String, Object> assumir(UUID id) {
        int n = db.update("""
            UPDATE ator SET visual_estado='PRODUZINDO',visual_lease_ate=now()+make_interval(mins=>?),visual_tentativas=visual_tentativas+1,
                   visual_versao=visual_versao+1,visual_erro=NULL,atualizado_em=now()
             WHERE id=? AND tipo='2.5D' AND 'FICHA'=ANY(etapas_feitas) AND visual_tentativas<?
               AND (visual_estado='AGUARDANDO' OR (visual_estado='PRODUZINDO' AND visual_lease_ate<now()))""", PRAZO_MINUTOS, id, TENTATIVAS);
        if (n != 1) throw new ResponseStatusException(HttpStatus.CONFLICT, "Esse ator não está na fila");
        db.update("DELETE FROM ator_arquivo WHERE ator_id=?", id);
        db.update("UPDATE ator SET etapas_feitas=array_remove(array_remove(etapas_feitas,'ARTE'),'PROFUNDIDADE') WHERE id=?", id);
        return db.queryForMap("SELECT id,nome,descricao,aparencia,personalidade,visual_nota AS nota,visual_tentativas AS tentativas,visual_versao AS versao FROM ator WHERE id=?", id);
    }

    private void produzindo(UUID id) {
        if (db.queryForObject("SELECT count(*) FROM ator WHERE id=? AND visual_estado='PRODUZINDO'", Integer.class, id) != 1)
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Esse ator não está sendo produzido");
    }

    void guardar(UUID id, String nome, String tipo, byte[] conteudo) {
        if (!TIPOS.contains(tipo)) throw new ResponseStatusException(HttpStatus.UNSUPPORTED_MEDIA_TYPE, "Só PNG, MP4 e JSON");
        if (nome == null || !nome.matches("^[a-z0-9][a-z0-9_.-]{0,58}$")) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Nome de arquivo inválido");
        if (conteudo == null || conteudo.length == 0 || conteudo.length > 8_000_000) throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE, "Arquivo de 1 byte a 8 MB");
        produzindo(id);
        db.update("INSERT INTO ator_arquivo(ator_id,nome,tipo,conteudo) VALUES(?,?,?,?) ON CONFLICT (ator_id,nome) DO UPDATE SET tipo=EXCLUDED.tipo,conteudo=EXCLUDED.conteudo,enviado_em=now()", id, nome, tipo, conteudo);
        db.update("UPDATE ator SET visual_lease_ate=now()+make_interval(mins=>?) WHERE id=?", PRAZO_MINUTOS, id);   // enviar renova o prazo
    }

    /** ARTE e PROFUNDIDADE concluídas pelo serviço. A segunda deixa o ator em REVISAO e avisa o dono no WhatsApp. */
    Map<String, Object> etapa(UUID id, String codigo) {
        if (!codigo.equals("ARTE") && !codigo.equals("PROFUNDIDADE")) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Etapa de produção: ARTE ou PROFUNDIDADE");
        produzindo(id);
        if (codigo.equals("PROFUNDIDADE")) {
            var nomes = db.queryForList("SELECT nome FROM ator_arquivo WHERE ator_id=?", String.class, id);
            for (String exigido : List.of("ator25d.json", "contato.png", "previa.mp4"))
                if (!nomes.contains(exigido)) throw new ResponseStatusException(HttpStatus.CONFLICT, "Falta o arquivo " + exigido);
        }
        elenco.concluirEtapa(id, codigo);
        if (codigo.equals("PROFUNDIDADE")) {
            db.update("UPDATE ator SET visual_estado='REVISAO',visual_lease_ate=NULL,visual_erro=NULL,atualizado_em=now() WHERE id=?", id);
            var a = db.queryForMap("SELECT nome,visual_versao FROM ator WHERE id=?", id);
            ProductionController.alert(db, "ator-revisao:" + id + ":" + a.get("visual_versao"), null,
                "🎭 O visual de " + a.get("nome") + " (2.5D) está pronto para você ver. Abra o painel em Acervo → Atores e aprove ou peça para refazer.");
        }
        return Map.of("id", id, "etapa", codigo);
    }

    /** O serviço não conseguiu. Volta à fila até esgotar as tentativas; depois fica FALHOU e avisa. */
    Map<String, Object> falha(UUID id, String erro) {
        produzindo(id);
        String e = erro == null || erro.isBlank() ? "Falha sem detalhe" : erro.strip().substring(0, Math.min(erro.strip().length(), 1000));
        db.update("""
            UPDATE ator SET visual_erro=?,visual_lease_ate=NULL,atualizado_em=now(),
                   visual_estado=CASE WHEN visual_tentativas>=? THEN 'FALHOU' ELSE 'AGUARDANDO' END WHERE id=?""", e, TENTATIVAS, id);
        var a = db.queryForMap("SELECT nome,visual_estado,visual_versao FROM ator WHERE id=?", id);
        if ("FALHOU".equals(a.get("visual_estado")))
            ProductionController.alert(db, "ator-falhou:" + id + ":" + a.get("visual_versao"), null,
                "⚠️ Não consegui criar o visual de " + a.get("nome") + " depois de " + TENTATIVAS + " tentativas: " + e + " Você pode pedir de novo no painel (Acervo → Atores), ajustando a descrição.");
        return Map.of("id", id, "estado", a.get("visual_estado"));
    }

    // ---------- o dono ----------

    private Map<String, Object> doDono(UUID usuario, UUID id) {
        var r = db.queryForList("SELECT id,nome,tipo,visual_estado FROM ator WHERE id=? AND owner_id=?", id, usuario);
        if (r.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        if (!"2.5D".equals(r.getFirst().get("tipo"))) throw new ResponseStatusException(HttpStatus.CONFLICT, "Só atores 2.5D têm esse visual");
        return r.getFirst();
    }

    Map<String, Object> aprovar(UUID usuario, UUID id) {
        if (!"REVISAO".equals(doDono(usuario, id).get("visual_estado"))) throw new ResponseStatusException(HttpStatus.CONFLICT, "O visual ainda não está pronto para aprovar");
        db.update("UPDATE ator SET visual_estado='APROVADO',visual_nota=NULL,atualizado_em=now() WHERE id=?", id);
        elenco.concluirEtapa(id, "APROVACAO");
        return Map.of("id", id, "estado", "APROVADO");
    }

    /** Volta à fila com uma nota (o que mudar). Vale quando está em revisão, falhou ou já foi aprovado e o dono mudou de ideia. */
    Map<String, Object> refazer(UUID usuario, UUID id, String nota) {
        var a = doDono(usuario, id);
        if (List.of("AGUARDANDO", "PRODUZINDO").contains(a.get("visual_estado"))) throw new ResponseStatusException(HttpStatus.CONFLICT, "Já está na fila");
        String n = nota == null || nota.isBlank() ? null : nota.strip().substring(0, Math.min(nota.strip().length(), 600));
        db.update("""
            UPDATE ator SET visual_estado='AGUARDANDO',visual_tentativas=0,visual_lease_ate=NULL,visual_erro=NULL,visual_nota=?,status='EM_CRIACAO',atualizado_em=now(),
                   etapas_feitas=array_remove(array_remove(array_remove(etapas_feitas,'ARTE'),'PROFUNDIDADE'),'APROVACAO') WHERE id=?""", n, id);
        return Map.of("id", id, "estado", "AGUARDANDO");
    }

    /** Arquivo do visual para o painel: do dono ou de ator do sistema. */
    Optional<Map<String, Object>> arquivo(UUID usuario, UUID id, String nome) {
        var r = db.queryForList("""
            SELECT f.tipo,f.conteudo FROM ator_arquivo f JOIN ator a ON a.id=f.ator_id
             WHERE f.ator_id=? AND f.nome=? AND (a.owner_id IS NULL OR a.owner_id=?)""", id, nome, usuario);
        return r.isEmpty() ? Optional.empty() : Optional.of(r.getFirst());
    }

    /** Nomes dos arquivos do visual, só se o dono APROVOU (o vídeo nunca usa arte em revisão). */
    List<String> arquivosAprovados(UUID id) {
        if (db.queryForObject("SELECT count(*) FROM ator WHERE id=? AND tipo='2.5D' AND visual_estado='APROVADO'", Integer.class, id) != 1)
            throw new ResponseStatusException(HttpStatus.CONFLICT, "O visual desse ator ainda não foi aprovado");
        return db.queryForList("SELECT nome FROM ator_arquivo WHERE ator_id=? ORDER BY nome", String.class, id);
    }

    Optional<Map<String, Object>> arquivoAprovado(UUID id, String nome) {
        arquivosAprovados(id);
        var r = db.queryForList("SELECT tipo,conteudo FROM ator_arquivo WHERE ator_id=? AND nome=?", id, nome);
        return r.isEmpty() ? Optional.empty() : Optional.of(r.getFirst());
    }

    /** O que o painel mostra do visual: estado, versão, erro, nota e a lista de arquivos. */
    Map<String, Object> resumo(UUID id) {
        var a = db.queryForMap("SELECT visual_estado AS estado,visual_versao AS versao,visual_tentativas AS tentativas,visual_erro AS erro,visual_nota AS nota FROM ator WHERE id=?", id);
        var m = new LinkedHashMap<String, Object>(a);
        m.put("arquivos", db.queryForList("SELECT nome FROM ator_arquivo WHERE ator_id=? ORDER BY nome", String.class, id));
        m.put("maximoTentativas", TENTATIVAS);
        return m;
    }
}
