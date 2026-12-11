# API Arara — marco inicial

Java 21, Spring Boot e PostgreSQL. Cria projeto, candidato e link informado manualmente; cada etapa solicita aprovação e registra auditoria. A fila pode notificar o Pombo e receber callbacks assinados. O envio está **desativado por padrão**; o piloto validou tanto o WEBHOOK_TEST como uma decisão real de tema pelo WhatsApp. Em 10/12/2026 às 15:23:12 (São Paulo), a consulta ao banco confirmou `approval_request.status=APPROVED` e `content_project.status=TOPIC_APPROVED`.

## Executar com Docker no Fedora

Na raiz do projeto, crie `.env` a partir de `.env.example`, proteja com `chmod 600` e preencha senha do banco existente, token local da API e dados do webhook. O secret HMAC, tenant e integração permitem o `WEBHOOK_TEST`; canal e contato são necessários para respostas reais. O envio ao Pombo continua desligado enquanto `ARARA_POMBO_OUTBOUND_ENABLED=false`. Valores existentes no ambiente do terminal têm prioridade sobre `.env` no Compose; use um terminal novo ou remova variáveis antigas antes de iniciar.

Se API e proxy foram iniciados manualmente, interrompa cada um nos respectivos terminais antes de ocupar suas portas com Docker. Para manter a mesma base já criada pelo usuário, use sempre o projeto `arara-dev`:

```bash
docker compose -p arara-dev --profile callback up -d --build
docker compose -p arara-dev --profile callback ps
docker compose -p arara-dev --profile callback logs -f api callback-proxy
```

A API fica em `127.0.0.1:8085`, o proxy opcional em `127.0.0.1:18085` e o PostgreSQL em `127.0.0.1:55432`. O proxy usa rede do host Linux para alcançar a API sem abrir uma porta na LAN; o tunnel cloudflared do Fedora é outro contêiner e continua independente. A API só aceita conexões pelo mapeamento loopback, e o `GET /healthz` local verifica a conexão ao banco. Outras rotas exigem token, exceto o callback HMAC.

A API, o PostgreSQL e o proxy usam `restart: unless-stopped`; depois de criados, voltam com o serviço Docker no boot, exceto quando parados manualmente. O Docker deve estar habilitado no sistema. A API aguarda a porta do banco na inicialização; se o banco não estiver saudável, o endpoint de saúde falha. `depends_on` só ordena a primeira subida pelo Compose. O container do cloudflared deve estar com sua própria política de reinício e token configurados. Teste o callback real depois da troca; não há garantia de entrega enquanto qualquer componente estiver indisponível.

Comandos operacionais (todos com o mesmo projeto `arara-dev`):

```bash
docker compose -p arara-dev --profile callback ps
docker compose -p arara-dev --profile callback restart api
docker compose -p arara-dev --profile callback restart callback-proxy
docker compose -p arara-dev --profile callback stop api callback-proxy
```

`stop` manual impede o reinício automático desses contêineres até um novo `up` ou `start`. O volume existente `arara-dev_arara_postgres` é preservado; não use `down -v`. Trocar `ARARA_DATABASE_PASSWORD` no `.env` não altera a senha já gravada no volume. As migrações executam no boot: a V6 pode encurtar prazos de pedidos pendentes. Faça backup antes de migrar dados que deseja manter. Segredos do `.env` também ficam acessíveis a administradores do Docker por inspeção de contêiner.

Para rodar a API no host para desenvolvimento, defina as mesmas variáveis no terminal e use `mvn -f api/pom.xml spring-boot:run`, deixando as portas livres. Não rode as duas instâncias simultaneamente. Smoke isolado com Docker: `python3 api/tests/docker_smoke.py` (usa nome e volume aleatórios, remove-os ao terminar e não usa o banco arara-dev).

As rotas da API de projetos exigem `Authorization: Bearer <ARARA_API_TOKEN>`; o callback do Pombo usa validação HMAC própria. Contrato inicial:

- `POST /api/v1/projects` com JSON `{"topic":"..."}` cria rascunho.
- `GET /api/v1/projects/{id}` consulta.
- `GET /api/v1/projects/{id}/approvals` lista até 50 solicitações recentes e distingue o status persistido do status efetivo `EXPIRED` calculado pelo prazo. A consulta é somente leitura: vencimento não altera o projeto nem renova o pedido.
- `POST /api/v1/projects/{id}/topic-approval` cria uma aprovação pendente e um job de notificação; só permite transição a partir de `DRAFT`.

