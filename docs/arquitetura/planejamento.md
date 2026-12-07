# Arquitetura e plano de implementação

Estado em 07/12/2026: **desenho proposto; a API e seus agentes ainda não existem**. O projeto já possui experimento 3D, prompt mestre e testes de voz Kokoro. O pombo-correio existe como serviço separado. O [diagrama Mermaid](fluxo.mmd) representa o fluxo desejado, incluindo componentes ainda não implementados. Guia operacional: [implantação e conexões](implantacao.md).

## Objetivo e critérios

Criar um ciclo supervisionado que descubra temas, encontre produtos e links de afiliado, elabore roteiro, produza animação original, publique e prepare respostas. Todas as aprovações humanas ocorrem via WhatsApp usando o pombo-correio. A publicação e respostas também devem ser acionadas pelo Pombo por meio de integração a desenvolver. Ações externas só ocorrem depois da aprovação aplicável; a conclusão não é garantida por um envio aceito. O usuário pode cancelar, rejeitar ou pedir ajustes. O ciclo seguinte pode começar por agenda ou comando, com limites configurados.

## Estado atual e decisões

- Stack desejada: Java 21 + PostgreSQL para API, orquestração e fila; Python para conectores, IA local, coleta e automação. Banco do projeto separado do banco do Pombo.
- Java encontrado no PATH em 07/12/2026: **17**, apesar de Java 21 ser o alvo. Maven e Python presentes; versões e recursos de produção serão confirmados ao implantar.
- O Pombo documenta WhatsApp por Baileys, mensagens de texto, callbacks v2, scopes e idempotência; não foram encontrados conectores de publicação YouTube, TikTok, Instagram ou Kwai. O desenho exige extensão/integração no Pombo: não apresentar como existente. O canal atual não oferece envio de vídeo pelo WhatsApp; revisão por link privado e autenticado ou outro mecanismo desenvolvido e validado.
- A referência a **Lumi** é ambígua: confirmar qual produto/modelo, recursos de automação, termos e custo. Definir adaptador de roteirização; não prometer integração sem comprovação. Local LLM é candidato, com Ollama ou llama.cpp, sujeito a benchmark em CPU e teste PT-BR; serviço ainda não instalado nem modelo escolhido.
- O Claude é o único responsável pela criação, alteração, edição e renderização de vídeo/animação, conforme `AGENTS.md`. O agente de edição é uma etapa especializada executada pelo Claude; Kokoro pode gerar áudio separado. Integração automatizada Claude e limites da assinatura precisam ser confirmados, sem contornar permissões ou tarifação.
- Custos atuais informados: R$ 200/mês com GPT/Codex e Claude, sem presumir acesso à API. Qualquer gasto adicional precisa de orçamento próprio. Acesso e execução automática de agentes dependem das políticas e limites dos respectivos fornecedores.

## Fluxo e aprovações

1. **Pesquisa:** coleta de dados públicos/permitidos e sinais com URL, origem, data, métrica e método. Modelo local propõe temas, público, humor, hipóteses, potenciais produtos e incertezas; sem inventar tendências. Aprovação A1.
2. **Produto e afiliado:** buscar em programas aprovados; preço, estoque, comissão, validade, regras e fonte datados. Criar link somente em conta/programa autorizado; conferir domínio, produto e atribuição. Aprovação A2 de produto + link. Não prometer comissão ou disponibilidade.
3. **Roteiro:** agente configurável prepara cenas, narração, checagens e proposta de humor. Aprovação A3. Produto e roteiro mantêm vínculo de versão.
4. **Produção:** Claude usa roteiro aprovado e `PROMPT_MESTRE.md`, cria animação, edição, narração, música licenciada, legendas e render. Revisão A4 do vídeo e de direitos de áudio/recursos. Arquivos de terceiros ficam isolados; não executar scripts ou abrir projetos não confiáveis no host.
5. **Publicação:** agente de metadados e thumbnail propõe texto, mídia, divulgação afiliada e destino por plataforma. A5 aprova conteúdo exato, versões, contas, metadados, link e intenção de publicar. Pombo chama adaptador da plataforma; verificar resultado, identificador e URL. A5 diferente por destino ou aprovação explícita de todos os destinos com pacote imutável. Falha em uma plataforma não deve repetir publicações nas demais.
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

