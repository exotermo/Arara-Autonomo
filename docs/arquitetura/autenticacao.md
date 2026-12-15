# Autenticação do Arara (marco 067)

Três tipos de chamador, resolvidos em `AuthFilter`:

| Chamador | Como entra | O que alcança |
|---|---|---|
| **Serviço** (workers, gateway, scripts) | `Authorization: Bearer ARARA_API_TOKEN` | tudo, como antes |
| **Usuário** (painel) | cookie `arara_sessao` | só `/api/v1/dashboard/**`, `/api/v1/me/**` e as ações de aprovação do próprio projeto |
| Chave de API (marco 071) | `Authorization: Bearer ara_…` | `/api/v1/public/**` |

## Senha
Argon2id (`m=19 MiB, t=2, p=1`), sal aleatório de 16 bytes por senha, guardado dentro do próprio hash
(`$argon2id$v=19$m=19456,t=2,p=1$<sal>$<hash>`). Mínimo de 12 caracteres, máximo de 128, sem senhas comuns e sem o
e-mail dentro. Quando o e-mail não existe, o login gasta o mesmo tempo (hash falso) e responde igual.

## Segunda etapa (obrigatória)
TOTP RFC 6238 (SHA-1, 6 dígitos, 30 s, aceita o passo anterior e o seguinte). Testado com os vetores da RFC. O segredo fica cifrado em
AES-256-GCM com `ARARA_VAULT_KEY`. Um código só vale uma vez (`totp_last_step`). Dez códigos de recuperação, guardados como SHA-256,
cada um vale uma vez. **Guarde um backup da `ARARA_VAULT_KEY`: sem ela os TOTP cadastrados não abrem.**

## Sessão
Token de 256 bits; o banco guarda só o SHA-256. Cookie `HttpOnly; SameSite=Strict` (e `Secure` com `ARARA_COOKIE_SECURE=true` ou HTTPS).
Ociosa por 12 h ou absoluta de 7 dias, revogável pela conta. Trocar a senha encerra as outras sessões.

## Defesas
- **CSRF:** `SameSite=Strict`, cabeçalho `X-Arara: 1` e `Origin` conhecido (`ARARA_ALLOWED_ORIGINS`) nos pedidos que mudam estado.
- **Força bruta:** 5 falhas em 15 min por conta (contadas até para e-mails inexistentes) e 50 por IP → 429.
  O desafio da 2ª etapa vale 5 min, uso único, 5 tentativas.
- **Reautenticação:** trocar a senha e gerar novos códigos exigem a senha atual e um código da 2ª etapa.
- **Dono dos dados:** `content_project.owner_id`. Usuário só vê o que é dele (404, não 403); projetos sem dono são do ADMIN; o primeiro
  ADMIN criado herda os projetos que existiam antes das contas.

## Primeiro acesso (sem senha em variável de ambiente)
```
scripts/criar-convite.sh seu@email.com ADMIN
```
Abra o endereço impresso (vale 48 h, uso único): defina a senha, leia o QR no autenticador, confirme com o código e guarde os códigos de recuperação.
Perdeu senha e códigos? Um administrador cria novo convite (não há recuperação por e-mail).

## Variáveis
`ARARA_VAULT_KEY` (obrigatória, `openssl rand -base64 32`), `ARARA_ALLOWED_ORIGINS`, `ARARA_COOKIE_SECURE`.

## O painel
O proxy do Vite **não injeta mais o token**: o painel só funciona com login.
