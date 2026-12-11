# Contexto para o Codex: frente audiovisual (marcos 029–030, 033–035 e 037)

Atualizado em 10/12/2026, depois do merge do PR #2 na `develop`.

Resumo para quem trabalha na API, nos workers e na infraestrutura. Pelo `AGENTS.md`, **vídeo e
animação são exclusivos do Claude**. Do lado audiovisual, o Codex só precisa implementar os
endpoints abaixo e, se quiser, rodar o worker.

## Onde está

- **Tudo está na `develop`.** O PR #2 (`feature/worker-pesquisa` → `develop`) foi integrado pelo usuário em 10/12/2026 no merge `24ef897`, com os marcos 001 a 039. Antes disso, as duas branches de trabalho foram juntadas localmente (`93340b2`) e enviadas ao GitHub com as tags.
- Branches de trabalho, ambas mantidas:
  - `feature/worker-pesquisa`, na checkout principal: Codex (API, workers, infraestrutura);
  - `feature/producao-audiovisual`, no worktree `../videos-compras-afiliados-av`: Claude (vídeo e animação).
- Daqui em diante, cada branch volta para a `develop` por PR próprio, só com o que for novo. Para trazer o trabalho do outro lado, faça merge da `develop` na sua branch.
- No GitHub, integrar com **"Create a merge commit"**: "Squash" e "Rebase" recriam os commits, perdem as assinaturas e tiram as tags dos marcos da história da `develop`. Não apagar as branches depois do merge.
- A `main` continua no commit inicial; só recebe versão por branch `release/`, quando o usuário decidir.
- Os marcos 033 a 037 são da parte visual e **não mudam nada nos endpoints**:
  - 033: protagonista fixo com cotovelo e pulso articulados, além de 4 figurinos e avental;
  - 034: biblioteca de animação com fala, reações, locomoção e mãos;
  - 035: 7 cenários prontos (quarto, cozinha, escritório, sala, banheiro, garagem e parque) e 62 ativos;
  - 037: o protagonista não tem nome fixo. Cada episódio usa um apelido cômico da lista `elenco/apelidos.json`, por exemplo "Encosto de Air Fryer", ligado ao produto quando der.
- Índice legível: `blender/acervo/catalogo.json`.
- `producao-audiovisual/`:
  - `esteira/`: linha de comando `executar.py pacote.json` → `resultado.json`;
  - `worker/`: cliente da API;
  - `blender/`: biblioteca `estudio` e acervo de ativos;
  - `contrato/`: esquemas e `CONTRATO.md`;
  - `testes/`.
- Episódio-teste: `experimentos/episodio-01-cabo-curto/` (não publicado; o texto ainda depende de aprovação).
- Nada em `api/`, `worker-pesquisa/`, `compose.yaml`, `infra/` ou `scripts/` foi tocado.

## Contrato v0.2 (resumo; detalhes em `contrato/CONTRATO.md`)

- **Entrada `pacote.json`:** `versao_contrato` `"0.2"` (aceita `"0.1"`), `id`, `versao`,
  `roteiro.texto_narracao` (texto aprovado exato), `narracao` (Kokoro `pm_santa`, `pronuncia`,
  `pausas`), `censura` (`palavras`, `bipe`), `audio` (efeitos, estouro, LUFS), `visual.cena`,
  `produto` (sem preço e sem link; cada afirmação precisa de fonte), `montagem`, `saida`.
- **Saída `resultado.json`:**
  - `status` `concluido`, `parcial` ou `falhou`;
  - `etapas[]`;
  - `artefatos` com caminho local, tipo, bytes e SHA-256;
  - `metadados`;
  - `erros[]` com `codigo`.
- **Pacotes vindos da API:** `visual.cena` e `narracao.arquivo` são **relativos à raiz do
  repositório** e precisam ficar em `experimentos/`. O worker recusa outro caminho com
  `CENA_FORA_DO_REPOSITORIO`.

### Apelido e pronúncia no pacote (marco 037)