**Aprovação:** cada pedido contém ID curto aleatório, tipo, versão/hash, resumo, destino, link de revisão autenticado quando aplicável, prazo e opções `APROVAR <id>`, `REJEITAR <id>`, `AJUSTAR <id> <motivo>`. Validar contato WhatsApp permitido e autorizado, canal, integração, assinatura, tempo, versão e estado. ID não é autenticação. Registrar identidade, horário e decisão; em caso de ambiguidade, expiração ou alteração não avançar. Usar bloqueio/compare-and-set para impedir decisões simultâneas; mensagens individuais, com testador diferente do número conectado (mensagens `fromMe` ignoradas).

## Fila, idempotência e falhas

Fila PostgreSQL com `SELECT ... FOR UPDATE SKIP LOCKED`, reserva por lease, heartbeat, tentativas, backoff com jitter, limite e quarentena operacional (dead-letter). Transações curtas; não segurar lock durante rede ou render. Inserir mudança de estado + tarefa/evento de saída na mesma transação (outbox). Persistir evento de entrada antes de confirmar callback; chave única por provedor e evento, processar depois. Worker recupera lease expirado. Cada ação tem chave determinística incluindo projeto, etapa, versão, destino e tentativa lógica; repetição do mesmo pedido não cria novo efeito.

Exactly-once externo não é garantido. Antes de chamar plataforma, persistir intenção e identificador de correlação; se ocorrer timeout depois do envio, marcar `RESULTADO_DESCONHECIDO`, consultar estado remoto e reconciliar por ID/chave quando disponível. Sem mecanismo confiável, exigir verificação humana via Pombo antes de tentar novamente. Idempotência local não impede duplicação externa por si só. O mesmo vale para criação de link e resposta a comentário.

O Pombo v2 assina HMAC-SHA256 sobre `timestamp + "." + corpo bruto`; validar assinatura em tempo constante, janela de cinco minutos e deduplicar `X-Webhook-Id`. Conferir canal, tenant, integração e remetente; ACK 2xx após persistência durável. Seu README registra lacuna entre persistência inbound e criação do callback: planejar reconciliação por consulta autorizada, alertas e testes, sem assumir entrega garantida. Confirmar acessibilidade de rede e restrições de URL callback.

## Publicação e políticas

