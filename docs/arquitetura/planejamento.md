# Arquitetura e plano de implementação

Estado em 10/12/2026: **protótipo parcial**. A API Java/PostgreSQL, o worker de pesquisa, o fluxo Pombo simulado e um teste real do callback existem; o piloto de tema pelo WhatsApp avançou até TOPIC_APPROVED. O projeto já possui experimento 3D, prompt mestre e testes de voz Kokoro. O pombo-correio existe como serviço separado. O [diagrama Mermaid](fluxo.mmd) representa o fluxo desejado, incluindo componentes ainda não implementados. Guia operacional: [implantação e conexões](implantacao.md).

## Objetivo e critérios

Criar um ciclo supervisionado que descubra temas, encontre produtos e links de afiliado, elabore roteiro, produza animação original, publique e prepare respostas. Todas as aprovações humanas ocorrem via WhatsApp usando o pombo-correio. A publicação e respostas também devem ser acionadas pelo Pombo por meio de integração a desenvolver. Ações externas só ocorrem depois da aprovação aplicável; a conclusão não é garantida por um envio aceito. O usuário pode cancelar, rejeitar ou pedir ajustes. O ciclo seguinte pode começar por agenda ou comando, com limites configurados.

## Estado atual e decisões

- Stack desejada: Java 21 + PostgreSQL para API, orquestração e fila; Python para conectores, IA local, coleta e automação. Banco do projeto separado do banco do Pombo.
- Java 21 instalado via SDKMAN e ativado no shell com `sdk env`; Java global pode ser 17. Maven e Python presentes; validar versões e recursos de produção ao implantar.
- O Pombo documenta WhatsApp por Baileys, mensagens de texto, callbacks v2, scopes e idempotência; não foram encontrados conectores de publicação YouTube, TikTok, Instagram ou Kwai. O desenho exige extensão/integração no Pombo: não apresentar como existente. O canal atual não oferece envio de vídeo pelo WhatsApp; revisão por link privado e autenticado ou outro mecanismo desenvolvido e validado.
- Lumi escolhido: `ceia-research/lumi-4b`, testado localmente em CPU via llama.cpp com conversão GGUF de terceiro. Análise estruturada de tendências foi testada; não há agente de roteiro. Confirmar direitos comerciais e avaliar qualidade e desempenho antes de produção; consulte [guia Lumi](lumi.md).
- O Claude é o único responsável pela criação, alteração, edição e renderização de vídeo/animação, conforme `AGENTS.md`. O agente de edição é uma etapa especializada executada pelo Claude; Kokoro pode gerar áudio separado. Integração automatizada Claude e limites da assinatura precisam ser confirmados, sem contornar permissões ou tarifação.
- Custos atuais informados: R$ 200/mês com GPT/Codex e Claude, sem presumir acesso à API. Qualquer gasto adicional precisa de orçamento próprio. Acesso e execução automática de agentes dependem das políticas e limites dos respectivos fornecedores.

## Fluxo e aprovações

