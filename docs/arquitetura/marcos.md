# Marcos de implementação

Os commits e tags são assinados no Git local. Gitflow usa `main`, `develop` e branches de trabalho; tags de desenvolvimento não são lançamentos de produção.

| Marco | Tag | Conteúdo | Verificação |
|---|---|---|---|
| 001 | `marco-001-worker-pesquisa` | Worker Playwright em página fictícia | Testes de validação e extração local com Chromium |
| 002 | `marco-002-api-postgres` | API Java 21, PostgreSQL, cadastro de tema e job | Testes Java e integração local com PostgreSQL |
| 003 | `marco-003-aprovacao-afiliado` | Pombo simulado, aprovações de tema/produto/link manual e submissão selecionada pelo worker | Testes Java/Python e fluxo simulado com PostgreSQL |
| 004 | `marco-004-fontes-tendencias` | Google Trends RSS, conectores YouTube/GA4 e análise explicável | Testes simulados e consulta real ao feed Google |
| 005 | `marco-005-filtro-compras` | Filtro auditável para assuntos com possível relação com compras | Testes unitários e consulta real ao feed Google |
| 006 | `marco-006-produtos-mencionados` | Distinguir contexto de produto citado e agrupar referências | Testes com exemplos reais e deduplicação |
| 007 | `marco-007-status-arquitetura` | Atualização da fase 0 e checklists | Revisão documental do código e dos testes registrados |
| 008 | `marco-008-lumi-evidencias` | Evidências e análise Lumi local em aprovação | CPU real, PostgreSQL e Pombo simulado |
| 009 | `marco-009-revisao-youtube-lumi` | Revisão de políticas YouTube e licença Lumi | Fontes oficiais consultadas; implementação pendente |
| 010 | `marco-010-aprovacao-avaliacao` | Cenários simulados de aprovação e avaliação exploratória Lumi | PostgreSQL e Pombo simulado; execução real do Lumi pendente no terminal do operador |
| 011 | `marco-011-criterios-lumi` | Critérios de relevância e cautela do Lumi | Quatro casos com modelo real; ressalva sobre datas requer novo teste |
| 012 | `marco-012-relevancia-lumi` | Análise sem datas e métricas na entrada do modelo | Quatro casos fictícios com Lumi real e testes do worker |
| 013 | `marco-013-conectividade-zero-trust` | Decisão e pendências de conectividade Cloudflare Zero Trust | Revisão documental; rede ainda não implantada |
| 014 | `marco-014-access-pombo` | Credenciais Access opcionais para API do Pombo e roteiro de rede | Testes Java; túnel e callback ainda não validados |
| 019 | `marco-019-teste-callback` | Aceitar teste HMAC do Pombo sem decisão | Testes Java; rota de retorno real pendente |
| 020 | `marco-020-proxy-callback` | Proxy loopback exclusivo ao webhook para túnel dedicado | Testes Python locais; túnel e callback reais pendentes |

A tag 003 não comprova funcionamento com WhatsApp ou Shopee reais. A automação do Pombo está desativada por padrão e depende de configuração, rede, conta, credenciais e testes reais. A VM permanece para uma fase posterior conforme preferência do usuário.

## Comandos usados para registrar o marco 003

```bash
git add api worker-pesquisa docs/arquitetura/marcos.md
git commit -m 'feat: integrar aprovacoes e link manual de afiliado'
git tag -s marco-003-aprovacao-afiliado -m 'Marco 003: aprovacoes e link manual'
```

Verificar assinaturas com a configuração de `gpg.ssh.allowedSignersFile` adequada; o GitHub exige chave de assinatura cadastrada e regras de proteção para impor assinaturas no servidor.

O override do Pombo foi atualizado para o commit `5f82b0f`; a migração 18 foi testada em PostgreSQL isolado. A implantação real ainda depende de backup e validação no servidor.

Marco `marco-024-consulta-aprovacoes`: registro do callback real de teste e consulta de vencimento efetivo; validado em PostgreSQL isolado, sem renovação automática.

Marco `marco-025-prazo-10h`: prazo máximo de dez horas, expiração auditada e renovação idempotente via API, com revisão explícita para produto/link; testes com PostgreSQL isolado e Pombo fictício. A V6 encurta pedidos antigos pendentes; renovação e aviso de vencimento pelo WhatsApp continuam pendentes.

Marco `marco-026-api-docker`: API, PostgreSQL e proxy opcional no Compose com reinício e teste de callback em projeto descartável; migração da instância do usuário ainda pendente.
