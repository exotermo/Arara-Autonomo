package br.com.arara.api;

import java.time.Instant;
import java.util.List;
import java.util.Map;

/**
 * Um provedor de login OAuth (Google, TikTok, Meta). O controller cuida do state, do PKCE, do cofre e do banco;
 * o provedor só fala com a API dele. Nenhum método devolve o segredo de longa duração para fora da API.
 */
interface ProvedorOAuth {
    /** Conexão concluída: o segredo é o refresh token (ou o token longo da Meta); detalhes não têm segredos. */
    record Conexao(String conta, String escopos, String segredo, Instant segredoExpira, Map<String, Object> detalhes) {}

    /** Token curto para usar agora; novoSegredo != null quando o provedor gira o refresh token. */
    record Token(String acesso, int expiraEm, String novoSegredo, Instant novoSegredoExpira) {}

    /** "GOOGLE", "TIKTOK", "META": coluna provider. */
    String codigo();

    /** Nome na tela. */
    String nome();

    boolean configurado();

    /** O que a conexão faz e o limite honesto do momento (modo teste, auditoria pendente). */
    String limite();

    /** Escopos sem os quais a conexão não serve (o usuário desmarcou): recusa e revoga. */
    List<String> escoposObrigatorios();

    /** Escopos desejados: os que faltarem aparecem como "falta permissão" (reconectar). */
    List<String> escoposDesejados();

    String urlAutorizacao(String state, String desafioPkce, String redirectUri);

    Conexao concluir(String codigo, String verificadorPkce, String redirectUri);

    /** Lança ResponseStatusException CONFLICT quando o acesso foi revogado no provedor. */
    Token acesso(String segredo);

    /** Melhor esforço. */
    boolean revogar(String segredo);
}
