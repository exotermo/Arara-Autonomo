# Arara Autônomo

Plataforma em desenvolvimento para pesquisar tendências relacionadas a compras e produzir conteúdo original, útil e divertido, com decisões humanas pelo WhatsApp. O objetivo é conectar pesquisa, produtos afiliados, criação e publicação em um fluxo rastreável.

> **Atualizado em 11/12/2026, até o marco 045.** O piloto já percorreu aprovação de roteiro pelo WhatsApp, criação da cena pelo Claude, renderização, conferência automática, aprovação da prévia e entrega do vídeo final pelo Pombo. A próxima entrega é validar o link afiliado na conta Shopee e concluir a publicação em uma plataforma.

## Checklist de entregas concluídas

- [x] ✅ API Java 21 e PostgreSQL em Docker, com migrações, autenticação local e reinício configurado.
- [x] ✅ Pesquisa pública com YouTube e Google Trends, filtro de compras e evidências rastreáveis.
- [x] ✅ Lumi 4B local em CPU para análise estruturada e geração de propostas de roteiro.
- [x] ✅ Aprovação real de tema e produto pelo WhatsApp via Pombo.
- [x] ✅ Substituição de produto com histórico preservado e nova aprovação.
- [x] ✅ Verificador de ofertas com Playwright e Lumi, incluindo saída para revisão manual.
- [x] ✅ Conector de conversão afiliada com perfil separado e testes em formulário fictício.
- [x] ✅ Agente de roteiro com validação, versionamento e encaminhamento para aprovação.
- [x] ✅ API de produção com reserva, heartbeat, recuperação e resultado idempotente.
- [x] ✅ Worker audiovisual executado contra a API Java, com artefatos e hashes conferidos.
- [x] ✅ Gateway para o Claude preparar a cena a partir do roteiro aprovado.
- [x] ✅ Blender, Kokoro Santa, legendas sincronizadas e verificação de rosto/produto no enquadramento.
- [x] ✅ Prévia enviada como vídeo pelo WhatsApp e aprovação real do piloto.
- [x] ✅ Entrega do vídeo final aprovado pelo Pombo.

Os itens verdes confirmam o escopo descrito. Os testes do conversor afiliado usaram um formulário fictício. A aplicação na conta Shopee real segue no checklist abaixo. O relato do piloto audiovisual e os limites de cada etapa estão no [guia do episódio autônomo](docs/arquitetura/episodio-autonomo.md).

## Avanço por frente

| Frente | Entrega realizada | O que falta |
|---|---|---|
| API, banco e fila | ✅ Estados, auditoria, idempotência, migrações e Docker | Monitoramento, reconciliação de entregas e restauração do Arara |
| Pesquisa | ✅ YouTube, Trends, filtros e submissão de evidências | Agenda automática, cotas, retenção e avaliação de qualidade |
| Lumi local | ✅ Análise e propostas estruturadas de roteiro | Melhorar qualidade editorial e confirmar uso comercial |
| Aprovações pelo Pombo | ✅ Tema, produto, roteiro e vídeo exercitados no piloto | Completar testes reais de rejeição, vencimento e retomada |
| Verificação de produto | ✅ Leitura automatizada e revisão manual quando faltam evidências | Validar leitura positiva de uma oferta real da Shopee |
| Link afiliado Shopee | ✅ Conector Playwright e vínculo com o produto e sua versão | Conta aprovada, seletores reais, conversão e atribuição conferidas |
| Agente de roteiro | ✅ Tarefa, geração com Lumi, validação e aprovação humana | Refinar os roteiros conforme avaliação do operador |
| Cena e produção | ✅ Claude, acervo, Blender, voz, legendas e recuperação após falha | Ampliar testes com novos produtos e reduzir tempo de produção |
| Revisão e entrega final | ✅ Prévia, aprovação e entrega do MP4 pelo WhatsApp | Refinar o ciclo de ajustes após rejeição |
| Publicação | ⬜ Fluxo planejado | Metadados, thumbnail, aprovação por destino, upload e confirmação |
| Comunidade e métricas | ⬜ Fluxo planejado | Comentários, respostas aprovadas, cliques, comissões e custos |
| VM e operação contínua | 🟡 Ferramentas instaladas e túneis configurados | Criar VM, validar isolamento, backups e operação após reinício |

## Próximos passos do piloto

- [ ] Confirmar acesso e aprovação da conta no Portal de Afiliados Shopee.
- [ ] Conferir o anúncio, a variante e a disponibilidade na conta.
- [ ] Validar os campos do portal e converter uma URL com o conector Playwright.
- [ ] Conferir destino e atribuição do link à conta e aprová-lo pelo Pombo.
- [ ] Preparar título, descrição, thumbnail e identificação de publicidade para um destino.
- [ ] Aprovar o pacote de publicação e publicar em uma plataforma.
- [ ] Registrar URL e identificador da publicação e conferir o resultado.

## Resultado do piloto audiovisual

Em 11/12/2026, o roteiro do piloto foi aprovado pelo WhatsApp. O Claude gerou a cena e a primeira renderização identificou uma sobreposição entre legenda e produto. O pacote foi reaberto, a cena foi corrigida e a nova conferência passou. A prévia de 1,3 MB foi aprovada, o projeto chegou a `VIDEO_APPROVED` e o Pombo aceitou a entrega do vídeo final de 4,96 MB em 720×1280.