Quem montar o pacote do roteiro deve:
- usar no texto um apelido de `elenco/apelidos.json`, com o `artigo` indicado ("o Encosto de Air Fryer", "a Alma Penada do Serasa"). A escolha do apelido é do usuário, junto com o texto;
- copiar o campo `pronuncia` desse apelido para `narracao.pronuncia`. Sem isso, o Kokoro lê "Air Fryer", "Wi-Fi", "Bluetooth" e "Poltergeist" errado;
- escrever números por extenso ("Oito Minutos"); o Kokoro exige;
- não usar sem confirmar os apelidos com `cautela` (Tranca-Rua é entidade religiosa; Serasa, Atacadão e Poupatempo são marcas ou serviço público).

Para o piloto "organizar cabos da mesa", o cenário pronto que combina é `escritorio` (`visual.cena` continua sendo um `.py` em `experimentos/`, escrito pelo Claude).

## API de produção (implementada pelo Codex)

O Codex implementou a proposta nos marcos 031 e 032 (commit `2a1f7dd`):
- `POST /api/v1/projects/{project}/script-approval` recebe o `pacote.json` inteiro, valida e grava na tabela `production_package` (migração `V8`), abrindo um pedido de aprovação `SCRIPT` de 10 h e o aviso pelo Pombo;
- a validação recusa `link` ou `preco` em `produto`, afirmação sem `fontes`, texto com `http` ou acima de 1.400 caracteres e `visual.cena` fora de `experimentos/` ou sem `.py`;
- o projeto precisa estar em `LINK_APPROVED`, `WAITING_SCRIPT_APPROVAL` ou `SCRIPT_APPROVED`; cada envio cria uma versão nova e imutável.

**O worker audiovisual ainda não rodou contra a API real.** Antes de ligá-lo, rode-o com `--uma-vez` contra ela. Se houver divergência com `testes/api_falsa.py`, avise o Claude para ajustar o worker.

Mesmo padrão do worker de pesquisa: `http://127.0.0.1:8085`, `Authorization: Bearer <ARARA_API_TOKEN>`.

| Rota | Entrada | Saída |
|---|---|---|
| `GET /api/v1/production-packages?status=APPROVED&limit=1` | — | `{"items":[{"id":uuid,"version":n,"status":"APPROVED"}]}` |
| `POST /api/v1/production-packages/{id}/claim` | `{"workerId","leaseSeconds":1800}`, `Idempotency-Key` | `200 {"id","version","status":"IN_PRODUCTION","leaseId","leaseExpiresAt","package":{…pacote.json…}}` · `409` se já reservado · `404` |
| `POST /api/v1/production-packages/{id}/heartbeat` | `{"leaseId"}` | `200 {"leaseExpiresAt"}` · `409` se o lease foi perdido |
| `POST /api/v1/production-packages/{id}/result` | `{"leaseId","result":{…resultado.json…}}`, `Idempotency-Key` | `200 {"id","status"}`; a mesma chave devolve a mesma resposta · `409` se o lease foi perdido |

**Estados:**
- transições: `APPROVED` → `IN_PRODUCTION` → `PRODUCED`, `PRODUCED_PARTIAL` ou `PRODUCTION_FAILED`;
- se o lease vencer sem heartbeat, o pacote volta para `APPROVED`;
- só aceitar `claim` com a aprovação ainda válida (a regra de 10 h e o vencimento efetivo já existem na API).

A API **não recebe vídeo**. Os artefatos ficam na máquina do worker (`~/arara-producao/<id>-v<versão>/saida/`)
e a API guarda só os caminhos e os SHA-256. A revisão humana e a publicação são outra frente.

## Agente de roteiro (marco 042, branch `feature/agente-roteiro`)

O usuário liberou o Claude para trabalhar na API, no worker Python e na documentação desta etapa.

- **Criação da tarefa:** o LINK aprovado cria uma `script_task` (migração V10) na mesma transação.
- **Geração:** o agente `worker-pesquisa/arara_pesquisa/roteiro` reserva a tarefa, gera falas com o Lumi, valida e envia em `POST /script-tasks/{id}/proposal`. Essa rota reaproveita o caminho do `script-approval`.
- **Pacotes do agente:**
  - nascem com `scene_status=NEEDS_SCENE`;
  - o worker audiovisual só os vê depois de `POST /production-packages/{id}/scene`, um passo manual do Claude;
  - o claim leva `visual.cena_sha256`.
- **O que não mudou:** a decisão continua sendo só o callback autorizado do Pombo.
- **Mais detalhes:** rotas, estados, consistência, comandos e o teste real preparado estão em `docs/arquitetura/agente-roteiro.md`.

