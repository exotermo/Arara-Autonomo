# Publicação (marcos 046, 047 e 048)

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
| `YOUTUBE_SHORTS` | YouTube Data API v3 (marco 048) | O Google recusou o login no navegador automatizado ("Esse navegador ou app pode não ser seguro") e não contornamos a detecção. Projeto sem auditoria só sobe **privado**: o publicador recusa outra visibilidade até `YOUTUBE_AUDITADO=true`. |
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

- **Login:** login, 2FA e CAPTCHA são sempre da pessoa (`publicador login tiktok|kwai`; no YouTube, `publicador autorizar youtube` no navegador normal). O código não digita senha e não contorna verificação. Página de login ou CAPTCHA resulta em `NEEDS_HUMAN` e aviso no WhatsApp.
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
  - YouTube: `youtube-client.json` (credencial OAuth), `youtube-token.json` (refresh token) e `youtube.env` opcional, na mesma pasta e também 0600;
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
publicacao/.venv/bin/python -m publicacao.publicador.publicador autorizar youtube   # uma vez, navegador normal
publicacao/.venv/bin/python -m publicacao.publicador.publicador login tiktok        # ou kwai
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

## YouTube pela API (marco 048)

1. **Projeto e API:** no console do Google Cloud, criar um projeto e ativar a **YouTube Data API v3**.
2. **Tela de consentimento OAuth:** tipo "Externo", com o próprio e-mail como usuário de teste. Em modo Teste o refresh token vence em 7 dias; passar o app para "Em produção" evita isso. Para uso próprio não é preciso verificação, e aparece o aviso de "app não verificado" ao autorizar.
3. **Credencial:** criar uma credencial OAuth do tipo **App para computador** e salvá-la com `install -m 600 ~/Downloads/client_secret_*.json ~/.config/arara/publicacao/youtube-client.json`.
4. **Autorização:** rodar `publicador autorizar youtube`. Ele abre a URL no navegador normal; um servidor em loopback (`127.0.0.1`, com PKCE) recebe o código e grava o refresh token em 0600. Escopos: `youtube.upload` e `youtube.readonly`.
5. **Publicação:**
   - **Ensaio:** confere o canal e os metadados e não envia nada.
   - **Envio real:** abre a sessão de upload resumável, chama `marcar("yt-sessao")` antes dos bytes e retoma depois de queda pelo `Content-Range` até 3 vezes. Sem confirmação, o resultado é `UNKNOWN`.
   - Com o id, chama `marcar("yt:<id>")`, espera o processamento e aplica a thumb horizontal (`thumbnails.set`).
   - Thumb recusada (canal sem verificação por telefone em youtube.com/verify) não derruba a publicação: o resultado é `PUBLISHED` com nota.
6. **Cota:** pela documentação consultada em 11/12/2026, `videos.insert` usa o balde dedicado de uploads (padrão de 100 por dia por projeto).
7. **Público:** só depois de aprovada a auditoria ("YouTube API Services – Audit and Quota Extension") e de gravar `YOUTUBE_AUDITADO=true` em `youtube.env`.

### Primeiro envio real (11/12/2026)

1. **Ensaio:** confirmou o canal de teste.
2. **Aprovação:** o pedido `PUBLICATION` LIVE/PRIVATE foi aprovado pelo WhatsApp.
3. **Envio:** o vídeo subiu como privado (`DxMyHDA9Ak4`) e a publicação ficou `PUBLISHED` com a URL.
4. **Thumb:** foi recusada com HTTP 403 ("doesn't have permissions to upload and set custom video thumbnails"). A causa provável é o canal não estar verificado por telefone; ainda não foi confirmada.

### TikTok: primeiro envio real (11/12/2026)

1. **Login:** feito pela pessoa com QR code. O "Continuar com Google" é recusado pelo Google em navegador automatizado.
2. **Ensaio:** passou depois de calibrar os seletores (`seletores/tiktok.json`).
3. **Envio real:** com a aprovação pelo WhatsApp, o vídeo subiu como "Somente você" e ficou "Conteúdo sob análise".
4. **Estado `UNKNOWN`:** o roteiro não reconheceu o link, porque o TikTok Studio usa href relativo (`/@conta/video/<id>`). Isso já está corrigido com `urljoin`.
5. **Conciliação:** o operador confirmou o link pela lista de publicações e pelo timestamp do id, e a publicação foi conciliada como `PUBLISHED`.

## Riscos aceitos e pendências

- **Automação de navegador:** no TikTok e no Kwai, viola os termos das plataformas e pode levar a bloqueio da conta. O operador aceitou o risco até as auditorias saírem. O Google recusou o login automatizado no YouTube (11/12/2026), por isso ele foi para a API oficial. Se TikTok ou Kwai também recusarem, o destino fica desligado. Não usamos técnicas de evasão.
- **Pendências:**
  - pedir auditoria da YouTube Data API e do TikTok;
  - criar o app da Meta e converter o Instagram para conta profissional;
  - página "link na bio";
  - versão horizontal para YouTube normal;
  - conta de afiliado Shopee aprovada antes de publicar em PUBLIC.
