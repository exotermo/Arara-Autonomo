# Agente de roteiro (marco 042)

Estado em 11/12/2026: **funciona em teste isolado**, com PostgreSQL descartável e Pombo simulado. O Lumi foi testado de duas formas: simulado em todos os cenários e real em um projeto fictício.

**Ainda não houve teste pelo WhatsApp real.** A cena de cada episódio **continua manual** e é escrita pelo Claude. Ainda não existe gerador de cena a partir de beats.

## Fluxo

```
LINK aprovado (callback do Pombo)
  └─ mesma transação: script_task PENDING (uma por projeto e versão)
agente Python (--uma-vez ou laço)
  └─ claim com lease ─ contexto pela API (tema, produto atual, fontes numeradas)
  └─ Lumi local ─ proposta só de dados ─ validação
  └─ POST proposal ─ API valida de novo e chama o mesmo caminho do script-approval
        → production_package (scene_status = NEEDS_SCENE) + aprovação SCRIPT + aviso ao Pombo
operador no WhatsApp: APROVAR <id> ou REJEITAR <id> (só o callback autorizado decide)
Claude escreve experimentos/roteiros/<tarefa>/cena.py e registra o hash (POST /scene)
  └─ scene_status = READY → aparece para o worker audiovisual
worker audiovisual: claim ─ confere cena_sha256 ─ produz ─ result
```

### Divisão do trabalho

**Java** cuida de:
- fila;
- lease;
- idempotência;
- conferência de que a base aprovada ainda vale;
- auditoria;
- validação final;
- pedido de aprovação.

**Python** cuida de:
- chamar o Lumi;
- validar a resposta;
- montar o pacote a partir de recursos confiáveis.

O worker nunca acessa o PostgreSQL.

### O que o Lumi decide e o que o código decide

| O Lumi propõe | O código decide |
|---|---|
| título interno | modelo de pacote (`producao-audiovisual/contrato/modelo-pacote-roteiro.json`): voz `pm_santa`, áudio, formato e montagem |
| falas (texto e cena) | âncoras dos beats: a primeira palavra de quatro letras de cada fala |
| apelido da lista (embaralhada de forma estável por tarefa) | artigo e pronúncia, copiados do `elenco/apelidos.json` |
| cenário e ativos do acervo | descarte de ativos fora do acervo, com ressalva |
| afirmações com números de fonte | troca de cada número pela URL registrada no projeto |
| palavrões | bipe só para a lista fechada `palavroes`. Um palavrão da lista que aparece no texto entra no bipe mesmo que o Lumi não o tenha listado |
| ressalvas | ressalvas automáticas: cautela do apelido, nomes próprios, artigo fora do lugar e termos comerciais ou absolutos |

O caminho `visual.cena` é reservado pelo código: `experimentos/roteiros/<tarefa>/cena.py`. **Nada do que o modelo escreve é executado.**

O tema, o nome do produto e os títulos das fontes vão ao Lumi como dados, dentro de um JSON, com a instrução de ignorar ordens contidas neles. As URLs não são mostradas ao modelo.

### Formato v2: narrador e personagem (marco 050, contrato 0.3)

O Lumi passa a escrever **falas com quem fala**, em vez de um texto de voz única:

```json
{"titulo", "premissa", "apelido", "cenario", "produto_visual",
 "falas": [{"quem": "narrador|personagem", "texto": "...", "acao": "o que ele faz", "mostra_produto": false}],
 "referencias", "afirmacoes", "censura", "ressalvas"}
```

- **Narrador** comenta em terceira pessoa (voz `pm_alex`). **Personagem** fala curto, em primeira pessoa, até 90
  caracteres (voz `pm_santa`).
