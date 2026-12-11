# Publicação (marcos 046 e 047)

Estado em 11/12/2026: **funciona em teste isolado**. O teste usa PostgreSQL descartável, Pombo, Lumi e Codex simulados, um adaptador simulado e Playwright real em páginas falsas. Nenhuma plataforma real foi chamada. Os destinos são ligados um a um, depois de um ensaio.

## Fluxo

```
VIDEO_APPROVED + vídeo final entregue
 → worker de kit (publicacao/kit):
     quadros 1080×1920 (esteira/quadros.py, Blender) → textos (Lumi local) → thumbs (Codex) → conferência
 → PUT /publication-kits/{pacote} → uma publicação por destino LIGADO
     LIVE: pedido PUBLICATION no WhatsApp, com o texto exato, a visibilidade e a thumb anexada
     DRY_RUN: ensaio, sem pedido (não publica nada)
 → APROVAR <uuid> vale só para aquele destino; REJEITAR também
 → publicador (publicacao/publicador): claim → PUBLISHING → adaptador → /result
 → "📣 Publicado em <destino> (<visibilidade>): <url>" no WhatsApp
```

Estados da publicação:
- `WAITING_APPROVAL` vira `APPROVED` ou `REJECTED`.
- `APPROVED` vai para `PUBLISHING`, que termina em `PUBLISHED`, `REHEARSED` (ensaio), `FAILED`, `NEEDS_HUMAN` ou `UNKNOWN`.

## Destinos

| Código | Como | Observações |
|---|---|---|
| `YOUTUBE_SHORTS` | navegador (YouTube Studio) | Até a auditoria da YouTube Data API: um projeto sem auditoria sobe vídeos travados como privados. O operador aceitou o risco de automação no Studio. |
| `YOUTUBE` | — | **Desligado:** o vídeo é vertical e curto, então no YouTube ele já é um Short. Exige uma versão horizontal (outra produção). A API recusa ligar. |
| `IG_REELS` | API Graph da Meta | `share_to_feed=true`: aparece também no feed. Post só de imagem exige URL pública e fica para depois. **Não existe vídeo privado:** use ensaio, ou PUBLIC. |
| `IG_STORY` | API Graph da Meta | A API não aceita legenda nem link sticker; o texto aprovado fica só como registro. |
| `FACEBOOK_REELS` | API Graph da Meta | Reels da Página. PRIVATE/UNLISTED viram rascunho (DRAFT) na Página. |
| `TIKTOK` | navegador (TikTok Studio) | A Content Posting API sem auditoria só publica como privado. |
| `KWAI` | navegador | Sem API pública. Confirmar no 1º ensaio se a conta tem upload pela web; senão, fica desligado. |

## Kit

- **Quadros:** `esteira/quadros.py` (Claude) escolhe 3 quadros pela telemetria (produto maior, reação com produto, fecho) e os renderiza em 1080×1920, em cerca de 20 s.
- **Textos:** o Lumi recebe só dados e devolve `titulo`, `gancho`, `descricao` e `hashtags`. O código:
  - corta nos limites;
  - remove URLs;
  - acrescenta "Link de afiliado: posso receber comissão… #publi";
  - põe o link aprovado só no YouTube e no Facebook, e "link na bio" nos demais.
  - Sem Lumi, ou com 2 respostas ruins, usa um modelo fixo.
  - A API recusa um kit sem divulgação.
- **Thumbs:** `codex exec -s workspace-write` numa pasta só com os quadros e `dados.json`. O pedido do usuário é que a thumbnail estática seja do Codex. O código confere:
  - 1080×1920 e 1280×720;
  - PNG/JPEG de até 1,9 MB;
  - que os quadros não foram alterados.
  - Depois de 2 falhas, usa o fallback em Pillow.
- **Descartar:** `DELETE /publication-kits/{id}` descarta um kit enquanto nenhum destino tem publicação dele (por exemplo, para refazer uma thumb de fallback).
- **Repetição:** repetir o mesmo kit é seguro e cria só os pedidos de destinos ligados depois (`POST /publication-kits/{id}/requests`). Outro kit para o mesmo pacote é conflito.