1. **Pesquisa:** coleta de dados públicos/permitidos e sinais com URL, origem, data, métrica e método. Modelo local propõe temas, público, humor, hipóteses, potenciais produtos e incertezas; sem inventar tendências. Aprovação A1.
2. **Produto e afiliado:** buscar em programas aprovados; preço, estoque, comissão, validade, regras e fonte datados. Criar link somente em conta/programa autorizado; conferir domínio, produto e atribuição. Aprovação separada do candidato e, depois, do link informado manualmente (no desenho inicial ambas compõem A2). Não prometer comissão ou disponibilidade.
3. **Roteiro:** agente configurável prepara cenas, narração, checagens e proposta de humor. Aprovação A3. Produto e roteiro mantêm vínculo de versão.
4. **Produção:** Claude usa roteiro aprovado e `PROMPT_MESTRE.md`, cria animação, edição, narração, música licenciada, legendas e render. Revisão A4 do vídeo e de direitos de áudio/recursos. Arquivos de terceiros ficam isolados; não executar scripts ou abrir projetos não confiáveis no host.
5. **Publicação** (implementada em teste isolado, marcos 046, 047 e 048 — YouTube pela API oficial; ver [publicação](publicacao.md)): agente de metadados e thumbnail propõe texto, mídia, divulgação afiliada e destino por plataforma. A5 aprova conteúdo exato, versões, contas, metadados, link e intenção de publicar. Pombo chama adaptador da plataforma; verificar resultado, identificador e URL. A5 diferente por destino ou aprovação explícita de todos os destinos com pacote imutável. Falha em uma plataforma não deve repetir publicações nas demais.
6. **Comunidade:** capturar comentário e contexto mínimo (autor, texto, vídeo, idioma e histórico relevante), sugerir resposta, mostrar contexto pelo Pombo. A6 por resposta exata e destino. Enviar somente após aprovação; respeitar privacidade e políticas, evitar duplicatas e revisão em massa silenciosa.
7. **Métricas e repetição:** registrar impressões, retenção, cliques, pedidos, comissões confirmadas, custos e prazos por plataforma. Relacionar ao conteúdo e à versão do link, respeitando restrições das APIs. Próxima pesquisa por agenda com limites configurados.

## Responsabilidades e isolamento

- **VM de coleta:** KVM/QEMU, conta sem privilégio, rede NAT/egress limitado, sem GPU nem credenciais de produção por padrão. Coletar dados estruturados; arquivos externos ficam em quarentena. Evitar pastas compartilhadas, clipboard e dispositivos. Entrega por API interna autenticada e com validação, nunca execução automática de código ou `.blend` externo. Uma VM reduz exposição, não garante proteção absoluta.
- **Host confiável:** API, PostgreSQL, modelo local em CPU inicialmente e Blender EEVEE usando RX 580 para conteúdo confiável criado pelo Claude. A GPU fica no host; controlar acesso aos artefatos, desativar autoexec de scripts do Blender ao abrir arquivos não confiáveis e não aceitar material bruto da VM como seguro. Avaliar virgl ou segunda GPU somente se medido e necessário.
- **API Java 21:** autenticação/autorização internas, workflow, aprovações, auditoria, agendamento e API dos workers. Aprovação persiste no mesmo banco da transição e criação de tarefa.
- **PostgreSQL:** banco do projeto com migrations versionadas; fila inicial em tabela própria. Arquivos de mídia e cache de modelos fora do banco e Git; banco guarda caminhos internos/URI, hash, tamanho, versão e direitos.
- **Workers Python:** conectores de fontes e afiliados, inferência, pré-validação, automação por navegador, monitoramento e integração com Claude através de adaptador aprovado. Não dar credenciais de publicação aos agentes de pesquisa.
- **Pombo:** serviço independente e único canal de aprovação WhatsApp. Extensão de publicação e comentários pode morar no repositório Pombo ou ser conector operado por ele; decidir contrato e propriedade antes de implementar. O projeto entrega um pacote aprovado por referência, não solicita publicação diretamente ao provedor.

## Máquina de estados e dados

Entidade `projeto_conteudo` aponta para versões imutáveis de tema, produto/link, roteiro, vídeo e pacote por destino. Estados propostos: `PESQUISANDO → AGUARDANDO_TEMA → BUSCANDO_PRODUTO → AGUARDANDO_PRODUTO → ROTEIRIZANDO → AGUARDANDO_ROTEIRO → PRODUZINDO → AGUARDANDO_VIDEO → PREPARANDO_PUBLICACAO → AGUARDANDO_PUBLICACAO → PUBLICANDO → PUBLICADO`; variantes `REJEITADO`, `CANCELADO`, `FALHA`, `REVISAO` e publicação parcial por destino. Comentários usam subfluxo próprio. Ajuste retorna à etapa pertinente; alteração de dependência invalida aprovações posteriores e exige novas decisões. Estado do projeto e estado por plataforma são distintos.