- Estrutura: o problema aparece → tentativa desastrada → o produto aparece e resolve (`mostra_produto`) → piada final.
- O prompt traz um exemplo completo (few-shot). Para um modelo de 4B, é a alavanca mais forte.
- Recusado pelo código: sem as duas vozes ou com menos de 4 falas; `mostra_produto` fora de 1–2 falas ou na primeira;
  apelido com `tema` que não tem a ver com o produto ou o tema; o nome do produto (núcleo) ausente das falas;
  `premissa` ou `produto_visual` vazios.
- Termos raciais ou ofensivos (ex.: "negão", "macaco", "viado") **não são recusados**: viram ressalva para o operador
  decidir, porque podem derrubar o vídeo ou a monetização.
- **Revisor**: uma segunda chamada ao Lumi dá nota de 1 a 5 para a coerência (apelido, produto resolvendo o problema,
  piada). Abaixo de 4, a proposta volta ao Lumi com o motivo (até 3 tentativas); na última, a melhor segue com a
  ressalva "Nota de coerência baixa". Revisor quebrado vira ressalva, não falha.
- A mensagem de aprovação no WhatsApp mostra a premissa, cada fala com 🎙️ Narrador ou 🗣️ Personagem, o
  `[mostra o produto]`, o produto na tela e a nota do revisor.

### Regras recusadas pelo validador

O validador recusa o texto, o que leva a uma nova tentativa, em qualquer destes casos:
- narração com mais de 1.400 caracteres;
- algarismos (números devem vir por extenso);
- preço (`R$`, `reais`, `centavos`);
- link ou domínio;
- apelido fora da lista, ausente do texto, ou mais de um apelido no texto;
- cenário fora do acervo;
- afirmação sem fonte da base.

A API confere de novo:
- os números por extenso;
- o preço;
- o apelido;
- os beats;
- o caminho da cena;
- se cada URL citada veio da base do projeto;
- as regras do contrato (`validateContent`).

## Consistência

| Situação | Comportamento |
|---|---|
| Mesma tarefa pedida de novo | `UNIQUE(project_id, project_version)`. `POST /projects/{id}/script-tasks` devolve a mesma, com `replayed: true` |
| Dois workers ao mesmo tempo | `FOR UPDATE SKIP LOCKED`: um recebe a tarefa e o outro recebe 204 |
| Lumi desligado | Falha `LUMI_INDISPONIVEL`. A tarefa volta para `PENDING` com espera crescente: 30 s, 60 s… até 15 min |
| Lumi responde lixo | Duas chamadas por reserva e depois `LUMI_RESPOSTA_INVALIDA`, que também volta com espera crescente |
| Tentativas esgotadas (5) | `FAILED`. O operador repete com `POST /script-tasks/{id}/retry` |
| Lease vencido | Outro worker reserva a tarefa, que conta mais uma tentativa. O lease antigo não envia nada (409) |
| Produto, versão ou etapa mudou durante a geração | A proposta recebe 409 `SUPERSEDED`. Nada é gravado e a tarefa fica `SUPERSEDED` |
| Resposta perdida depois de gravar | A mesma `Idempotency-Key` com o mesmo corpo devolve o mesmo pacote e a mesma aprovação. Corpo diferente recebe 409. Uma tarefa `SUBMITTED` nunca volta à fila |
| Rejeição | O projeto fica `REJECTED` (regra atual da API para qualquer etapa) e a tarefa aparece como `SCRIPT_REJECTED`. Para gerar de novo, é preciso um projeto novo |
| Vencimento (10 h) | A tarefa aparece como `SCRIPT_EXPIRED`. `POST /projects/{id}/script-tasks` cria outra tarefa na versão seguinte. Um `APROVAR` atrasado do pedido antigo é ignorado |

Eventos registrados em `audit_event`:
- `SCRIPT_TASK_CREATED`, `_SUPERSEDED`, `_RETRY_SCHEDULED`, `_FAILED`, `_RETRIED` e `_SUBMITTED`;
- `SCRIPT_APPROVAL_REQUESTED`;
- `SCENE_READY`.

## Rotas novas

