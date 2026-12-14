# Contrato Arara → esteira audiovisual (v0.3)

Mudanças da v0.3 (narrador e personagem):
- `roteiro.beats[]` ganha `quem` (`narrador` | `personagem`), `acao` (o que o personagem faz) e `mostra_produto`
  (1 ou 2 falas, nunca a primeira). Os `trecho` dos beats, em ordem, reproduzem `roteiro.texto_narracao`
  (senão `FALAS_DIVERGEM`).
- `narracao.vozes`: `{"narrador": "pm_alex", "personagem": "pm_santa"}`. Cada fala é sintetizada com a voz de quem
  fala (só com `motor: kokoro`, senão `NARRACAO_MOTOR`); `palavras.json` marca `quem` em cada palavra.
- `roteiro.premissa` e `produto.visual` (aparência e uso do produto, para a cena modelá-lo).
- Boca: os visemas só se aplicam às palavras do personagem; fora delas a boca fica fechada.
- Legenda: estilo `Fala` (narrador, como antes) e `Personagem` (caixa amarela, texto escuro, palavra falada em
  vermelho); um bloco de legenda nunca mistura as duas vozes.
- Novas reprovações da cena no `--teste` e na verificação: `INTERPENETRACAO` e `PRODUTO_ILEGIVEL` (tabela abaixo).

Pacotes `0.1` e `0.2` continuam aceitos, com uma voz e um estilo de legenda.

Mudanças da v0.2: `narracao.pausas`, `censura.bipe` (bipe parcial), `montagem.destaque_filmcraft`
e a seção **API** (worker audiovisual consultando a API). Pacotes `0.1` continuam aceitos.

## Estado: o que é proposta e o que funciona

| | Situação |
|---|---|
| Formato de entrada `pacote.json` (`pacote.schema.json`) | **Proposto**, mas já é lido e validado por `esteira/pacote.py` |
| Formato de saída `resultado.json` (`resultado.schema.json`) | **Proposto**, mas já é gravado por `esteira/executar.py` |
| Execução local pela linha de comando | **Funciona e foi testada** (episódio 01, de ponta a ponta) |
| Worker audiovisual (`worker/worker.py`) | **Funciona contra a API falsa** (`testes/api_falsa.py`, 8 testes + 1 execução de ponta a ponta com `--teste`) |
| Endpoints `production-packages` na API Java | **Não existem ainda.** Proposta abaixo, para o Codex implementar. Nada em `api/`, `worker-pesquisa/`, Compose ou infraestrutura foi alterado |
| Pacote gerado pelo agente de roteiro (marco 042) | **Funciona em teste isolado.** Traz `roteiro.apelido`, `cenario`, `referencias`, `ressalvas`, `beats[].trecho`, `visual.preparo` e `geracao`. A cena (`experimentos/roteiros/<tarefa>/cena.py`) **ainda é escrita pelo Claude**: a API só libera o pacote ao worker depois de `POST /production-packages/{id}/scene`, e o claim leva `visual.cena_sha256`, que o worker confere (`CENA_ALTERADA`). Ver `docs/arquitetura/agente-roteiro.md` |
| Aprovação e publicação | **Fora da esteira.** Ela só lê a referência de aprovação e nunca publica nem envia mensagens |
| Validação por JSON Schema completo | **Não é feita.** O validador mínimo em Python cobre os campos obrigatórios e as regras de conteúdo, e o `.schema.json` documenta o resto |

## Como o Arara chamaria (proposta)

1. A frente de aprovação gera o pacote aprovado: roteiro exato, voz, palavras censuradas,
   efeitos e cena visual. Ele vai para uma pasta de trabalho.
2. Um processo local (worker futuro, ou um humano) roda:

   ```bash
   python3 producao-audiovisual/esteira/executar.py <pasta>/pacote.json            # completo
   python3 producao-audiovisual/esteira/executar.py <pasta>/pacote.json --teste    # só quadros de teste
   ```
3. Ao terminar, lê `<saida>/resultado.json`. O código de saída é 0 quando o status fica em
   `concluido` ou `parcial`, e 1 em `falhou`.
4. O vídeo (`artefatos.video`) e a folha de conferência (`artefatos.conferencia`) seguem para a
   revisão humana. A publicação só acontece depois, em outra frente e com autorização.

A esteira é síncrona e de longa duração: o episódio 01 leva cerca de 10 min neste PC (render de 9 min). Um
worker futuro deve rodá-la como processo separado com tempo limite, uma execução por vez
(GPU e disco são o gargalo), e acompanhar `resultado.json`, que é regravado a cada etapa.

## Entrada: `pacote.json`

