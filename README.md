# Arara Autônomo

Plataforma em desenvolvimento para pesquisar tendências relacionadas a compras e produzir conteúdo original, útil e divertido, com decisões humanas pelo WhatsApp. O objetivo é conectar pesquisa, produtos afiliados, criação e publicação em um fluxo rastreável.

> **Status: protótipo em desenvolvimento.** Pesquisa, análise local, API e partes das aprovações já foram testadas. Em 10/12/2026, uma resposta na conversa do operador consigo mesmo aprovou o tema “organizar cabos da mesa”. A API registrou a decisão no PostgreSQL. O piloto também confirmou a decisão de produto pelo WhatsApp. A verificação do anúncio direto na Shopee permanece pendente.

## Avanço do projeto

Legenda: ✅ implementado no escopo descrito · 🟡 parcial / validação pendente · ⬜ planejado. Os símbolos não representam percentual de conclusão.

| Frente | Situação | O que já existe | Próximo passo |
|---|---|---|---|
| Fundação e infraestrutura | 🟡 | Gitflow, commits e tags assinados, Java 21, Docker, PostgreSQL e ferramentas KVM instaladas | Validar operação após reinício, backups do Arara e criar VM posteriormente |
| Pesquisa de tendências | 🟡 | Google Trends RSS e YouTube testados; GA4 consultado; filtros e evidências rastreáveis | Agendamento, cotas, retenção e avaliação de qualidade |
| IA local | 🟡 | Lumi 4B em CPU, análise estruturada e testes exploratórios | Ampliar avaliação e confirmar direitos comerciais |
| API e fila | 🟡 | Java/PostgreSQL, estados iniciais, auditoria, idempotência e fila de notificação | Observabilidade, recuperação e endurecimento operacional |
| Aprovação pelo Pombo | 🟡 | Envio, resposta pelo WhatsApp e transições reais para `TOPIC_APPROVED` e `PRODUCT_APPROVED` | Validar link, roteiro e rejeição pelo WhatsApp |
| Produtos e afiliados | 🟡 | Decisão de produto validada no piloto. Cadastro de link testado com simulador | Conta Shopee aprovada, pesquisa autorizada e validação de produto/link |
| Aprovação de roteiro | ✅ | Após a aprovação do link, a API versiona o pacote e solicita revisão da narração exata pelo Pombo. Fluxo testado com simulador | Validar uma decisão real pelo WhatsApp |
| Produção audiovisual | 🟡 | Esteira local do Claude com Blender, Kokoro e legendas. Worker executado contra a API Java com PostgreSQL descartável, três heartbeats e seis hashes conferidos | Validar roteiro pelo WhatsApp e revisar o vídeo final |
| Revisão do vídeo | ⬜ | Formato de resultado com caminhos locais, metadados e hashes | Disponibilizar o vídeo ao operador e registrar a decisão via Pombo |
| Publicação e comunidade | ⬜ | Fluxo e aprovações planejados | Adaptadores, publicação por destino, comentários e testes reais |
| Operação e segurança | 🟡 | Túneis Cloudflare separados e Compose com reinício configurado | Validar migração e reinício no Fedora, VM isolada, monitoração e restauração do Arara |

O projeto **não garante renda** nem calcula vendas ou comissões a partir das tendências. A criação, alteração e renderização de vídeos e animações são exclusivas do Claude; o Codex pode trabalhar em infraestrutura, orientações e áudio independente, conforme [AGENTS.md](AGENTS.md).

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

O perfil `callback` inicia o proxy local. A API, o banco e o proxy usam reinício automático quando o Docker inicia; o túnel Cloudflare do Fedora é gerenciado separadamente. Não use `down -v` no ambiente com dados que deseja preservar. A V6 pode encurtar prazos de solicitações antigas pendentes. Verifique backup antes de aplicar migrações em dados importantes. A mudança para Docker e o reinício completo do computador ainda precisam ser confirmados no ambiente do usuário.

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

O marco **036** registra a aprovação real de tema pelo WhatsApp. O marco **028** registra o estado local das notificações. Os marcos **029 e 030**, na branch `feature/producao-audiovisual`, entregam a esteira e o worker. O marco **031**, na branch `feature/worker-pesquisa`, entrega os endpoints de aprovação, reserva e resultado. Consulte o [histórico de marcos](docs/arquitetura/marcos.md) para escopo e validação de cada etapa.

- [Planejamento, checklist e testes](docs/arquitetura/planejamento.md)
- [Fase 0 e ambiente](docs/arquitetura/fase-0.md)
- [Implantação e conexões](docs/arquitetura/implantacao.md)
- [Pombo e Cloudflare Zero Trust](docs/arquitetura/cloudflare-pombo.md)
- [Modelo Lumi local](docs/arquitetura/lumi.md)
- [Pesquisa de afiliados](docs/arquitetura/pesquisa-afiliados.md)
- [Políticas YouTube e licença Lumi](docs/arquitetura/revisao-youtube-lumi.md)
- [Prompt mestre visual](PROMPT_MESTRE.md)
- [Gitflow e assinatura](docs/arquitetura/gitflow.md)

O orçamento informado para GPT/Codex e Claude é de R$ 200/mês; gastos adicionais, APIs e uso comercial devem ser avaliados separadamente. Direitos de conteúdo de terceiros, regras das plataformas e elegibilidade dos programas afiliados precisam ser verificados antes do uso.