- `POST /api/v1/projects/{id}/candidate` após aprovar o tema: `{"name":"Pano","productUrl":"https://example.com/produto","sourceUrl":"https://example.com/lista","priceText":"R$ 19,90","availabilityText":"Em estoque"}`. Cria pedido de aprovação do produto.
- `POST /api/v1/projects/{id}/affiliate-link` após aprovar o produto: `{"url":"https://example.com/afiliado"}`. Registra o link informado manualmente e cria pedido de aprovação do link. Validar o destino, produto, programa e atribuição é tarefa humana; HTTPS não comprova que um link é afiliado.

`QUEUED_NOT_DELIVERED` significa apenas que o trabalho foi persistido. O worker, quando ativado, envia ao Pombo com chave idempotente; HTTP 202 significa aceito em fila, não entregue. Até agora não há consulta do status final nem reconciliação da falha conhecida de callback do Pombo; notificações podem falhar, e não existe painel nem reenvio administrativo. O agendador registra expirações no banco e o callback também verifica o prazo. Não habilite em produção até resolver e testar essas limitações. O endereço loopback e token único são para desenvolvimento local; revisar segurança antes de expor serviços à VM ou a outras máquinas.

Testes unitários: `mvn -f api/pom.xml test`. A integração com PostgreSQL e Pombo simulado foi exercitada localmente; ainda faltam testes de falhas, concorrência e decisões reais de produto, link e roteiro.

## Pombo: configuração de laboratório

Manter `ARARA_POMBO_OUTBOUND_ENABLED` ausente ou `false` para não enviar mensagens. O endpoint `POST /api/v1/pombo/webhook` só aceita callbacks HMAC v2 com configurações obrigatórias `POMBO_WEBHOOK_SECRET`, `POMBO_TENANT_ID`, `POMBO_INTEGRATION_ID`, `POMBO_CHANNEL_ID` e `POMBO_OPERATOR_CONTACT_ID`. O evento v2 `WEBHOOK_TEST` é aceito após validação de assinatura, tenant e integração, sem alterar aprovações; contato e canal são exigidos para mensagens reais. A aprovação é uma mensagem exata `APROVAR <UUID>` ou `REJEITAR <UUID>` de contato autorizado. A renovação está disponível pela API autenticada; ajuste pelo WhatsApp ainda não está implementado.

Para ativar o worker em teste, configurar também `ARARA_POMBO_OUTBOUND_ENABLED=true`, `POMBO_BASE_URL`, `POMBO_CLIENT_ID`, `POMBO_CLIENT_SECRET` e `POMBO_OPERATOR_PHONE` no ambiente privado. A URL precisa estar acessível à API, e o callback precisa ser acessível do Pombo; `127.0.0.1` dentro do contêiner do Pombo não significa o host. Use rede privada e controle de acesso, HTTPS onde aplicável; não exponha a API à internet. O Pombo aceita somente contatos e permissões configurados. Os IDs e segredos devem ser obtidos conforme seu guia oficial e nunca registrados no Git. O token de API é único e local, inadequado para exposição pública.

O teste `python3 api/tests/smoke_pombo.py` usa banco local de desenvolvimento e credenciais fictícias fixas, inicia servidor simulado na porta 18090 e API na 8085, e requer Java 21, Maven e banco de teste rodando; não envia WhatsApp. O script é apenas para ambiente descartável de teste e grava registros fictícios no banco. Não rodá-lo contra dados reais.

No teste de 07/12/2026 foi criado o volume Docker `arara-dev_arara_postgres` com credencial fictícia de teste e registros fictícios. Variáveis de ambiente do PostgreSQL só definem a senha na inicialização do volume; mudá-las depois não altera a senha existente. Não usar esse volume como produção. Planejar uma instância nova ou alterar a senha explicitamente de forma segura antes de uso real; não remover volumes com dados necessários.

## Sugestões de pesquisa e análise Lumi