Todas usam `Authorization: Bearer $ARARA_API_TOKEN`.

| Rota | Uso |
|---|---|
| `POST /api/v1/projects/{id}/script-tasks` | Cria ou devolve a tarefa da versão atual: 201 se nova, 200 se já existia, 409 se não há base |
| `GET /api/v1/projects/{id}/script-tasks` · `GET /api/v1/script-tasks/{id}` | Visão do operador: `effective_status`, tentativas, último erro, pacote, aprovação e cena |
| `POST /api/v1/script-tasks/claim` `{workerId, leaseSeconds 60..3600}` | Reserva e devolve o contexto; 204 se não há tarefa |
| `POST /api/v1/script-tasks/{id}/heartbeat` `{leaseId}` | Renova o lease; 409 se ele foi perdido |
| `POST /api/v1/script-tasks/{id}/proposal` `{leaseId, package}` + `Idempotency-Key` | Cria o pacote e o pedido SCRIPT: 201 se novo, 200 se repetido, 400 se recusado, 409 se a base mudou ou o lease foi perdido |
| `POST /api/v1/script-tasks/{id}/failure` `{leaseId, code, message, retryable}` | Registra a falha e agenda nova tentativa |
| `POST /api/v1/script-tasks/{id}/retry` | Operador: `FAILED` volta para `PENDING` |
| `GET /api/v1/production-packages?status=NEEDS_SCENE` | Pacotes aprovados esperando cena |
| `GET /api/v1/production-packages/{id}` | Pacote, estado da aprovação e da cena |
| `POST /api/v1/production-packages/{id}/scene` `{path, sha256}` | Claude registra a cena; o pacote passa a aparecer em `status=APPROVED` |

`GET /production-packages?status=APPROVED` só lista pacotes com a cena pronta. No claim, a API acrescenta `visual.cena_sha256`, e o worker audiovisual recusa outra cena com `CENA_ALTERADA`.

## Executar

Primeiro ligue o Lumi. O roteiro precisa de contexto maior que o da análise de tendências:

```bash
read -rsp 'Token local do Lumi (>= 32): ' LUMI_API_TOKEN; echo; export LUMI_API_TOKEN
LUMI_CTX=8192 LUMI_THREADS=12 ./scripts/iniciar-lumi.sh
```

Em outro terminal, na raiz do repositório:

```bash
read -rsp 'Token da API Arara: ' ARARA_API_TOKEN; echo; export ARARA_API_TOKEN
read -rsp 'Token do Lumi (o mesmo): ' LUMI_API_TOKEN; echo; export LUMI_API_TOKEN
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.roteiro --uma-vez      # uma tarefa e sai
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.roteiro                # laço (ROTEIRO_INTERVALO_S)
```

O código de saída é:
- 0: enviada, sem tarefa ou base trocada;
- 2: falha registrada (a API agenda nova tentativa);
- 3: lease perdido.

Variáveis de ambiente:

| Variável | Padrão |
|---|---|
| `ARARA_API_URL` | `http://127.0.0.1:8085` |
| `LUMI_URL` | `http://127.0.0.1:8088` |
| `LUMI_MODEL` | `lumi-4b` |
| `LUMI_TIMEOUT_S` | `600` |
| `ROTEIRO_LEASE_S` | `900` |
| `ROTEIRO_INTERVALO_S` | `60` |
| `ROTEIRO_WORKER_ID` | host e pid |

Os tokens nunca são impressos.

Cena, um passo do Claude:

```bash
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.roteiro.cena pendentes
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.roteiro.cena mostrar <pacote>
# o Claude escreve experimentos/roteiros/<tarefa>/cena.py a partir de beats, cenário e referências, e confere quadros de teste
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.roteiro.cena pronta <pacote>
```

## Testes