Tabelas iniciais propostas: projetos, versoes_artefato, fontes, produtos, links_afiliado, aprovacoes, decisoes, jobs, eventos_saida, eventos_entrada, publicacoes, comentarios, respostas, metricas e auditoria. Cada registro carrega IDs, timestamps UTC, status, autor/provedor, correlação e versão; artefatos têm SHA-256. Segredos e tokens não vão para logs ou mensagens.

**Aprovação:** cada pedido contém ID curto aleatório, tipo, versão/hash, resumo, destino, link de revisão autenticado quando aplicável, prazo e opções `APROVAR <id>`, `REJEITAR <id>`, `AJUSTAR <id> <motivo>`. Validar contato WhatsApp permitido e autorizado, canal, integração, assinatura, tempo, versão e estado. ID não é autenticação. Registrar identidade, horário e decisão; em caso de ambiguidade, expiração ou alteração não avançar. Usar bloqueio/compare-and-set para impedir decisões simultâneas; mensagens individuais, inclusive no chat próprio com a opção por canal do Pombo.

## Fila, idempotência e falhas

Fila PostgreSQL com `SELECT ... FOR UPDATE SKIP LOCKED`, reserva por lease, heartbeat, tentativas, backoff com jitter, limite e quarentena operacional (dead-letter). Transações curtas; não segurar lock durante rede ou render. Inserir mudança de estado + tarefa/evento de saída na mesma transação (outbox). Persistir evento de entrada antes de confirmar callback; chave única por provedor e evento, processar depois. Worker recupera lease expirado. Cada ação tem chave determinística incluindo projeto, etapa, versão, destino e tentativa lógica; repetição do mesmo pedido não cria novo efeito.

Exactly-once externo não é garantido. Antes de chamar plataforma, persistir intenção e identificador de correlação; se ocorrer timeout depois do envio, marcar `RESULTADO_DESCONHECIDO`, consultar estado remoto e reconciliar por ID/chave quando disponível. Sem mecanismo confiável, exigir verificação humana via Pombo antes de tentar novamente. Idempotência local não impede duplicação externa por si só. O mesmo vale para criação de link e resposta a comentário.

O Pombo v2 assina HMAC-SHA256 sobre `timestamp + "." + corpo bruto`; validar assinatura em tempo constante, janela de cinco minutos e deduplicar `X-Webhook-Id`. Conferir canal, tenant, integração e remetente; ACK 2xx após persistência durável. Seu README registra lacuna entre persistência inbound e criação do callback: planejar reconciliação por consulta autorizada, alertas e testes, sem assumir entrega garantida. Confirmar acessibilidade de rede e restrições de URL callback.

## Publicação e políticas