- `POST /api/v1/research-submissions` com `Idempotency-Key` e corpo de tema, `observedAt`, `evidence` e `analysis` opcional cria projeto e pedido de aprovação atomicamente. Envio idêntico devolve os mesmos IDs; conteúdo diferente com a mesma chave retorna 409.
- `GET /api/v1/projects/{id}/research` devolve fontes, datas, métricas e análise armazenadas. YouTube e Trends são as fontes aceitas atualmente; URLs são restritas a domínios específicos. O worker constrói esse payload; exemplos e cuidados estão em [Lumi](../docs/arquitetura/lumi.md).
- Não há limpeza ou atualização automática das evidências armazenadas; **não usar dados reais de terceiros em produção sem implementar retenção, exclusão e revisão das políticas aplicáveis**.

Para Pombo protegido por Cloudflare Access, configure também `POMBO_CF_ACCESS_CLIENT_ID` e `POMBO_CF_ACCESS_CLIENT_SECRET`; devem estar ambos preenchidos e `POMBO_BASE_URL` deve usar HTTPS. São credenciais adicionais ao OAuth. Veja [roteiro Zero Trust](../docs/arquitetura/cloudflare-pombo.md).

## Prazo e renovação das aprovações

Novos pedidos de tema, produto, link e roteiro vencem dez horas após criação. A migração V6 encurta pedidos anteriores ainda pendentes para no máximo dez horas a partir da criação (não altera pedidos decididos ou prazos menores); registra auditoria. O agendador marca pedidos vencidos como `EXPIRED` em lotes e registra evento, normalmente em até um minuto. A verificação do prazo no callback continua independente do agendador. A notificação exibe o prazo em horário de São Paulo, inclusive para pedidos antigos.

`POST /api/v1/projects/{projectId}/approvals/{approvalId}/renew` renova apenas pedido vencido da etapa e versão ainda atuais. Para produto e link, exige corpo `{"reviewConfirmed":true}`: o operador afirma ter conferido produto, condições e link quando houver. O sistema não verifica estoque, preço ou destino automaticamente. A primeira chamada cria novo ID e job transacional; repetição para o mesmo pedido devolve o mesmo ID com `replayed: true`. O histórico continua disponível via `GET /api/v1/projects/{id}/approvals`.

A renovação é feita pela API autenticada; ainda não existe comando de renovação pelo WhatsApp nem notificação automática de vencimento. Se o envio de uma mensagem já estiver em andamento no momento da expiração, ela ainda pode chegar, mas uma resposta tardia não será aceita. A expiração não descarta automaticamente o projeto. Teste isolado: `python3 api/tests/approval_lifecycle.py` (Docker e porta 18086 livre); cria e remove apenas um PostgreSQL de teste e usa Pombo fictício.

## Estado local das notificações

`GET /api/v1/projects/{projectId}/approvals/{approvalId}/notification` exige o token local e retorna estado e tentativas do job, além do ID da mensagem retornado pelo Pombo quando disponível. `DONE` indica aceitação pelo Pombo, não entrega; `deliveryStatus` permanece `UNKNOWN`. Jobs antigos concluídos antes da V7 podem não ter ID. Ainda não há consulta automática ao Pombo, reconciliação nem reenvio administrativo. A V7 adiciona uma coluna ao banco.

## Produção audiovisual (contrato 0.1/0.2)

Após a aprovação do link, envie o pacote como corpo de `POST /api/v1/projects/{id}/script-approval`. A API atribui UUID e versão, guarda o JSON e solicita a aprovação do texto exato pelo Pombo. A narração tem limite de 1400 caracteres para caber integralmente na mensagem. A cena e o áudio de entrada usam caminhos relativos em `experimentos/`. Após expiração, submeta o pacote novamente para uma nova revisão. O registro anterior continua disponível no banco.

O worker usa Bearer e consulta `GET /api/v1/production-packages?status=APPROVED&limit=1`. Sob `/api/v1/production-packages/{id}`, envie `POST /claim` com workerId e leaseSeconds, `POST /heartbeat` com leaseId e `POST /result` com leaseId e result. Claim e result exigem Idempotency-Key. Repetir o claim ativo com os mesmos parâmetros devolve a reserva vigente. Depois do vencimento, a mesma chave pode iniciar uma nova reserva. A aprovação humana permite iniciar ou retomar por dez horas após a decisão. Uma execução já iniciada pode continuar enquanto renovar o lease. O resultado terminal admite repetição com chave, lease e conteúdo iguais. A API guarda o JSON do resultado e os arquivos permanecem no host. O serviço systemd do worker é administrado separadamente.

