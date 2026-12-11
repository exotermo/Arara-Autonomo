# Episódio autônomo: do roteiro aprovado à prévia no WhatsApp (marco 044)

Depois que o operador aprova o roteiro pelo WhatsApp, o episódio é feito sem intervenção:
1. o Claude escreve a cena 3D;
2. a esteira renderiza, narra com Kokoro, legenda, mixa e monta o vídeo;
3. uma prévia reduzida volta pelo WhatsApp para aprovação.

Nada é publicado.

## Fluxo e estados

| Passo | Quem | Estado depois |
|---|---|---|
| Roteiro APROVADO no WhatsApp | operador (Pombo) | projeto `SCRIPT_APPROVED`; pacote `NEEDS_SCENE` |
| Escrever a cena em `experimentos/roteiros/<tarefa>/` | gateway → `claude -p` | (sem mudança) |
| Conferir e registrar o hash (`POST …/scene`) | gateway | pacote `READY` |
| Reservar, renderizar, narrar, legendar, montar, gerar a prévia | worker audiovisual | pacote `PRODUCED` |
| Enviar a prévia (`PUT …/preview`) | worker | projeto `WAITING_VIDEO_APPROVAL`; pedido `VIDEO` pendente |
| Prévia mp4 + "APROVAR/REJEITAR <uuid>" no WhatsApp | API → Pombo | — |
| Decisão | operador | `VIDEO_APPROVED` ou `VIDEO_REJECTED` |

O vídeo final fica só no disco (`~/arara-producao/<pacote>-v<versão>/saida/`). A API guarda apenas a prévia, de no máximo 14 MB (tabela `package_preview`). A prévia é uma cópia em 360×640 do **mesmo** vídeo final, então o que é aprovado é exatamente o que sai.

## Gateway de cena (`producao-audiovisual/gateway/`)

- **Seleção:** `gateway_cena.py` consulta `GET /production-packages?status=NEEDS_SCENE` e, no detalhe, confere que a aprovação está `APPROVED`, que a versão é a atual e que o pacote está livre.
- **Concorrência:** trata uma cena por vez, garantido por `flock` em `~/arara-producao/gateway.lock`.
- **Preparação da pasta:**
  - grava `pacote.json`, que é só dados;
  - na primeira tentativa, copia o modelo `modelo_cena.py`, que já roda, o preset do cenário (`cenario.json`) e `recursos.json`;
  - uma segunda tentativa reaproveita o que ficou da primeira.
- **Chamada do Claude:**
  ```
  claude -p --permission-mode dontAsk --settings <permissões> --append-system-prompt <instrucoes-cena.md> --max-turns 60 --strict-mcp-config --no-session-persistence --output-format json
  ```
  - O teto de tempo é de 45 min por tentativa.
  - O modelo pode ser escolhido em `ARARA_CLAUDE_MODEL`, e o comando inteiro em `ARARA_CLAUDE_CMD`, que os testes usam.
- **Permissões** (no modo `dontAsk`, tudo o que não está liberado é negado):
  - permitido: ler o repositório; escrever só na pasta da cena; rodar só `executar.py <pasta>/pacote.json --teste`; `ls`;
  - negado: web, `.env`, `~/.ssh`, `~/.config/arara`, `git`, `rm` e `curl`.
- **Conferência independente, feita pelo gateway sem confiar no relato do Claude:**
  - o `git status` e o `git diff` fora da pasta ficam iguais aos de antes;
  - a pasta só tem `.py`, `.json` e `.md`, sem links simbólicos;
  - o `cena.py` existe;
  - o próprio gateway roda o `--teste` e exige `folha_teste.png`;
  - o SHA-256 é calculado e vai para `POST …/scene`.
- **Falhas:**
  - **códigos possíveis:** `CLAUDE_TEMPO_ESGOTADO`, `CLAUDE_LIMITE_TURNOS`, `CLAUDE_FALHOU`, `ARQUIVO_FORA_DA_PASTA`, `ARQUIVO_INESPERADO`, `CENA_AUSENTE`, `TESTE_FALHOU`, `CENARIO_DESCONHECIDO`;
  - **registro:** cada falha vai para `POST …/scene-failure`;
  - **segunda falha:** a API avisa o operador pelo WhatsApp e tira o pacote da fila;
  - **reabertura:** `POST …/scene-retry`.