## Episódio autônomo (marco 044, branch `feature/episodio-autonomo`)

- **Gateway de cena** (`producao-audiovisual/gateway/`):
  - pega pacotes `NEEDS_SCENE` com aprovação válida e chama o Claude em `claude -p` com permissões fechadas (só escreve em `experimentos/roteiros/<tarefa>/`);
  - confere o repositório, roda o `--teste` e registra o hash;
  - na 2ª falha, a API avisa pelo WhatsApp (`NOTIFY_ALERT`).
- **Esteira:** gera a prévia 360×640 (artefato `previa`) e já aceita `audio.musica` opcional, com ducking. Ainda não há música no acervo.
- **Worker:** manda a prévia em `PUT /production-packages/{id}/preview`. A API (V11) abre o pedido `VIDEO` e o Pombo envia o mp4 pelo WhatsApp. A decisão leva a `VIDEO_APPROVED` ou `VIDEO_REJECTED`.
- **Mais detalhes:** `docs/arquitetura/episodio-autonomo.md`.

## Como testar sem a API real

```bash
python3 -m unittest discover -s producao-audiovisual/testes -v          # 48 testes (8 do worker, com API falsa)
python3 producao-audiovisual/testes/api_falsa.py --porta 8095 --token $(python3 -c 'print("k"*40)') --pacote <pacote.json com cena relativa à raiz>
ARARA_API_TOKEN=$(python3 -c 'print("k"*40)') python3 producao-audiovisual/worker/worker.py --uma-vez --api http://127.0.0.1:8095 -- --teste
```

`testes/api_falsa.py` é a especificação executável dos endpoints: estado em memória, 409,
idempotência e um 503 simulado. Se a API real divergir dela, avise o Claude para ajustar o
worker, que fica do lado audiovisual.

## Como o worker deve rodar

- Fora do Compose, porque precisa da GPU (RX 580, EEVEE), do Blender 5.2, do `.venv-kokoro` e de
  `modelos/` locais.
- Faz uma execução por vez. Um episódio leva cerca de 10 a 12 min.
- `worker/arara-audiovisual.service` é uma unidade `systemd --user` **documentada e não
  instalada**; instalar só com autorização.
- O token vai em `~/.config/arara/audiovisual.env` (modo 600), nunca no Git.

## Divisão de trabalho

| Codex | Claude |
|---|---|
| Endpoints e estados acima, persistência, migração e testes Java | Esteira, cenas, animação, render, áudio, legendas e worker audiovisual |
| Fluxo de aprovação que gera o `package` | Ajustes no contrato quando a API pedir |
| Compose, infraestrutura e Pombo | Nada disso |
| Narração de teste em WAV avulso (Kokoro), se quiser | Integrar o áudio no vídeo |

## Pendências conhecidas

- Piloto "organizar cabos da mesa": tema e produto aprovados pelo WhatsApp (marcos 036 e 038). Faltam a verificação da oferta na Shopee (marco 039 caiu em revisão manual), o link e o roteiro. Com o roteiro e o apelido aprovados, o Claude escreve a cena e o pacote segue pela `script-approval`.
- Primeira execução do worker audiovisual contra a API real (`--uma-vez`).
- Agente de roteiro (042): no teste real de 11/12/2026, o roteiro chegou ao WhatsApp (pedido `fe8a8056`, aguardando decisão). O Lumi 4B gera texto fraco.
- Episódio autônomo (044): ainda não foi testado com o Claude real nem com a prévia no WhatsApp real. As unidades `arara-cena` e `arara-audiovisual` não estão instaladas.
- A tag `marco-038-aprovacao-produto` só existe na máquina local; enviar ao GitHub se for o caso.
- O GitHub mostra os commits como "Unverified" até a chave SSH ser cadastrada como chave de assinatura (ver `docs/arquitetura/fase-0.md`).
- Termos: ver `TERMOS.md`. Há risco residual na licença dos voicepacks do Kokoro, e o rótulo de
  IA e a identificação de publicidade ficam para a etapa de publicação.
- O FilmCraft é opcional e instalado no nível do usuário (`ferramentas/filmcraft/`). Sem ele, a
  montagem fica só no FFmpeg.