O usuário prefere automação por navegador simulando interações; essa abordagem é uma opção de implementação a validar para cada plataforma e programa, sem contornar CAPTCHA, MFA ou restrições. Sempre verificar termos e suporte antes de ativar; usar APIs oficiais quando exigido e deixar fallback manual. [Políticas da API YouTube](https://developers.google.com/youtube/terms/developer-policies) restringem scraping por clientes de API. O [TikTok Direct Post](https://developers.tiktok.com/docs/en/content-posting-api-reference-direct-post) prevê consentimento e auditoria para remover restrições. Capacidade de thumbnail, link clicável e upload varia; links em descrições e comentários de Shorts não são clicáveis segundo [YouTube](https://support.google.com/youtube/answer/13748639). Publicidade/afiliado deve ser divulgada e o produto não deve ser enganoso.

## Plano de implementação e aceite

Legenda: `[x]` confirma apenas o escopo descrito; `[ ]` é pendente. Um teste simulado não comprova funcionamento real nem prontidão de produção. A VM foi adiada a pedido do usuário.

### Fase 0 — fundação e ambiente
- [x] GitHub Arara-Autonomo criado, SSH conectado, Gitflow e assinatura local configurados; Dependabot configurado no repositório.
- [x] Java 21, ferramentas QEMU/KVM e Docker disponíveis; Blender e RX 580 testados no experimento v3.
- [x] Shopee escolhida como primeiro programa candidato; contas começam do zero. Fontes públicas Google Trends e YouTube e consulta à propriedade GA4 foram testadas pelo usuário.
- [ ] Confirmar Signing key, e-mail, regras de assinatura e Dependabot ativos no GitHub; definir nicho e orçamento adicional.
- [ ] Aprovar cadastro Shopee e verificar regras de programa e automação; obter confirmação documentada da licença comercial do Lumi e da conversão.
- [ ] Criar VM por último; definir disco, rede, quarentena, backup e restauração; validar isolamento e GPU no host.

### Fase 1 — API, estado e fila
- [x] API Java 21 e PostgreSQL no Compose, com reinício automático configurado e proxy opcional; token local, migrations e auditoria. Testados em projeto Docker descartável; migração da instância do usuário ainda depende de configurar `.env` e iniciar os contêineres.
- [x] Job de notificação em PostgreSQL com reserva por lease, limite de tentativas e chave idempotente; criação do job transacional com pedido de aprovação.
- [x] Testes Java e teste de integração local com PostgreSQL, transição inválida e repetição em cenário simulado.
- [ ] Completar autenticação/autorização por identidade, controle de acesso entre serviços e canal seguro para VM; adotar Cloudflare Zero Trust conforme [roteiro Pombo](cloudflare-pombo.md).
- [ ] Implementar/validar heartbeat, monitoramento, backoff adequado, painel de falhas, recuperação e testes de concorrência, rollback, queda e restauração.

### Fase 2 — aprovações Pombo
- [x] Envio ao Pombo por fila opcional e desativado por padrão; callback HMAC v2, deduplicação por ID de entrega, verificação de tenant, integração, canal, contato, estado e versão.
- [x] Teste integrado com Pombo simulado para tema, produto e link; assinatura e repetição testadas. `202` significa apenas enfileirado no Pombo.
- [x] Usuário validou `WEBHOOK_TEST` real do Pombo ao Arara, com Access e HMAC, retornando HTTP 202.
- [x] Aprovar tema com o próprio número e confirmar a decisão persistida no PostgreSQL.
- [x] Confirmar decisão real de produto via WhatsApp. Em 10/12/2026 às 16:05:34 (São Paulo), a API registrou PRODUCT_APPROVED para a fita organizadora. O operador conseguiu consultar apenas a fonte externa.
- [ ] Antes de avançar ao link afiliado, abrir o anúncio direto e conferir produto, variante, preço e disponibilidade. Se o anúncio exigir login ou estiver indisponível, marcar como pendente de verificação e pedir conferência manual ou substituir o candidato.
- [ ] Validar decisões reais nas etapas de link e roteiro.
- [x] Consultar solicitações de aprovação e vencimento efetivo pela API, sem alterar o estado.
- [x] Prazo máximo de dez horas, expiração persistida e auditada, renovação idempotente via API e confirmação de revisão de produto/link; testados em banco e Pombo fictícios.
- [x] Registrar o ID da mensagem aceito pelo Pombo e consultar o estado local do job; teste isolado com Pombo fictício.
- [ ] Consultar status de entrega, reconciliar a lacuna de callbacks do Pombo, implementar renovação pelo WhatsApp, aviso de vencimento, ajuste/revisão, erros e reenvio seguro. Não habilitar produção enquanto essas lacunas permanecerem.
- [x] Testar sugestão fictícia aprovada e rejeitada, remetente não autorizado e decisão conflitante posterior com Pombo simulado.
- [ ] Testar concorrência de decisões, falhas de rede, decisões expiradas e alterações de versão de ponta a ponta.
- [x] Usuário executou o teste com Lumi real e aprovou a sugestão com Pombo simulado.

### Fase 3 — pesquisa e IA local
- [x] Worker Playwright testado em página local fictícia; seleção manual de candidato pode ser submetida à API local.
- [x] Google Trends RSS e YouTube consultados de verdade; GA4 autorizado e consultado, sem dados. Conectores YouTube/GA4 testados também com respostas simuladas.
- [x] Filtro lexical de compras, classificação de contexto/produto e relatório com referências; não mede vendas nem entende contexto semanticamente.
- [x] Submeter sugestão selecionada com evidências e análise Lumi opcional à API, com idempotência e Pombo simulado.
- [x] Revisar políticas oficiais de IA, monetização e dados do YouTube e registrar dúvidas de licença do Lumi em [revisão YouTube e Lumi](revisao-youtube-lumi.md).
- [ ] Implementar retenção, atualização e exclusão; avaliar pontuação e análise derivadas conforme regras da API antes de produção.
- [ ] Automatizar agendamento com limites.
- [x] Modelo Lumi 4B testado localmente em CPU com JSON estruturado e sem ferramentas; revisão humana obrigatória.
- [ ] Avaliar qualidade, desempenho e prompt injection em conjunto representativo; validar uso comercial.
- [ ] Implementar agendamento, limites de cota, retries, métricas, atualização e gestão segura das credenciais OAuth.

### Fase 4 — afiliados e roteiro
- [x] API aceita candidato de produto e link informado manualmente, cada um com aprovação, testado no Pombo simulado.
- [ ] Obter conta Shopee aprovada; integrar fonte/portal por meio autorizado; validar produto, estoque, link e comissão. Não automatizar enquanto a permissão não estiver confirmada.
- [x] Versionar o pacote após aprovação do link e encaminhar a narração exata para aprovação humana.
- [x] Integrar o agente de roteiro (marco 042): tarefa criada com o link aprovado, Lumi local, validação, pedido SCRIPT pelo Pombo e pacote com cena pendente. Testado com PostgreSQL descartável, Pombo simulado e Lumi simulado e real; ver [agente de roteiro](agente-roteiro.md).
- [ ] Validar a decisão real de roteiro pelo WhatsApp com o agente; avaliar a qualidade do Lumi 4B (fraca no teste de 11/12/2026) ou outro modelo.
- [x] Gerar a cena a partir dos beats (marco 044): gateway chama o Claude em `claude -p` com permissões fechadas, confere e registra; ver [episódio autônomo](episodio-autonomo.md).

### Fase 5 — Claude e produção
- [x] Prompt mestre, voz Kokoro Santa e vídeo 3D v3 criados; usuário aprovou o visual.
- [x] Implementar reserva, heartbeat e entrega idempotente do resultado na API Java.
- [x] Exercitar a esteira local e o worker contra a API falsa na branch audiovisual.
- [x] Integrar o worker real à API Java em laboratório com decisão simulada, heartbeat e conferência dos artefatos.
- [ ] Executar o worker contra a API Java com roteiro aprovado pelo WhatsApp e verificar hashes dos arquivos no host.
- [x] Implementar revisão do vídeo final via Pombo (marco 044): prévia 360×640 do vídeo final como anexo mp4, pedido `VIDEO`, testada com Pombo simulado.
- [ ] Validar o episódio autônomo com decisão real (roteiro, cena pelo Claude real, prévia no WhatsApp).
- [ ] Escolher acervo de música sem direitos autorais (o encaixe `audio.musica` já existe).
- [ ] Validar direitos de áudio/recursos, consistência, hashes, falhas e retomada.

### Fase 6 — publicação e comunidade
- [ ] Definir e implementar extensão/conectores no Pombo; publicar em uma plataforma de teste antes de ampliar.
- [ ] Aprovação por destino, confirmação, reconciliação de resultado desconhecido e tratamento de publicação parcial.
- [ ] Coletar comentários autorizados, propor respostas com contexto e submeter cada resposta ao WhatsApp antes de enviar.

### Fase 7 — operação e VM
- [ ] Painel de filas, falhas, métricas, custos, aprovações e parada de emergência; backups e restauração testados.
- [ ] Criar VM de pesquisa e validar rede/isolamento; não transferir arquivos não confiáveis automaticamente para o host.
- [ ] Rodar piloto completo com destinos de teste e uma aprovação humana por etapa antes de habilitar produção.

## Próximo incremento recomendado

Selecionar um candidato verificável para o tema de organização de cabos, registrar a fonte e solicitar aprovação do produto. Em seguida, fortalecer status de entrega e reconciliação do Pombo, retenção e políticas das fontes e avaliação do Lumi.