- **Registros locais:** em `~/arara-producao/cenas/<pacote>/` ficam o resumo de cada chamada (`claude-N.json`, com turnos, custo e resultado, sem tokens) e o teste.

O texto do roteiro vem do Lumi e é tratado como dado: ele entra em `pacote.json`, nunca no pedido ao Claude como instrução. A pasta de cena fica no repositório sem commit. O worker só aceita o arquivo com o hash registrado.

## Esteira

- **Prévia:** na montagem, `montagem.previa()` gera `<id>_previa.mp4` (360×640, H.264 CRF 28, AAC 96k), refeito por bitrate se passar de 12 MB. O artefato se chama `previa` e o tamanho vai em `metadados.previa_bytes`.
- **Música (por enquanto só o encaixe):** o campo opcional `audio.musica {arquivo, ganho_db=-18, ducking=true}`:
  - repete a faixa se ela for curta e termina com fade;
  - abaixa a música sob a voz (`sidechaincompress`);
  - aceita só arquivos em `experimentos/` que constem em `recursos.json` (senão dá `MUSICA_SEM_LICENCA`).

  O modelo de pacote ainda não traz música: falta escolher o acervo sem direitos autorais.
- **Narração:** nomes que o Kokoro quebra em duas palavras fonéticas (ex.: "WhatsApp") passam a ser fonetizados palavra por palavra. Antes, a narração falhava.
- **Worker:**
  - depois do resultado `concluido`, manda a prévia e grava `previa_enviada.json`;
  - se a API estiver fora, tenta de novo no ciclo seguinte;
  - uma recusa definitiva (4xx) também fica marcada, para não ser repetida.

## API (V11, aditiva)

- **Migração:** `approval_request.kind` ganha `VIDEO`; `content_project.status` ganha `WAITING_VIDEO_APPROVAL`, `VIDEO_APPROVED` e `VIDEO_REJECTED`; `production_package` ganha `scene_attempts` e `scene_last_error`; e há a tabela `package_preview`.
- **`PUT /production-packages/{id}/preview` (`video/mp4`):**
  - exige o pacote `PRODUCED`, a versão atual e o SHA-256 igual ao do artefato `previa`;
  - na mesma transação, cria a prévia, o pedido `VIDEO` (10 h), o job de notificação e a auditoria;
  - o mesmo arquivo devolve `replayed`; outro arquivo dá 409.
- **Cena:** `POST /production-packages/{id}/scene-failure` com `{code, message}` e `POST /production-packages/{id}/scene-retry`.
- **Resultado:** um `/result` `falhou` ou `parcial` gera o aviso `NOTIFY_ALERT` ao operador.
- **Notificações:** o notificador manda o pedido `VIDEO` com a prévia como anexo mp4 (o Pombo já envia vídeo no WhatsApp) e os alertas só como texto.
- **Decisões:** vencimento, decisão atrasada e renovação (`/approvals/{id}/renew`) seguem as regras dos outros pedidos. `GET /production-packages/{id}` mostra a prévia, a aprovação do vídeo e as tentativas de cena.

## Comandos

```bash
# Uma rodada de cada (na raiz do repositório; token só no ambiente):
export ARARA_API_TOKEN=...            # o mesmo da API
python3 producao-audiovisual/gateway/gateway_cena.py --uma-vez
BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh) python3 producao-audiovisual/worker/worker.py --uma-vez
```

Para rodar continuamente, há duas unidades `systemd --user`, documentadas e **não instaladas**: `producao-audiovisual/gateway/arara-cena.service` e `producao-audiovisual/worker/arara-audiovisual.service`. Instalar só com autorização, porque o gateway consome uso da conta Claude a cada cena.

## Testes

- `python3 api/tests/episode_lifecycle.py` usa PostgreSQL descartável, Pombo e Lumi simulados, Claude simulado e esteira simulada. Cobre:
  - caminho feliz até `VIDEO_APPROVED`, com o anexo mp4 conferido;
  - escrita fora da pasta recusada;
  - segunda falha com aviso e parada, depois reabertura;
  - `REJEITAR`;
  - vencimento com APROVAR atrasado ignorado e renovação;
  - produção que falha, com aviso.
