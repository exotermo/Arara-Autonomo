# Contexto para o Codex: frente audiovisual (marcos 029–030 e 033–035)

Resumo para quem trabalha na API, nos workers e na infraestrutura. Pelo `AGENTS.md`, **vídeo e
animação são exclusivos do Claude**. Do lado audiovisual, o Codex só precisa implementar os
endpoints abaixo e, se quiser, rodar o worker.

## Onde está

- Branch `feature/producao-audiovisual` (worktree `../videos-compras-afiliados-av`), marcos 029, 030 e 033 a 035. Sem push.
- Os marcos 033 a 035 são só da parte visual e **não mudam nada para a API**:
  - 033: protagonista fixo com cotovelo e pulso articulados, além de 4 figurinos e avental;
  - 034: biblioteca de animação com fala, reações, locomoção e mãos;
  - 035: 7 cenários prontos e 62 ativos.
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

## O que a API precisa ter

A especificação original, que serviu de proposta, está abaixo. O Codex implementou a aprovação de roteiro e as reservas de produção nos marcos 031 e 032 (commit `2a1f7dd`). Antes de ligar o worker na API real, rode-o com `--uma-vez` contra ela. Se houver divergência com `worker/api_falsa.py`, avise o Claude para ajustar o worker.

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

Ainda falta decidir:
- **quem gera o `package`**: a aprovação do roteiro, que hoje não existe para vídeo;
- **onde ele fica**: tabela própria ou JSON na aprovação;
- **como versionar**: `version` cresce a cada mudança aprovada.

A API **não recebe vídeo**. Os artefatos ficam na máquina do worker (`~/arara-producao/<id>-v<versão>/saida/`)
e a API guarda só os caminhos e os SHA-256. A revisão humana e a publicação são outra frente.

## Como testar sem a API real

```bash
python3 -m unittest discover -s producao-audiovisual/testes -v          # 25 testes (8 do worker, com API falsa)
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

- Endpoints (Codex) e a geração do `package` a partir da aprovação.
- Termos: ver `TERMOS.md`. Há risco residual na licença dos voicepacks do Kokoro, e o rótulo de
  IA e a identificação de publicidade ficam para a etapa de publicação.
- O FilmCraft é opcional e instalado no nível do usuário (`ferramentas/filmcraft/`). Sem ele, a
  montagem fica só no FFmpeg.