| Rota do worker (prefixo `/api/v1/production-packages`) | Retorno esperado |
|---|---|
| `GET ?status=APPROVED&limit=1` | `items` com ID e versão elegíveis |
| `POST /{id}/claim` | Pacote e lease com vencimento. Disputa retorna 409 |
| `POST /{id}/heartbeat` | Novo vencimento. Lease perdido retorna 409 |
| `POST /{id}/result` | Estado final `PRODUCED`, `PRODUCED_PARTIAL` ou `PRODUCTION_FAILED` |

O teste `python3 api/tests/approval_lifecycle.py` usa PostgreSQL descartável e Pombo simulado. Ele verifica a aprovação do roteiro, a disputa por reserva, o retorno do pacote após expiração e a repetição idempotente do resultado. No Fedora, execute `ARARA_TEST_REAL_AV_WORKER=1 python3 api/tests/approval_lifecycle.py` para incluir o worker real em modo `--uma-vez -- --teste`. Ele usa o episódio Cabo curto, simula a decisão no Pombo e confere o JSON persistido, os tamanhos e os hashes dos artefatos em `~/arara-producao/testes-api/`. Requer os recursos locais do Claude, Blender e Kokoro. O teste encerra a API de laboratório e remove o PostgreSQL descartável.

## Agente de roteiro (V10)

Ao aprovar o link pelo callback, a API cria uma `script_task` na mesma transação. O agente Python (`python3 -m arara_pesquisa.roteiro`) reserva a tarefa, gera a proposta com o Lumi e a devolve em `POST /api/v1/script-tasks/{id}/proposal`, que segue pelo mesmo caminho do `script-approval`: pacote, pedido SCRIPT e aviso ao Pombo com o texto integral e o apelido. Pacotes do agente nascem com `scene_status=NEEDS_SCENE` e só aparecem para o worker audiovisual depois de `POST /api/v1/production-packages/{id}/scene`. O envio manual de `script-approval` continua igual (`READY`). Rotas, estados, comandos e testes (`python3 api/tests/script_task_lifecycle.py`) estão em [agente de roteiro](../docs/arquitetura/agente-roteiro.md). A V10 é aditiva: uma tabela nova e três colunas em `production_package`.

Para substituir o candidato aprovado antes de cadastrar o link, envie os dados do novo produto para `POST /api/v1/projects/{projectId}/candidate/replace/{approvalId}`, usando o ID da aprovação vigente de produto. A V9 preserva o candidato anterior vinculado à decisão original. A API avança a versão e enfileira uma nova aprovação de produto. Repetir a chamada com a decisão antiga retorna 409.

## Episódio autônomo (V11)

Com o roteiro aprovado, o gateway de cena chama o Claude (`claude -p`, permissões fechadas) para escrever a cena e registra o hash. O worker audiovisual renderiza e envia a prévia em `PUT /api/v1/production-packages/{id}/preview`. A API abre o pedido `VIDEO` e o Pombo manda a prévia mp4 pelo WhatsApp. Falhas da cena (`scene-failure`, `scene-retry`) e da produção avisam o operador (`NOTIFY_ALERT`). Fluxo, permissões e testes (`python3 api/tests/episode_lifecycle.py`) estão em [episódio autônomo](../docs/arquitetura/episodio-autonomo.md). A V11 é aditiva. A V12 (`package_final`) entrega o vídeo final aprovado pelo WhatsApp: listagem `status=DELIVERY`, `PUT …/final` e `POST …/final-local`. A V13 cria a publicação: destinos ligados pelo operador, kit (textos + thumbs), um pedido `PUBLICATION` por destino e o publicador com confirmação e reconciliação. Detalhes em [publicação](../docs/arquitetura/publicacao.md).

## Contexto de afiliado

`GET /api/v1/projects/{id}/affiliate-context` retorna candidato e versão do produto
atual aprovado. O POST affiliate-link aceita candidateId e projectVersion opcionais
em conjunto. A atualização condicional na transação impede associar o link a outra
versão do produto. O cadastro manual com apenas url permanece aceito.