Esse percurso está registrado no [guia do episódio autônomo](docs/arquitetura/episodio-autonomo.md). A entrega ao WhatsApp conclui a revisão do vídeo. A publicação nas plataformas compõe a próxima etapa.

A criação, alteração e renderização de vídeos e animações ficam a cargo do Claude, conforme [AGENTS.md](AGENTS.md). O orçamento informado para GPT/Codex e Claude é de R$ 200/mês. O projeto acompanha a construção do fluxo e ainda precisa validar a geração de receita.


## Como o fluxo deve funcionar

```text
Pesquisa e evidências → Lumi → aprovação do tema via Pombo/WhatsApp
       → produto e link afiliado → aprovações
       → roteiro → aprovação → produção pelo Claude → aprovação
       → título, descrição e thumbnail → aprovação → publicação
       → comentários com contexto → aprovação de cada resposta
```

As setas descrevem o objetivo, não uma automação já completa. [Diagrama Mermaid](docs/arquitetura/fluxo.mmd) e [plano de arquitetura](docs/arquitetura/planejamento.md) detalham o fluxo e seus limites.

## Executar a API localmente

Pré-requisitos: Linux, Docker com Compose e um arquivo `.env` privado baseado em [.env.example](.env.example). O Pombo é um serviço independente; o envio de mensagens permanece desativado por padrão.

1. Configure o `.env` conforme o [guia da API](api/README.md), preservando a senha do volume PostgreSQL existente.
2. Pare instâncias manuais da API e do proxy que estejam usando as portas 8085 e 18085.
3. Execute na raiz:

```bash
docker compose -p arara-dev --profile callback up -d --build
docker compose -p arara-dev --profile callback ps
curl -sS http://127.0.0.1:8085/healthz
```

O perfil `callback` inicia o proxy local. A API, o banco e o proxy usam reinício automático quando o Docker inicia; o túnel Cloudflare do Fedora é gerenciado separadamente. Não use `down -v` no ambiente com dados que deseja preservar. A V6 pode encurtar prazos de solicitações antigas pendentes. Verifique backup antes de aplicar migrações em dados importantes. A API Docker foi usada nos testes reais do piloto. A retomada de todo o fluxo após reiniciar o computador ainda precisa ser validada.

```bash
# Acompanhar a API
docker compose -p arara-dev --profile callback logs -f api
# Reiniciar a API
docker compose -p arara-dev --profile callback restart api
```

Segredos não devem ser adicionados ao Git nem compartilhados em mensagens. Variáveis exportadas no terminal têm prioridade sobre `.env`; use um terminal novo ao iniciar. Para testes e configuração do Pombo e do callback, consulte [API](api/README.md) e [Cloudflare e Pombo](docs/arquitetura/cloudflare-pombo.md).

## Tecnologias e componentes

| Componente | Responsabilidade |
|---|---|
| Java 21 / Spring Boot | API, estados, aprovações, auditoria e fila inicial |
| PostgreSQL | Persistência do Arara, separada do banco do Pombo |
| Python / Playwright | Pesquisa, conectores e automação em desenvolvimento |
| Lumi 4B / llama.cpp | Análise local supervisionada de evidências |
| Pombo-correio / WhatsApp | Mensagens e callbacks para aprovação humana |
| Cloudflare Zero Trust | Acesso entre serviços e túneis separados |
| Claude / Blender | Criação, alteração e renderização do conteúdo audiovisual |
| Kokoro | Narração local independente; integração ao vídeo a cargo do Claude |

## Marcos e documentação

| Marcos recentes | Entrega |
|---|---|
| 036 e 038 | Aprovações reais de tema e produto |
| 039 | Verificação do anúncio com Playwright e Lumi |
| 040 | Worker audiovisual integrado à API Java |
| 041 | Substituição de produto com histórico |
| 042 | Agente de roteiro |
| 043 | Conector de conversão afiliada Shopee |
| 044 | Do roteiro aprovado à prévia no WhatsApp |
| 045 | Entrega do vídeo final aprovado |

O [histórico de marcos](docs/arquitetura/marcos.md) registra o percurso anterior. Os guias específicos descrevem a implementação recente e seus testes.

- [Visão: estado de cada etapa](docs/visao.md)
- [Instalação e configuração inicial](docs/instalacao.md)
- [Fluxo atual (Mermaid)](docs/arquitetura/fluxo-atual.mmd)
- [Planejamento, checklist e testes](docs/arquitetura/planejamento.md)
- [Fase 0 e ambiente](docs/arquitetura/fase-0.md)
- [Implantação e conexões](docs/arquitetura/implantacao.md)
- [Pombo e Cloudflare Zero Trust](docs/arquitetura/cloudflare-pombo.md)
- [Modelo Lumi local](docs/arquitetura/lumi.md)
- [Pesquisa de afiliados](docs/arquitetura/pesquisa-afiliados.md)
- [Políticas YouTube e licença Lumi](docs/arquitetura/revisao-youtube-lumi.md)
- [Agente de roteiro](docs/arquitetura/agente-roteiro.md)
- [Episódio autônomo e entrega final](docs/arquitetura/episodio-autonomo.md)
- [Produção audiovisual](producao-audiovisual/README.md)
- [Conector de afiliados](worker-pesquisa/README.md#conversão-assistida-de-link-afiliado-shopee)
- [Prompt mestre visual](PROMPT_MESTRE.md)
- [Gitflow e assinatura](docs/arquitetura/gitflow.md)

Direitos de conteúdo de terceiros, regras das plataformas e elegibilidade dos programas afiliados precisam ser verificados antes do uso.