## Publicador e segurança

- **Login:** login, 2FA e CAPTCHA são sempre da pessoa (`publicador login youtube|tiktok|kwai`). O código não digita senha e não contorna verificação. Página de login ou CAPTCHA resulta em `NEEDS_HUMAN` e aviso no WhatsApp.
- **Roteiros por plataforma:** os passos ficam em `publicacao/publicador/seletores/<plataforma>.json`, porque as páginas mudam. `"calibrado": false` até o primeiro ensaio real passar.
- **Ensaio:** faz tudo menos o clique final. As screenshots ficam em `~/arara-producao/publicacao/<id>-<destino>/` e nunca são enviadas.
- **Estado incerto:**
  - erro depois do clique em publicar, ou queda depois do `media_publish`/`finish` da Meta, resulta em `UNKNOWN`. Nunca é repetido sozinho;
  - lease vencido no meio vira `UNKNOWN` pela varredura da API;
  - o operador confere na plataforma e informa `POST /publications/{id}/reconcile {status: publicado|nao_publicado}`.
- **Outros comandos do operador:**
  - `retry` para `FAILED`/`NEEDS_HUMAN` com a mesma aprovação;
  - `request-again` para um novo pedido com o modo e a visibilidade atuais do destino (ensaio → real, rejeitado, vencido).
- **Tokens e perfis:**
  - o token da Meta fica em `~/.config/arara/publicacao/meta.env` (0600, recusado se aberto);
  - os perfis de navegador ficam em `~/.local/share/arara/perfis/<plataforma>` (0700);
  - nada disso vai para Git ou logs.
- **Um envio por ciclo**, com `flock`.

## Comandos

```
# Operador: destinos (começam todos desligados, em DRY_RUN e PRIVATE)
curl -X PUT …/api/v1/publication-destinations/YOUTUBE_SHORTS -d '{"enabled":true,"mode":"DRY_RUN","visibility":"PRIVATE"}'
# Kit e publicador (raiz do repositório)
ARARA_API_TOKEN=… publicacao/.venv/bin/python -m publicacao.kit.kit --uma-vez
ARARA_API_TOKEN=… publicacao/.venv/bin/python -m publicacao.publicador.publicador --uma-vez
publicacao/.venv/bin/python -m publicacao.publicador.publicador login youtube
# Testes
publicacao/.venv/bin/python -m unittest discover -s publicacao/testes -t .
publicacao/.venv/bin/python api/tests/publication_lifecycle.py
```

Serviços: `publicacao/arara-kit.service` e `publicacao/arara-publicador.service` estão documentados e **não instalados**.

## Teste real do kit (11/12/2026, piloto "organizador de cabos")

1. Os quadros 1080×1920 foram renderizados em 20 s.
2. Na 1ª execução o Codex saiu com erro. O `-i` aceita vários arquivos e engolia o prompt; corrigido com `--`. Os logs agora ficam em `kit-logs/`, fora da pasta recriada.
3. O gancho longo do Lumi ("ORGANIZADOR DE CABOS QUE…") era cortado na thumb. Agora gancho acima de 4 palavras ou 24 caracteres vira "DEU CERTO?!".
4. O kit final saiu com textos do Lumi, ancorados nas falas do roteiro, e thumbs do Codex (vertical e horizontal), conferidas e aceitas pela API. Nenhum destino estava ligado.

## Riscos aceitos e pendências

- **Automação de navegador:** no YouTube Studio e no TikTok, viola os termos das plataformas e pode levar a bloqueio da conta. O operador aceitou o risco até as auditorias saírem. O Google pode recusar login em navegador controlado por automação; nesse caso, o YouTube fica para a API depois da auditoria. Não usamos técnicas de evasão.
- **Pendências:**
  - pedir auditoria da YouTube Data API e do TikTok;
  - criar o app da Meta e converter o Instagram para conta profissional;
  - página "link na bio";
  - versão horizontal para YouTube normal;
  - conta de afiliado Shopee aprovada antes de publicar em PUBLIC.