Esquema comentado: `pacote.schema.json`. Exemplo: `exemplo-pacote.json`. Caso real:
`experimentos/episodio-01-cabo-curto/pacote.json`.

Campos essenciais:
- `id`, `versao`, `versao_contrato: "0.3"` (aceita `"0.1"` e `"0.2"`)
- `roteiro.texto_narracao`: o texto aprovado, exato. Palavrões só entram se estiverem aqui.
- `visual.cena`: script Blender do episódio. Por enquanto cada episódio tem o seu, montado com a
  biblioteca `blender/estudio`. Um gerador de cena a partir de beats ainda não existe.

- `narracao.pausas` (novo): `[{"apos": "contorcionista", "segundos": 1.0}, {"apos": "cama", "n": 1, "segundos": 1.0}]`.
  O silêncio entra depois da palavra (ocorrência `n`, contando de 0) sem ressintetizar a voz, e os
  tempos seguintes são deslocados (0 < segundos ≤ 5).
- `censura.bipe` (novo): `{"modo": "parcial", "de": 0.28, "ate": 0.55, "db": -16}`. No modo `parcial` só o
  miolo da palavra é silenciado e bipado ("ca-BIP-lho"); no modo `inteiro`, a palavra toda. O bipe é somado depois do
  estouro, para não saturar.
- `montagem.destaque_filmcraft` (novo): `"graficos"` (padrão: texto nativo do FilmCraft com a
  palavra falada em amarelo) ou `"bloco"` (SRT simples).
- Pacotes que chegam **pela API**: `visual.cena` e `narracao.arquivo` são relativos à raiz do
  repositório e precisam estar em `experimentos/`. O worker recusa outros caminhos
  (`CENA_FORA_DO_REPOSITORIO`) e decide sozinho a pasta de saída.

Regras que o validador impõe, com o código de erro de cada uma:

| Código | Regra |
|---|---|
| `VOZ_PROIBIDA` | Nenhuma voz da Microsoft ou do Azure |
| `PRODUTO_CAMPO_PROIBIDO` | O pacote não traz preço nem link |
| `AFIRMACAO_SEM_FONTE` | Toda afirmação sobre o produto precisa de fonte |
| `LINK_NO_ROTEIRO` | Nenhum link na narração |
| `FORMATO` | O vídeo é 9:16 |
| `VERSAO_CONTRATO` | A versão do contrato bate |
| `CENA_INEXISTENTE` | O script de cena existe |
| `PAUSA_INVALIDA` | Pausa com `apos` e 0 < `segundos` ≤ 5 |
| `BIPE_MODO` / `BIPE_FAIXA` | Bipe `parcial` ou `inteiro`, com 0 ≤ `de` < `ate` ≤ 1 |
| `MONTAGEM_DESTAQUE` | `destaque_filmcraft` é `graficos` ou `bloco` |
| `FALAS_DIVERGEM` | (0.3) Os trechos dos beats, em ordem, formam o texto da narração |
| `NARRACAO_MOTOR` | (0.3) Duas vozes só com o Kokoro |
| `INTERPENETRACAO` (cena) | Antebraço, mão ou dedos não entram mais de 1,5–2,5 cm no tronco ou na cabeça (telemetria BVH a cada 2 quadros) |
| `PRODUTO_ILEGIVEL` (cena) | Na fala com `mostra_produto`, o produto ocupa ≥ 2,5% do quadro por ≥ 1,5 s, não tapa a boca enquanto o personagem fala e não some de quadro (≥ 0,5 s) depois de mostrado |
| `CENA_ALTERADA` (worker) | A cena tem o SHA-256 registrado na API (`visual.cena_sha256`) |

## Saída: `resultado.json`

```json
{
 "versao_contrato": "0.1", "pacote_id": "episodio-01-cabo-curto", "pacote_versao": 1,
 "status": "concluido",
 "etapas": [{"nome": "narracao", "status": "ok", "duracao_s": 5.8, "detalhes": {...}}, ...],
 "artefatos": {"video": {"caminho": ".../episodio-01-cabo-curto.mp4", "tipo": "video/mp4",
                          "bytes": 8671075, "sha256": "..."}, "conferencia": {...}, "relatorio": {...}},
 "metadados": {"duracao_s": 13.67, "resolucao": [720, 1280], "fps": 24, "quadros": 328,
               "lufs": -16.0, "pico_dbtp": -5.6, "codec_video": "h264", "codec_audio": "aac"},
 "erros": []
}
```

Em caso de falha, `erros[]` traz `etapa`, `codigo`, `mensagem` e `rastro`, e as etapas
seguintes não rodam. Os artefatos produzidos até ali continuam listados.