O usuário prefere automação por navegador simulando interações; essa abordagem é uma opção de implementação a validar para cada plataforma e programa, sem contornar CAPTCHA, MFA ou restrições. Sempre verificar termos e suporte antes de ativar; usar APIs oficiais quando exigido e deixar fallback manual. [Políticas da API YouTube](https://developers.google.com/youtube/terms/developer-policies) restringem scraping por clientes de API. O [TikTok Direct Post](https://developers.tiktok.com/docs/en/content-posting-api-reference-direct-post) prevê consentimento e auditoria para remover restrições. Capacidade de thumbnail, link clicável e upload varia; links em descrições e comentários de Shorts não são clicáveis segundo [YouTube](https://support.google.com/youtube/answer/13748639). Publicidade/afiliado deve ser divulgada e o produto não deve ser enganoso.

## Plano de implementação e aceite

### Fase 0 — fundação e ambiente
- [ ] Confirmar programa afiliado, contas/plataformas, público/nicho, qual Lumi e orçamento adicional permitido.
- [ ] Escolher visibilidade e criar repositório GitHub; não subir segredos, mídias ou modelos. Java 21, Maven, PostgreSQL e runtime de contêiner em versões fixadas.
- [ ] Configurar VM KVM, rede, armazenamento e canal autenticado; validar isolamento e backup. Não há VM instalada/validada neste projeto.
- [ ] Definir artefatos confiáveis e fluxo da quarentena; medir capacidade de disco e GPU no host.
- Testes: VM sem acesso a diretórios pessoais/credenciais; API interna acessível apenas onde definido; reinício e restauração; benchmark de render conhecido sem executar arquivos externos.

### Fase 1 — API, estado e fila
- [ ] Criar módulo Java 21, migrations PostgreSQL, entidades, estados e endpoints documentados; controle de acesso e auditoria.
- [ ] Implementar fila, leases, outbox, deduplicação e recuperação após falhas.
- Testes: migração limpa; transições proibidas; concorrência; lease expirado; crash antes/depois do commit; replay de tarefa; backup/restauração.

### Fase 2 — aprovações Pombo
- [ ] Subir Pombo conforme guia próprio, parear WhatsApp, configurar contato autorizado, scopes e callback v2.
- [ ] Implementar HMAC, inbox persistente, correlação, expiração, revisão e notificação de falhas.
- Testes: assinatura inválida/timestamp antigo, evento duplicado, usuário indevido, decisões concorrentes, resposta atrasada, mudanças de versão, callback perdido e reconciliação; teste real com número externo.

### Fase 3 — IA local e pesquisa
- [ ] Instalar runtime e modelo pequeno somente após escolher e medir CPU/RAM/disco; registrar versão/licença e impedir download automático de modelos não aprovados.
- [ ] Implementar fontes permitidas, cache, evidências, JSON validado, avaliação PT-BR, seleção e A1.
- Testes: fonte indisponível, tendência antiga/inventada, prompt injection em fonte, esquema inválido, CPU/memória, reinício sem duplicar tarefa.

### Fase 4 — afiliados e roteiro
- [ ] Conectar um programa autorizado, gerar e validar link e A2; capturar regras de comissão e disponibilidade.
- [ ] Conectar provedor de roteiro escolhido e A3; identificar Lumi e seus meios de integração antes de assumir suporte.
- Testes: link errado ou inválido, indisponibilidade, produto não aprovado, falha remota, esquema do roteiro, versões e reprovação.

### Fase 5 — Claude e produção
- [ ] Definir integração oficial/permitida com Claude e limites; prompt mestre + roteiro aprovado, render no host confiável, Kokoro e áudio/música com direitos; A4.
- [ ] Se automação não estiver disponível ou não for autorizada, criar pacote de trabalho e etapa manual de entrega/retomada sem fingir autonomia.
- Testes: hash, arquivos ausentes, falha de render, retomada segura, coerência narração/legendas, direitos e inspeção humana.

### Fase 6 — metadados, publicação e comunidade
- [ ] Definir extensão do Pombo para publicar/consultar status por plataforma; implementar YouTube primeiro e depois as demais após validação de termos e capacidades.
- [ ] A5 por pacote/destino, com estados de confirmação e reconciliação. Comentários + proposta contextual e A6.
- Testes: upload simulado, timeout pós-envio, publicação parcial, credenciais expiradas, mudança de interface, aprovação trocada, comentário duplicado, ausência de resposta automática não aprovada.

### Fase 7 — operação
- [ ] Painel ou consultas para filas, dead letters, custos, vídeos, comissões e aprovações; alertas e parada de emergência; backups e restauração ensaiados.
- [ ] Rodar piloto completo com dados e destino de teste; só habilitar produção após verificar cada aprovação, regras e rastreamento.

## Primeiro incremento recomendado

Criar API Java 21 com PostgreSQL, fila e máquina de estados; começar por um tema inserido manualmente e uma aprovação WhatsApp via Pombo de teste. Só depois conectar o LLM e a pesquisa. Isso valida o componente compartilhado por todas as etapas antes de automatizar ações externas.