- **Unitários:** `producao-audiovisual/testes/test_gateway.py` (caminho, preparo, permissões, conferência do repositório), `test_esteira.py` (prévia, ducking) e `test_worker.py` (envio e reenvio da prévia, música fora de `experimentos/`); no Java, `VideoNotificationTest`.
- **Real, sem registrar nada:** o modelo de cena rodou no Blender com o roteiro pendente do piloto. A folha de teste saiu com o banheiro, o boneco, as reações e o produto em destaque.

## Entrega do vídeo final (V12, marco 045)

- Depois do `VIDEO_APPROVED`, o pacote aparece em `GET /production-packages?status=DELIVERY`.
- O worker, no início de cada ciclo, envia o arquivo final com `PUT …/final?path=<caminho local>` (`video/mp4`, até 14 MB). O SHA-256 precisa ser igual ao do artefato `video` aprovado.
- A API guarda o arquivo em `package_final` e enfileira `NOTIFY_FINAL`. O Pombo entrega o mp4 com a legenda "✅ Vídeo final aprovado", o caminho do original e "Nada foi publicado", sem pedido de decisão.
- Acima de 14 MB, `POST …/final-local` manda só o aviso com o caminho.
- O mesmo arquivo repetido é ignorado. Outro arquivo, vídeo rejeitado ou falha dá 409.
- O WhatsApp recomprime o vídeo. A qualidade de publicação é a do arquivo local.

## Produção reprovada e reabertura

- O `--teste` já confere se a legenda cobre o rosto ou o produto (`LEGENDA_COBRE_ZONA`), usando a telemetria sem render, em cerca de 1 min no total. Antes, isso só aparecia na verificação final, depois de uns 13 min de render.
- Um `/result` `falhou` avisa o operador. `POST /production-packages/{id}/scene-retry` também reabre um pacote `PRODUCTION_FAILED`: a cena volta a `NEEDS_SCENE` com o motivo (código e mensagem da verificação). O gateway grava esse motivo em `falha_anterior.md`, e o Claude o corrige antes de qualquer outra mudança. O roteiro aprovado não muda, e a reabertura só vale enquanto a aprovação dele estiver no prazo.

## Teste real (11/12/2026, piloto "organizador de cabos")

1. O roteiro foi APROVADO pelo WhatsApp às 13:56:24 UTC.
2. O Claude real escreveu a cena em 273 s (29 turnos).
3. O render completo levou 761 s e a verificação reprovou: a legenda cobria o produto entre 5,5 e 6,8 s. O aviso chegou pelo WhatsApp.
4. Depois das correções acima, o pacote foi reaberto. O Claude subiu o produto para fora da faixa da legenda em 249 s (20 turnos).
5. O render e a verificação passaram. A prévia de 1,3 MB chegou ao WhatsApp como vídeo.
6. O vídeo foi APROVADO às 14:41:22 UTC, e o projeto ficou em `VIDEO_APPROVED`.
7. A entrega do vídeo final ainda não existia, e o operador notou que nada chegou. Depois da V12, o worker enviou o final (4,96 MB, 720×1280), e o Pombo aceitou a entrega (`NOTIFY_FINAL` DONE).

O `claude -p` usa o login do Claude Code, que hoje é a assinatura Pro. O `total_cost_usd` (US$ 1,37 e US$ 0,63) é só uma estimativa: não há cobrança por uso, mas cada cena consome o limite do plano.

## Limitações

- O custo por cena depende do Claude: o limite é de 60 turnos e 45 min, com até 2 tentativas.
- A música ainda não existe; só o encaixe técnico.
- O render completo leva cerca de 11 min; a prévia tem até 12 MB e o Pombo aceita cerca de 14 MB.
- Um vídeo rejeitado não gera nova cena automaticamente. O pacote fica `PRODUCED` e o projeto em `VIDEO_REJECTED`; refazer exige intervenção.
- A pasta de cena não é commitada pelo gateway. Versionar ou apagar fica a cargo do operador.