Etapas, em ordem: `narracao` → `trilha` → `legendas` → `teste` → `render` → `montagem` →
`verificacao`. A etapa `teste` só roda com `--teste`. Com `--etapas a,b`, só as etapas indicadas
rodam, reaproveitando os arquivos já gerados.

## API: worker audiovisual consulta pacotes aprovados (proposta para o Codex)

Mesmo padrão do worker de pesquisa: `http://127.0.0.1:8085`, `Authorization: Bearer $ARARA_API_TOKEN`
(token ≥ 32 caracteres), JSON em camelCase no envelope. O conteúdo de `package` e de `result` segue
os esquemas deste diretório (snake_case, como hoje). O worker nunca publica nem envia mensagens:
o vídeo fica local, e a API recebe só os caminhos e os SHA-256.

| Método e rota | Corpo | Respostas |
|---|---|---|
| `GET /api/v1/production-packages?status=APPROVED&limit=1` | — | `200 {"items": [{"id": uuid, "version": n, "status": "APPROVED"}]}` |
| `POST /api/v1/production-packages/{id}/claim` | `{"workerId": str, "leaseSeconds": 1800}` + `Idempotency-Key` | `200 {"id", "version", "status": "IN_PRODUCTION", "leaseId", "leaseExpiresAt", "package": {pacote.json}}`; `409` se já reservado; `404` |
| `POST /api/v1/production-packages/{id}/heartbeat` | `{"leaseId"}` | `200 {"leaseExpiresAt"}`; `409` se o lease foi perdido ou expirou |
| `POST /api/v1/production-packages/{id}/result` | `{"leaseId", "result": {resultado.json}}` + `Idempotency-Key` | `200 {"id", "status"}`; a mesma chave repetida devolve a mesma resposta; `409` se o lease foi perdido |
| `PUT /api/v1/production-packages/{id}/preview` | bytes do `artefatos.previa` (`Content-Type: video/mp4`, até 14 MB) | `200 {"id", "approvalId", "previewSha256", "replayed"}`; abre a aprovação `VIDEO` e manda a prévia pelo WhatsApp; o mesmo arquivo repetido devolve o mesmo pedido; `409` se outro arquivo ou se o projeto mudou |

Estados sugeridos: `APPROVED` → (claim) `IN_PRODUCTION` → (result) `PRODUCED` (status `concluido`),
`PRODUCED_PARTIAL` (`parcial`) ou `PRODUCTION_FAILED` (`falhou`). Se o lease vencer sem
heartbeat, o pacote volta para `APPROVED`. Um pacote só pode ser reservado enquanto a aprovação
estiver válida: a API já expira aprovações em 10 h, e o vencimento efetivo continua valendo.

Comportamento do worker (`worker/worker.py`):
1. consulta a lista;
2. reserva o primeiro pacote (um `409` é ignorado);
3. grava `~/arara-producao/<id>-v<versão>/pacote.json` com os caminhos resolvidos;
4. roda `executar.py` como subprocesso, com tempo limite, enviando heartbeat a cada `lease/3`;
5. envia `resultado.json`, repetindo em erro de rede ou 5xx com a mesma `Idempotency-Key`
   (`result-<id>-v<versão>-<leaseId>`).
6. se o status for `concluido`, envia a prévia (`PUT …/preview`) e grava `previa_enviada.json`; se a API
   estiver fora, tenta de novo no ciclo seguinte. Ver `docs/arquitetura/episodio-autonomo.md`.

Se a esteira morrer sem resultado, ele envia `status: falhou` com o código `SEM_RESULTADO` e o fim
do log. Com o lease perdido, a esteira é interrompida e o resultado fica só local.

Teste local, sem a API real:

```bash
python3 producao-audiovisual/testes/api_falsa.py --porta 8095 --token $(python3 -c 'print("k"*40)') --pacote <pacote com cena relativa à raiz>
ARARA_API_TOKEN=$(python3 -c 'print("k"*40)') python3 producao-audiovisual/worker/worker.py --uma-vez --api http://127.0.0.1:8095 -- --teste
```

## Próximos passos para virar integração

1. Codex: implementar os 4 endpoints acima na API (com persistência do lease e do resultado).
2. Rodar o worker como serviço do usuário (`worker/arara-audiovisual.service`, documentado e não
   instalado), fora do Compose, porque precisa da GPU e do Blender locais.
3. Trocar o validador mínimo por `jsonschema`, se a dependência for aceita.
4. Gerar a cena a partir de beats. O cenário já sai do acervo (`cenario.json` + `blender/acervo`);
   falta a animação por beats.
