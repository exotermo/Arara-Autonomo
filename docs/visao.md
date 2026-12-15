# Visão do Arara (14/12/2026)

O Arara pesquisa tendências de compra, escolhe um produto afiliado e produz um vídeo curto de humor em 3D. Depois publica nas plataformas. Toda decisão importante passa por uma aprovação humana no WhatsApp, pelo Pombo.

- **Diagramas:** o [fluxo atual](arquitetura/fluxo-atual.mmd) mostra o que roda hoje, e o [fluxo planejado](arquitetura/fluxo.mmd) mostra o destino final.
- **Instalação:** está em [instalação](instalacao.md), e o histórico, em [marcos](arquitetura/marcos.md).

## Estado por etapa

| Etapa | Estado | Testado de verdade | Próximo passo |
|---|---|---|---|
| Pesquisa (YouTube, Trends, Lumi) | ✅ pronto, disparo manual | sim | agenda automática e cotas |
| Produto e link afiliado Shopee | 🟡 conector pronto | só em formulário fictício | conta de afiliado aprovada e conversão real |
| Roteiro (Lumi 4B) | 🟡 formato v2 pronto (marco 050) | testes com Lumi simulado; o piloto antigo saiu incoerente | gerar um roteiro v2 real com o Lumi e você aprovar no WhatsApp |
| Vozes e legendas | 🟢 duas vozes e dois estilos (marco 051) | Kokoro real e legenda renderizada | conferir num episódio real |
| Cena 3D (Claude + Blender) | 🟡 consertada (marco 052) | `--teste` em cena real aprovado e conferido quadro a quadro | episódio real pelo gateway; produto modelado segundo `produto.visual`; limites de rotação no ombro e no cotovelo ficaram de fora |
| Montagem e verificação | ✅ pronto | sim | incluir as checagens novas do 052 |
| Prévia, aprovação e vídeo final no WhatsApp | ✅ pronto | sim | — |
| Kit (quadros, textos, thumbs) | ✅ pronto | sim | refazer com o roteiro v2 |
| Publicação: YouTube Shorts | ⏸️ pausado, funciona | 1 vídeo privado | thumb (verificar canal) e auditoria da API para publicar em público |
| Publicação: TikTok | ⏸️ pausado, funciona | 1 vídeo "Somente você" | divulgação comercial e rótulo de IA antes do público |
| Publicação: Facebook e Instagram | ⬜ pendente | não | app Meta, token de Página, Instagram profissional |
| Publicação: Kwai | ⬜ pendente | não | login e calibração do roteiro |
| Comentários e métricas | ⬜ planejado | não | — |

**Ordem de trabalho:**
1. Organização (marco 049);
2. Roteiro v2 (050);
3. Vozes e legendas (051);
4. Conserto da animação (052);
5. Novo episódio piloto, analisado quadro a quadro;
6. Religar a publicação, destino por destino.

## Ideias anotadas (ainda não planejadas)

- **Progresso da produção no WhatsApp**: feito no marco 054 (barra por etapa, render em quartos, até 12 mensagens
  por versão).

## Plataforma (venda de vídeos 3D)

Plano aprovado em 14/12/2026: clientes pedem pela web, aprovam e acompanham pelo WhatsApp; render em GPU alugada
sob demanda; presets de animação para baixar o custo do Claude; em paralelo com os vídeos de afiliado. Oferta,
regras e custos em [plataforma/produto.md](plataforma/produto.md). Três frentes na landing, com selo de status: vídeo 3D por roteiro, vídeo com link e postagem, IA de itens da semana
(detalhes em produto.md; prompt da landing para o Codex em [plataforma/prompt-landing-codex.md](plataforma/prompt-landing-codex.md)).
Marcos: 055 (produto e custos), 056 (vídeos de até
3 min em atos), 057 (presets), 059 (worker de GPU em contêiner), 058 (web, conta, pagamento).

## Quem faz o quê

| Papel | Responsável |
|---|---|
| Tendências, roteiro e textos de publicação | Lumi 4B local |
| Cena, animação, render e quadros | Claude (exclusivo, ver `AGENTS.md`) |
| Thumbnails estáticas | Codex |
| Aprovações (tema, produto, roteiro, vídeo, publicação por destino) | operador no WhatsApp |
| Login, 2FA e CAPTCHA nas plataformas | sempre o operador; nada é contornado |

## Regras que valem sempre

- **Segredos:** nunca no Git, em logs ou em mensagens. Tokens ficam em `~/.config/arara/` (0600).
- **Publicação:**
  - nada é publicado sem aprovação do destino;
  - um envio em estado desconhecido nunca é repetido sozinho;
  - o ensaio para antes do clique final.
- **Vozes:** sem vozes da Microsoft; a narração é Kokoro local.
- **Serviços:** os serviços systemd ficam documentados e só são instalados com autorização.

## Onde fica cada coisa

| Pasta | Conteúdo |
|---|---|
| `api/` | API Java 21, migrações Flyway, testes de ciclo de vida em `api/tests/` |
| `worker-pesquisa/` | pesquisa, agente de roteiro, conectores Playwright |
| `producao-audiovisual/` | contrato do pacote, esteira, Blender (personagem, acervo, animação), gateway de cena, worker |
| `publicacao/` | kit (textos e thumbs) e publicador (YouTube API, Meta API, navegador) |
| `docs/` | este mapa, instalação e arquitetura |
| `experimentos/` | testes de animação, voz e vitrine (versionados) e cenas geradas por episódio em `experimentos/roteiros/` (não versionadas) |
| `~/arara-producao/` | saídas locais por pacote (vídeos, quadros, kits, screenshots); fora do Git |