```bash
python3 -m unittest discover -s worker-pesquisa/tests                      # inclui test_roteiro (18)
mvn -f api/pom.xml test                                                     # inclui ScriptNotificationTest
python3 api/tests/script_task_lifecycle.py                                  # Docker, porta 18087; Lumi e Pombo simulados
ARARA_TEST_REAL_LUMI=1 python3 api/tests/script_task_lifecycle.py           # + Lumi real (LUMI_API_TOKEN no ambiente)
```

O teste de ciclo de vida cobre três cenários:
1. **Fluxo completo:** a tarefa nasce com o link aprovado. Passa pelo Lumi desligado e pela resposta inválida até chegar à proposta. A mensagem mostra o texto integral e o apelido. Depois vêm a aprovação pelo callback, a cena pendente invisível ao worker audiovisual, o registro da cena e o claim com o hash.
2. **Consistência:**
   - concorrência entre workers;
   - lease vencido;
   - produto trocado durante a geração;
   - fonte fora da base;
   - número em algarismo;
   - repetição idempotente;
   - rejeição.
3. **Falhas e vencimento:** falha esgotada, nova tentativa pelo operador, vencimento e nova geração. O `APROVAR` atrasado é ignorado.

### Lumi real (11/12/2026, CPU, 12 threads, contexto 8192)

**Desempenho e taxa de validação:**
- cada chamada levou de 50 a 110 s;
- sem o novo formato de falas, nenhuma de duas rodadas passou na validação;
- com as falas, duas de três rodadas diretas passaram, e o ciclo completo passou na primeira rodada, em 98 s.

**A qualidade do texto é fraca:**
- frases confusas;
- artigo depois do apelido;
- cenário que não combina com o tema;
- afirmações genéricas;
- uma vez, um nome de pessoa real.

Por isso entraram as ressalvas automáticas de nomes próprios e de artigo fora do lugar.

**Conclusão:** o Lumi 4B serve para testar o encanamento. Para roteiro publicável, a proposta precisa de revisão humana cuidadosa ou de outro modelo. A aprovação pelo WhatsApp é justamente esse filtro.

No fim do teste, o Lumi foi **desligado**.

## Teste real pelo WhatsApp (preparado, não executado)

O projeto piloto `6f0826e7…` estava em `PRODUCT_APPROVED`, versão 2, conferido no banco em 11/12/2026. **Ainda não tem link.**

1. Fazer backup do banco `arara-dev`. Depois, reconstruir a API, o que aplica a migração V10, aditiva:
   `docker compose -p arara-dev --profile callback up -d --build api`.
2. Cadastrar o link do produto (`POST /projects/{id}/affiliate-link`) e aprovar pelo WhatsApp. A tarefa de roteiro nasce nessa aprovação.

   Para um projeto que já estava em `LINK_APPROVED` antes da V10, use `POST /projects/{id}/script-tasks`.
3. Ligar o Lumi e rodar `python3 -m arara_pesquisa.roteiro --uma-vez`.
4. Ler o roteiro no WhatsApp e decidir com `APROVAR` ou `REJEITAR`. **A decisão é do usuário.** Não simular no banco real.
5. Conferir `GET /script-tasks/{id}` (deve mostrar `SCRIPT_APPROVED`) e `GET /production-packages?status=NEEDS_SCENE`.
6. Intervenção do Claude: escrever a cena e rodar `cena pronta`. Só então o pacote aparece em `status=APPROVED` para o worker audiovisual.

## Limitações

- Não existe gerador de cena: cada pacote aprovado espera o Claude.
- A rejeição encerra o projeto, porque a API ainda não tem "ajustar" nem gerar de novo depois de `REJECTED`.
- O agente não filtra tema sensível nem verifica se as afirmações são verdadeiras. As fontes só garantem que a URL pertence ao projeto.
- Os títulos das fontes podem tentar injetar instruções. O isolamento em JSON e a validação reduzem o risco, mas não o eliminam. A decisão humana continua obrigatória.
- A mensagem com o roteiro pode chegar a cerca de 2.000 caracteres. O Pombo aceita até 16.000.
