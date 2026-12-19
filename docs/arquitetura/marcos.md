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
| 015 | `marco-015-dashboard-pombo` | Preparação do dashboard Pombo para acesso pelo túnel | Configuração e teste local do encaminhamento |
| 016 | `marco-016-cors-pombo` | Configuração de CORS para o dashboard | Validação local de origem e acesso |
| 017 | `marco-017-teste-acesso-pombo` | Diagnóstico autenticado do acesso ao Pombo | Usuário validou Access, OAuth e identidade sem envio |
| 018 | `marco-018-identificacao-arara` | Identificação e configuração da integração Arara | Configuração de integração para chamadas autenticadas |
| 019 | `marco-019-teste-callback` | Aceitar teste HMAC do Pombo sem decisão | Testes Java; rota de retorno real pendente |
| 020 | `marco-020-proxy-callback` | Proxy loopback exclusivo ao webhook para túnel dedicado | Testes Python locais; túnel e callback reais pendentes |
| 021 | `marco-021-compose-cloudflared` | Compose para túnel dedicado no Fedora | Usuário confirmou conector ativo |
| 022 | `marco-022-config-callback` | Configuração de acesso ao callback | Preparação de credenciais e rota protegida |
| 023 | `marco-023-imagens-pombo` | Preparação de imagens atualizadas do Pombo | Usuário implantou core e confirmou migração 18 |
| 024 | `marco-024-consulta-aprovacoes` | Consulta de aprovações e vencimento efetivo | Testes isolados; usuário confirmou callback WEBHOOK_TEST real com 202 |
| 025 | `marco-025-prazo-10h` | Expiração de dez horas e renovação via API | PostgreSQL isolado e Pombo fictício; renovação WhatsApp pendente |
| 026 | `marco-026-api-docker` | API, PostgreSQL e proxy no Compose | Teste isolado com callback e recuperação; migração do ambiente do usuário a confirmar |
| 027 | `marco-027-documentacao-progresso` | README e visão de progresso | Revisão documental |
| 028 | `marco-028-status-notificacao` | ID da mensagem Pombo e consulta do job por aprovação | Testes Java e integração isolada; entrega real ainda não consultada |
| 029 | `marco-029-esteira-audiovisual` | Esteira audiovisual (Blender/Kokoro/legendas/montagem/verificação), contrato proposto com o Arara e episódio-teste "cabo curto" | Testes unitários, regressão com a v3 e execução local completa do episódio; integração com a API não implementada; nada publicado |
| 030 | `marco-030-rig-acervo-worker` | Rig completo do personagem e queda com ragdoll, acervo de ativos com catálogo, pausas e bipe parcial, destaque amarelo nativo no FilmCraft, worker audiovisual com API falsa, termos de uso e contexto para o Codex | 25 testes unitários, regressões do quarto e da v3 (SSIM ≥ 0,998), worker de ponta a ponta contra a API falsa e render completo do episódio 01 v2; endpoints na API real não implementados; nada publicado |
| 031 | `marco-031-api-producao` | Aprovação de roteiro, reserva, heartbeat e resultado persistidos pela API | PostgreSQL descartável e Pombo simulado, incluindo concorrência e expiração |
| 032 | `marco-032-documentacao-producao` | Documentação da integração e do piloto pendente | Conferência dos links locais e histórico Git |
| 033 | `marco-033-protagonista` | Protagonista fixo: cotovelo articulado (fim do "boneco de posto"), pulso e punho limitado, 5 figurinos (moletom, pijama, camiseta e bermuda, social, avental), ficha visual e sugestões de nome testadas no Kokoro | 31 testes unitários, regressão da v3 idêntica (SSIM 1,0 contra o marco 030), folhas da ficha inspecionadas, quadros do episódio 01 conferidos com o rig novo |
| 034 | `marco-034-biblioteca-animacao` | Biblioteca de animação do protagonista: fala com visemas, piscadas, respiração e microssacadas automáticas; 8 reações cômicas; andar com pés plantados, virar, sentar, levantar e deitar; mãos e objetos (episódio 01 migrado); bíblia de estilo; ações no catálogo | 41 testes unitários, episódio 01 idêntico depois da migração (SSIM ≥ 0,99998), regressão da v3 idêntica, vitrine animada de 9,6 s com fala sincronizada e folha das 12 ações conferidas |
| 035 | `marco-035-cenarios` | Cenários reutilizáveis: 42 ativos novos (cozinha, home office, sala de estar, banheiro, garagem, parque) com âncoras de assento; casca genérica de cômodo; 7 presets com luz, figurino, marcas e planos de câmera com nome (`Camera.plano`); presets de luz `dia_interno`, `noite_interna`, `externo_sol`; avental ajustado ao tronco; `mostrar_produto` centraliza o objeto | 46 testes unitários (presets validados contra o catálogo), 62 ativos construídos sem erro, folhas dos 7 cenários em plano geral e médio conferidas, regressão da v3 idêntica (SSIM 1,000) |
| 036 | `marco-036-aprovacao-whatsapp-real` | Decisão de tema no chat próprio com o sidecar Pombo `8bfb11a` | Pedido aprovado e projeto em `TOPIC_APPROVED` no PostgreSQL em 10/12/2026 às 15:23:12 (São Paulo) |
| 037 | `marco-037-apelidos` | Protagonista sem nome fixo: 20 apelidos aprovados pelo usuário (um por episódio, ligado ao produto) com artigo, tema, cenário sugerido, cautelas e ajustes de pronúncia para o Kokoro `pm_santa` | 48 testes unitários (lista e campos validados contra os presets), pronúncia dos 20 apelidos gerada e conferida pelos fonemas |

A tag 003 não comprova funcionamento com WhatsApp ou Shopee reais. A automação do Pombo está desativada por padrão e depende de configuração, rede, conta, credenciais e testes reais. A VM permanece para uma fase posterior conforme preferência do usuário.

## Comandos usados para registrar o marco 003

```bash
git add api worker-pesquisa docs/arquitetura/marcos.md
git commit -m 'feat: integrar aprovacoes e link manual de afiliado'
git tag -s marco-003-aprovacao-afiliado -m 'Marco 003: aprovacoes e link manual'
```

Verificar assinaturas com a configuração de `gpg.ssh.allowedSignersFile` adequada; o GitHub exige chave de assinatura cadastrada e regras de proteção para impor assinaturas no servidor.

Marco `marco-039-verificacao-produto`: consulta do anúncio direto com Chromium/Playwright e comparação do nome com Lumi local antes da submissão pelo worker Python. O anúncio do piloto caiu em revisão manual. A validação positiva de uma oferta real da Shopee continua pendente.

Marco `marco-040-worker-api-real`: worker do Claude e API Java em ambiente isolado. A execução de Cabo curto com `--teste` retornou PRODUCED_PARTIAL, renovou o lease três vezes e permitiu conferir seis artefatos contra o resultado no PostgreSQL.

Marco `marco-043-conversor-afiliado`: conector Playwright para conversão assistida,
perfil separado, registro de tentativas e submissão vinculada ao candidato e à
versão. Formulário fictício e API testados. Conta real e interface do portal pendentes.

Marco `marco-046-kit-publicacao`: kit de publicação.
- Quadros 1080×1920 renderizados pela esteira.
- Textos por destino propostos pelo Lumi; o código corta, remove URLs e acrescenta a divulgação de afiliado.
- Thumbs do Codex com conferência e fallback em Pillow.
- V13 cria destinos ligados pelo operador e um pedido `PUBLICATION` por destino no WhatsApp, com a thumb.

Marco `marco-047-publicador`: publicador.
- Meta (Instagram Reels/Stories e Facebook Reels) pela API Graph, com upload resumável.
- YouTube Shorts, TikTok e Kwai pelo navegador, com roteiro em JSON.
- O ensaio não clica em publicar; `UNKNOWN` nunca se repete; a reconciliação é feita pelo operador.
- Testado com Playwright real em páginas falsas, Graph falso e ponta a ponta com a API. Nenhuma plataforma real foi chamada.

Marco `marco-048-youtube-api`: YouTube pela API oficial.
- O Google recusou o login no navegador automatizado; não contornamos a detecção.
- `YOUTUBE_SHORTS` e `YOUTUBE` passam a usar a YouTube Data API v3, com OAuth de app instalado (loopback + PKCE) autorizado pela pessoa no navegador normal.
- Upload resumável com retomada, thumb por `thumbnails.set` e só privado até a auditoria.
- Testado contra um Google falso; o navegador fica só para TikTok e Kwai.

Marco `marco-049-organizacao`: documentos de visão, instalação do zero e fluxo atual em Mermaid; destinos de
publicação desligados até decisão do operador.

Marco `marco-050-roteiro-v2`: roteiro com narrador e personagem (contrato 0.3).
- O Lumi recebe um exemplo completo e a estrutura problema → tentativa → produto em uso → piada.
- O código recusa roteiro sem as duas vozes, sem o produto citado e em cena, ou com apelido de outro tema; termos
  ofensivos viram ressalva para o operador.
- Um revisor Lumi dá nota de coerência; abaixo de 4 a proposta volta com o motivo.
- A aprovação no WhatsApp mostra fala por fala, quem fala, o produto na tela e a nota.

Marco `marco-051-duas-vozes`: narrador `pm_alex` e personagem `pm_santa` no Kokoro, `quem` em cada palavra, boca só
nas falas do personagem (fechada no silêncio) e legenda em dois estilos.

Marco `marco-052-animacao-3d`: animação sem atravessar o corpo e produto preso na mão.
- `p.alvo()` empurra o alvo da mão para fora do tronco e da cabeça (`livre=True` desliga).
- `mostrar_produto` pega o produto (Child Of no osso da mão), abre o cotovelo e aceita altura e lateral.
- Telemetria com BVH acusa antebraço, mão ou dedos dentro do corpo (`INTERPENETRACAO`); a telemetria de rosto e
  produto acusa produto pequeno, na boca ou fora de quadro (`PRODUTO_ILEGIVEL`). As duas reprovam no `--teste`.
- O modelo de cena mostra o produto na fala `mostra_produto`, no plano médio, ao lado do rosto, e o mantém até o fim.
- O `--teste` limpa os quadros antigos (sobras de outra rodada entravam na folha de conferência).
- Testado com cena real (banheiro, figurino moletom, pacote 0.3 de duas vozes): `--teste` aprovado e folha
  conferida quadro a quadro.

Marco `marco-053-produto-em-uso`: os pontos fracos do v11 aprovado (14/12/2026).
- `objetos.rolo_fita` (espiral de fita estreita, textura de velcro em `materiais.velcro`, núcleo colorido e ponta
  solta) e `objetos.tira_fita` (pedaço fechado em volta do feixe): o rolo deixa de parecer papel toalha.
- `H.usar_produto` + `cam.close_produto`: o produto (ou o uso) em close, ao lado do rosto e no terço de cima do quadro.
  `mostrar_produto` põe o lateral para o lado da mão **na imagem** e limita a 0,40 m do ombro (cotovelo dobrado).
- `H.baixar_produto` desce para perto do quadril com o cotovelo dobrado; `H.segurar_vivo` mantém a mão em movimento.
- Telemetria dos braços e `BRACO_DURO` no `--teste`: braço esticado no limite por 1 s ou congelado no ar por 4 s
  (no v11: 19,9–22,7 s esticado e 23,1–31,1 s congelado).
- `PRODUTO_ILEGIVEL` também quando o produto fica na faixa da legenda; a zona `"uso"` da telemetria conta como produto
  e entra nas zonas protegidas da legenda.
- `facepalm` e `comemorar` atravessavam a cabeça (todo episódio novo começava reprovado): corrigidos, e um teste roda
  cada reação da biblioteca sem contato.
- Modelo de cena testado com o pacote do v11: `--teste` aprovado e close conferido na folha.

Marco `marco-054-progresso-whatsapp`: barra de progresso da produção no WhatsApp.
- `POST /api/v1/production-packages/{id}/progress` (`etapa`, `pct`, `faixa`, `texto`) vira `NOTIFY_ALERT` com
  dedupe `progresso:<pacote>:<versão>:<etapa>:<faixa>`, no máximo 12 por versão, só com o pacote em produção.
- `esteira/progresso.py`: peso de cada etapa, barra `▓▓▓▓▓░░░░░ 66%` e `progresso.json` na saída. A esteira grava a
  etapa atual e, no render, os quadros prontos; o worker lê a cada 1 s e repassa (render só em 25/50/75%).
- O gateway avisa o início de cada tentativa da cena e o teste aprovado. Erro de rede no progresso nunca derruba a
  produção.
- `episode_lifecycle.py` confere as mensagens e a deduplicação. Os testes de integração voltaram a passar com o
  formato v2 do roteiro (fixture antiga, de antes do marco 050) e o Lumi simulado como escritor e revisor.


Marco `marco-055-produto-custos`: [produto e custos da plataforma](../plataforma/produto.md); o gateway grava
`usage` e `modelUsage` de cada chamada do Claude.

Marco `marco-058a-painel`: painel web com o fluxo de criação ([web/README.md](../../web/README.md)).
- `web/` (React, TypeScript, Vite): lista de projetos com a linha de etapas (pedido → tema → produto → link →
  roteiro → cena 3D → render → vídeo), filtros, assistente **Novo vídeo** em 4 passos e página do projeto com
  progresso, prévia, pedido, aprovações e histórico. Atualiza sozinho a cada 4–5 s.
- API: `DashboardController` (`/api/v1/dashboard/...`) só lê, exceto o rascunho do assistente. V15 cria
  `content_project.brief` e `origin` (AFILIADO/CLIENTE) e a tabela `production_progress` (último progresso de cada
  pacote, gravado mesmo quando o WhatsApp já atingiu o limite).
- O brief vira o tema da pesquisa (produto + ideia) e o briefing do roteiro (uso real, ideia, tom e apelido sugerido).
- Token da API só no proxy do Vite; painel local até as contas de cliente (058b).
- Testes: `DashboardControllerTest`, cenário `scenario_painel` e checagens do painel em `episode_lifecycle.py`,
  vitest das etapas e da validação do assistente.

Marco `marco-057-presets`: presets de animação ([presets/README.md](../../producao-audiovisual/presets/README.md)).
- `producao-audiovisual/presets/*.json` + `presets.py` (validação sem Blender): reações por fala, planos, tremor,
  ritmo do produto, fecho e modo do Claude. Quatro presets: `padrao`, `caos_total`, `demonstracao_calma`, `claude_livre`.
- `modelo_cena.py` lê `preset.json`; o `padrao` reproduz o comportamento anterior.
- Gateway: com `claude: so_se_falhar` roda o `--teste` no modelo como está e só chama o Claude se reprovar (custo zero
  quando passa); `sempre` e `nunca` também existem. `cena_registrada.json` guarda preset e se usou o Claude.
- Escolha pelo painel: `brief.preset` → contexto da tarefa de roteiro → `visual.preset` do pacote.
- Testes: `test_presets.py`, gateway, reações x registro, cenários `scenario_preset` (sem Claude e com ajuste).
- Achados ao testar os presets no v11 (`--teste` real): o modelo de cena deixava o protagonista fora de quadro por mais
  de 10 s no escritório (planos do cenário miram a mobília): novo plano `personagem` e checagem
  `PERSONAGEM_FORA_DE_QUADRO`; o corte da câmera para o produto baixado passou a ocorrer antes da descida (o produto
  cruzava a legenda); `desmaiar` ganhou `volta` (sem ela o braço atravessava o corpo ao interpolar para a próxima reação).
  `padrao`, `caos_total` e `demonstracao_calma` passam o `--teste` sem Claude.

## marco-065-estudio-tres-frentes (15/12/2026)
- Redesenho do `web/` (Arara estúdio): navegação lateral com as três frentes (Roteiro → Vídeo 3D, Vídeo + link +
  postagem, Radar de produtos) mais Presets e Integrações; cada frente tem cor e ícone (`data-frente`), a mesma marca
  e fonte da landing, selos de status honestos (Disponível / Em construção / Em breve) e página Início com métricas,
  "Precisa de você", produção em andamento e último vídeo aprovado.
- Cartão de projeto com miniatura da prévia e "próxima ação sua" (`proximaAcao`); página do projeto com bloco "Sua vez".
- Arquivar/desarquivar projeto (V16, `POST /dashboard/projects/{id}/archive`, `?arquivados=true`): só esconde da lista.
- Frentes 2 e 3 são páginas de status por enquanto; o banco e o Radar chegam nos marcos 060 a 066 (plano em andamento).

## marco-067-login-2fa (15/12/2026)
- Login por convite com senha Argon2id (sal por senha), TOTP obrigatório (RFC 6238, testado com os vetores), códigos de recuperação,
  sessões por cookie HttpOnly revogáveis, limite de tentativas e CSRF; `content_project.owner_id` e isolamento entre usuários (V17).
- Painel: Login, Convite (QR do autenticador e códigos), Minha conta (senha, códigos, sessões). O proxy do Vite deixou de injetar o token.
- Detalhes e variáveis em `docs/arquitetura/autenticacao.md`; `scripts/criar-convite.sh`; teste `api/tests/auth_lifecycle.py`.

## marco-060-radar-api (15/12/2026)
- V18 (`radar_niche`, `radar_run`, `radar_signal`, `radar_product`) e `RadarController`: o worker grava só com o token de serviço
  (`/api/v1/radar/**`, sessão de usuário recebe 403); o painel lê em `/api/v1/dashboard/radar/**` e só administrador decide.
- Sinais idempotentes por dia, produtos com upsert por marketplace+URL que preserva a decisão do operador, nichos sugeridos que o worker não religa.
- Teste: `api/tests/radar_lifecycle.py`. Próximos: 061 coletores públicos e score, 062 funil Lumi, 063 Playwright, 064 nichos e painel.

## marcos 061–064: motor de pesquisa de produtos (15/12/2026)
- 061 nichos semente, score determinístico e coletores de tendência; 063 Mais vendidos da Amazon BR com Playwright (Shopee e Mercado Livre bloqueiam: status BLOQUEADO);
  062 funil do Lumi com avaliação em 60 títulos (híbrido: 76,7 % de nicho); 064 sugestão de nichos específicos e página Radar do painel com "Criar vídeo".
- Primeira coleta real: 30 produtos de Cozinha pontuados. Detalhes e números em `docs/arquitetura/radar.md`.
- Pendente: credenciais das APIs de afiliados (Shopee, Mercado Livre) e `YOUTUBE_API_KEY`.

## Marcos 068 e 069 — uso e custos da conta e Arquivos (15/12/2026)

- **068 (V19 `usage_event`)**: o gateway registra o custo do Claude de cada tentativa de cena (`total_cost_usd` do CLI, equivalente em API, só estimativa) e o worker registra os segundos de render (`ARARA_GPU_USD_HORA`, padrão 0 na GPU local). `POST /production-packages/{id}/usage` (serviço) é idempotente por `fonte+chave` e herda o dono do projeto; `GET /me/uso?mes=YYYY-MM` devolve total em USD e BRL (`ARARA_USD_BRL`, câmbio manual), por tipo, por dia, por vídeo e armazenamento. Painel: aba "Uso e custos" em Minha conta. Nada é cobrado ainda.
- **069 (V20 `user_file`)**: o vídeo final aprovado vai do worker para o volume `arara_files` em streaming (`PUT /production-packages/{id}/final-file`, até 1 GiB, SHA-256 e tamanho conferidos contra o `package_final`, arquivo temporário e renome atômico). Cota de 10 GiB por usuário (`app_user.quota_bytes`): estourou, 413 e o worker tenta de novo no ciclo seguinte; o original continua na máquina que renderizou. Página **Arquivos**: lista, barra de cota (alerta a 80%), Baixar (com Range) e Excluir irreversível com confirmação digitada; vídeo com publicação pendente não se exclui. Arquivos de projeto sem dono só o administrador vê e não contam na cota. Prévias (≤ 14 MB no banco) ficam fora da cota.
- Testes: `api/tests/arquivos_lifecycle.py` (envio, adulteração, cota, isolamento, Range, exclusão, publicação em andamento, uso idempotente), `producao-audiovisual/testes/test_arquivos_uso.py`, suítes anteriores intactas.
- Pendente: importar o vídeo v11 aprovado para a conta (só por ordem do usuário) e uso retroativo dos `claude-N.json` antigos.

## Marcos 072–074 — Radar amplo, limpeza e navegação assistida (15/12/2026)

- 072: Amazon em profundidade (18 departamentos, 2 páginas, novidades, em alta, 8 subcategorias), 36 nichos semente, filtros/busca/paginação no painel. Coleta real: 4.059 produtos, 60 nichos sugeridos, banco em 29 MB.
- 073: `RadarLimpeza` a cada 30 h (retenção 30 dias). Falha encontrada na primeira execução real: a regra apagou os nichos sugeridos recém-gerados (sem produto ligado); corrigida para usar `updated_at`, com teste, e as sugestões foram regeradas.
- 074: Shopee e Mercado Livre pela navegação assistida (`radar abrir` + `rodar --assistido`); sem disfarce, bloqueio vira BLOQUEADO. Seletores ainda sem validação em página real.
- 075: coletor da Shopee pela API oficial de afiliados (`shopee_api.py`; vendas e comissão reais no score). Sem credenciais não foi validado contra a API real; testado com respostas simuladas.
- 076: coletor do Mercado Livre pela API oficial (`ml_api.py`), mais vendidos por categoria; sem credenciais não foi validado contra a API real.
- 077: importador do Feed de produto da Shopee (`feed_shopee.py`, `rodar --fonte shopee_br --feed`, links em SHOPEE_FEED_URLS): CSV oficial de ~200 MB por feed lido em streaming, filtros (novo, nacional, nota ≥ 4,6, loja ≥ 4,5, R$ 15–300, sem risco), top 100 por nicho por curtidas. Real: 3.489 produtos Shopee. O feed não traz vendas nem comissão (curtidas são proxy).
- 078: importador de páginas salvas à mão da Central de afiliados do Mercado Livre (`ml_afiliados.py`, `radar importar-ml ARQUIVO...`): lê os cartões embutidos (título, preço, avaliação, vendas e % de ganho reais), sem automação. Real: 18 produtos de uma página.
- 079: bookmarklet do Mercado Livre (`scripts/bookmarklet-ml.*`) + `importar-ml --pasta [--observar]`. Não é automação do site (o ML barrou); roda no navegador do usuário a cada clique. Seletores não testados na página viva.

## Marco 080 — Radar por usuário: aprovar, acompanhar e produtos ligados ao nicho sugerido

- V21: `radar_decision` (decisão por usuário, substitui `radar_product.status` global), `radar_follow` (nichos acompanhados por usuário) e `radar_product.subnicho_id`. Quem já tinha clicado em Acompanhar virou seguidor; os sugeridos voltam a `ativo=false` (curadoria do admin).
- Causa do "cliquei em Acompanhar e nada aconteceu": o nicho sugerido era só um grupo, sem produtos ligados, e a tela não mostrava retorno. Agora `sugerir` envia os ids dos produtos do grupo (`produtosIds`), `POST /dashboard/radar/niches/{id}/seguir` devolve a contagem e a tela avisa o resultado.
- Botão **Aprovar** no cartão (qualquer usuário); abas Para avaliar, Aprovados (aprovados + com vídeo) e Descartados são do próprio usuário. O serviço não decide.
- Limpeza dos 30 dias preserva produtos aprovados por alguém, nichos acompanhados e subnichos com produtos.
- Teste: `api/tests/radar_lifecycle.py` ampliado (decisão e seguir isolados por usuário, 403 sem sessão/CSRF, 404, subnicho).

## Marco 081 — Frentes por usuário (permissões)

- V22: `app_user.frentes` (`VIDEO3D`, `LINK`, `RADAR`; contas existentes mantêm tudo) e `user_invite.frentes` (convite sem frentes = só `VIDEO3D`). Administrador e token de serviço têm todas.
- `Acesso.exigirFrente` (403 com o nome da frente): Radar inteiro (`RADAR`), criar vídeo (`VIDEO3D`) e vídeo com link de afiliado (`LINK`; sem ela o padrão de `origin` vira `CLIENTE`). A consulta é feita a cada chamada, então a mudança vale sem novo login.
- Painel do administrador: `GET /dashboard/admin/users`, `PUT /dashboard/admin/users/{id}/frentes`, `POST /dashboard/admin/invites` (só USER; convite de administrador continua só pelo token de serviço). Aba "Usuários e frentes" em Minha conta; menu marca "não contratada" e a página explica.
- `/me` devolve `frentes`. Teste: `api/tests/permissoes_lifecycle.py`. Sem cobrança ainda: só controle de acesso.

## Marco 082 — borda HTTPS com nginx

- `edge` (nginx sem privilégio, `read_only`, `cap_drop ALL`) com TLS 1.2+ e CA local (`infra/edge/gerar-certificados.sh`); painel estático sem sourcemap; CSP, HSTS e demais cabeçalhos; `limit_req` (login 30/min, API 20/s) e `limit_conn`; sem log de acesso.
- Só as rotas de usuário chegam à API; o resto responde 404 na borda. A API continua em `127.0.0.1:8085` para workers e scripts (desvio do plano: não retirei essa porta porque o Radar, o worker audiovisual e os testes dependem dela).
- `Autenticacao.ip` passa a usar `X-Real-IP` só quando o pedido vem de endereço privado (a borda), para o limite de tentativas contar o cliente real e não o contêiner.
- Verificação: `scripts/testar-borda.sh` (captou e corrigiu um `root` faltando em `/assets/`).
- Pendente do usuário: `ARARA_ALLOWED_ORIGINS`/`ARARA_COOKIE_SECURE` no `.env`, domínio e hostname no conector Cloudflare.

## Marco 083 — planos, pedido e Pix pelo Mercado Pago

- V23: `plan` (R$ 80 Vídeo 3D, R$ 120 Vídeo + produto + postagem, R$ 100 Radar mensal; preços em centavos no banco), `purchase_order` e `payment_event`.
- Rotas públicas (sem conta): `GET /api/v1/public/planos`, `POST /public/pedidos` (exige aceite dos termos e `X-Arara`), `GET /public/pedidos/{token}` e `POST /public/mercadopago/webhook`. O token do comprador só aparece na criação e fica em hash no banco.
- **Pagamento só vale pela consulta na fonte** (`GET /v1/payments/{id}`), nunca pelo corpo do webhook: o pagamento precisa trazer o `external_reference` do pedido e o valor exato, e `PAGO` acontece uma vez. Limites: até 3 pedidos em aberto por e-mail e 10 por IP por hora; conferência no máximo a cada 5 s por pedido.
- Reembolso total pelo administrador (`POST /dashboard/admin/orders/{id}/refund`, chave de idempotência própria). Página pública `#/comprar` com QR do Pix e confirmação automática.
- **Não verificado:** a documentação oficial lida confirma a criação, a consulta e o reembolso por `/v1/payments`, mas não traz o manifesto da assinatura `x-signature` nem o caminho do QR na resposta. A assinatura (manifesto de memória) é só registrada como sinal e não decide nada; o caminho `point_of_interaction.transaction_data.qr_code` precisa ser confirmado com uma cobrança de teste real. O Mercado Pago marca `/v1/payments` como legado em favor da Orders API; avaliar a troca depois.
- Teste: `api/tests/pagamento_lifecycle.py` com Mercado Pago simulado (valor divergente e pedido alheio não liberam, repetição não paga duas vezes, reembolso uma vez, provedor fora do ar).

## Marco 084 — vagas diárias, acesso comprado e convite por e-mail

- **Vagas:** `ARARA_VAGAS_DIA` (5) conta pedidos pagos hoje (fuso de São Paulo) e Pix em aberto (seguram a vaga por até 35 min), sob bloqueio da transação (`pg_advisory_xact_lock`). Acabou: o pedido entra como `ESGOTADO` (lista de espera, nada é cobrado). Teste com 8 compras simultâneas: 5 reservam, 3 esperam.
- **Acesso comprado (V24 `entitlement`):** pedido `PAGO` libera as frentes do plano por 30 dias para a conta com aquele e-mail (existente ou futura); planos por vídeo dão 1 crédito, gasto ao criar projeto (devolvido se a criação falhar). `Acesso.frentesDe` = frentes da conta + planos vigentes. Frente concedida pelo administrador não gasta crédito.
- **Convite só por e-mail:** conta nova recebe convite de 7 dias (sem frentes fixas, só o plano); conta existente recebe aviso. O link não aparece na página do comprador, para ninguém criar conta com e-mail alheio só por pagar. Marcar `PAGO` e liberar o acesso são uma transação.
- **E-mail:** fila `email_outbox` e `EmailWorker` (SMTP com STARTTLS obrigatório quando há senha); texto e link são apagados do banco depois do envio; sem SMTP o administrador vê e copia o convite na aba **Pedidos** (Minha conta), onde também reembolsa, gera novo convite e vê as vagas do dia.
- Teste: `pagamento_lifecycle.py` ampliado com SMTP simulado, conta criada pelo convite, crédito consumido e plano vencido.

## Marco 085 — termos, reembolso e fechamento

- Página pública `#/termos` (rascunho do texto do `produto.md`, sujeito à revisão jurídica) ligada ao aceite do checkout.
- Reembolso (pelo administrador ou detectado na conferência) revoga na hora o plano comprado, os créditos e o convite ainda não usado; coberto em `pagamento_lifecycle.py`.
- Pendências para vender de verdade: domínio e hostname no conector Cloudflare; credenciais de teste do Mercado Pago e uma cobrança real de teste (confirmar o caminho do QR e a assinatura do webhook); SMTP; revisão jurídica dos termos; `ARARA_ALLOWED_ORIGINS`, `ARARA_COOKIE_SECURE`, `ARARA_PUBLIC_URL` no `.env`.

## Marco 086 — vitrine pública (ver antes de pagar)

- `#/demo` (sem conta): vídeos de exemplo (arquivos `.mp4` na pasta `demo-videos/`, montada somente leitura em `/data/demo`; não vão para o Git) e amostra do Radar: o visitante escolhe um nicho semente e vê **3 produtos reais** com o porquê da nota, sem link de afiliado, comissão nem a lista completa.
- API `GET /api/v1/public/demo/{videos,videos/{arquivo},nichos,radar}`; nome de arquivo restrito (`[a-z0-9-]+.mp4`), sem sair da pasta nem por link simbólico, Range atendido. Borda libera só essas rotas. Teste: `api/tests/demo_lifecycle.py`.
- A landing (do Codex) só precisa apontar o botão principal para `https://DOMINIO/#/demo`.

## Marco 087 — prévia gratuita do visitante (pagar só depois de ver)

- Fluxo: `#/previa` (e-mail, produto, uso, aceite dos termos) → e-mail com um código → página `#/previa/<código>` → botão "Confirmar e entrar na fila" (clique, não o link: antivírus de e-mail abrem links sozinhos) → ocupa **uma das 5 vagas do dia**, junto com as compras (uma vaga por pessoa; quem tem prévia vigente de 7 dias compra sem ocupar outra) → cria um projeto `CLIENTE` sem dono (V25) → esteira normal: **o operador aprova o roteiro e o vídeo como em qualquer projeto** (é o freio de custo) → o worker gera uma cópia da prévia 360x640 com marca d'água "ARARA · PRÉVIA" (`PUT /production-packages/{id}/preview-marca`) → só essa cópia aparece na página pública, por 7 dias.
- Uma prévia por e-mail; a resposta do pedido é sempre a mesma (não revela quem já pediu) e o código só existe no e-mail (guardado como hash). Limite de 5 pedidos por IP por hora. Sem SMTP configurado a prévia fica indisponível (o código não teria como chegar).
- Administrador: aba **Pedidos** lista as prévias com atalho para o projeto. Teste: `api/tests/previa_lifecycle.py`.
- Limites conhecidos: o vídeo só sai depois que o operador aprova o roteiro (pode levar horas); depois de pagar, o vídeo final é um projeto novo do comprador (com o crédito), não a conversão automática da prévia.

## Marco 088 — integrações "clique e pronto" (Google/YouTube)

- **Conectar:** em Integrações, "Conectar com Google" abre o consentimento do Google (OAuth 2.0 com código e PKCE S256, `access_type=offline`). Permissões mínimas: `youtube.upload` e `openid email` (para mostrar qual conta foi ligada). Se o usuário desmarcar a permissão de postar, nada é guardado e o acesso é revogado na hora.
- **Retorno:** `GET /api/v1/public/integracoes/google/retorno` fica fora do login porque o cookie é `SameSite=Strict` e não vem num retorno de outro site. Vale o `state` (uso único, 10 min, só o hash no banco, amarrado ao usuário que clicou) mais o PKCE. Redireciona para `#/integracoes?conectado=google` ou `?erro=…`.
- **Guarda:** `social_connection` (V26) com o refresh token cifrado em AES-256-GCM (`ARARA_VAULT_KEY`); nunca sai da API nem aparece em resposta ou log. Postar nas redes exige a frente `LINK`.
- **Desconectar:** revoga no Google (melhor esforço) e apaga aqui. Se o usuário revogar direto no Google, o serviço descobre no próximo uso e a conta passa a `REVOGADA`, pedindo nova conexão.
- **Para a esteira de postagem:** `GET /api/v1/integracoes/{usuario}/google/token` (só token de serviço, fora da borda) devolve um token de acesso curto da conta do dono.
- **Configurar:** `ARARA_GOOGLE_CLIENT_ID`/`SECRET` (cliente OAuth "Aplicativo da Web" no Google Cloud), URI de redirecionamento `<ARARA_PUBLIC_URL>/api/v1/public/integracoes/google/retorno`, `ARARA_PUBLIC_URL` em HTTPS e `ARARA_VAULT_KEY`. Sem isso o botão fica desabilitado com explicação.
- **Ainda não feito:** o publicador (`publicacao/`) continua usando a conta única do operador; ligá-lo ao token de cada usuário exige tornar a publicação por usuário. TikTok e Instagram/Facebook aparecem como "Em breve" porque dependem de aprovação do app pelas plataformas. Enquanto o app do Google estiver em modo "teste", só contas de teste cadastradas no Google Cloud conseguem conectar; a verificação do app (escopo sensível) é um passo do usuário.
- Teste: `api/tests/integracoes_lifecycle.py` (Google simulado).

## Marco 089 — chaves de API e API aberta v1

- **Chaves (V27 `api_key`):** `ak_<8 letras>_<43 caracteres>`, mostrada **uma única vez** ao criar; só o SHA-256 fica no banco. Até 10 por usuário, escopos `projects:read|write`, `radar:read|write`, `files:read`, `events:read`, validade opcional, revogação imediata. Exige plano ativo, e cada escopo exige a frente que o liberaria (criar projeto = `VIDEO3D`, Radar = `RADAR`). Gestão no painel por `/api/v1/me/api-keys` (sessão + CSRF).
- **API aberta `/api/v1/open/**`:** autenticada **só** por chave (`Authorization: Bearer ak_…`). Cookie e token de serviço não valem ali, e a chave não alcança painel nem rotas de serviço. Uma chave age como usuário comum mesmo se a conta for de administrador (`Principal.isAdmin()` é falso para chave). Limite de 60 pedidos por minuto por chave, mais o `limit_req` da borda.
- **Rotas:** `GET /me`, `GET|POST /projects`, `GET /projects/{id}`, `GET /projects/{id}/video` (Range), `GET /radar/products`, `POST /radar/products/{id}/decision` (NOVO|APROVADO|DESCARTADO), `GET /events?after=` (cursor). Reaproveitam os mesmos métodos do painel, então frentes, créditos de vídeo, dono do projeto e validações são as mesmas.
- Testes: `api/tests/api_aberta_lifecycle.py` e `ApiKeysTest`. Próximos: 090 (webhooks de saída) e 091 (hub, OpenAPI e modelos n8n).

## Marco 090 — webhooks de saída

- **Cadastro (`/api/v1/me/webhooks`, sessão + CSRF):** endereço HTTPS e a lista de eventos (ou `*`); até 10 por usuário; exige plano ativo. O **segredo de assinatura** (`whsec_…`) aparece uma única vez e fica cifrado (`Cofre`). Também: pausar/reativar, editar eventos, remover, **enviar evento de teste** e ver as últimas 20 entregas.
- **Eventos (V28), gerados por gatilhos no banco** (nenhum controller precisou mudar): `project.created`, `project.status_changed`, `script.approval_requested`, `video.ready` (prévia pronta para aprovar), `video.approved`, `video.rejected`, `production.finished`, `production.failed`, `radar.product.approved`, `plan.activated`, mais `webhook.test`. O evento só nasce se o dono tem endpoint inscrito, e uma falha no gatilho nunca derruba a operação que o causou. **O payload leva só ids e status**, nunca conteúdo privado: o receptor busca o resto na API aberta (marco 089).
- **Entrega (`WebhookWorker`):** POST JSON com `Arara-Signature: t=<unix>,v1=<HMAC-SHA256 de "t.corpo">` e `Arara-Event-Id` (para deduplicar). Só 2xx conta. Repete com espera de 1 min, 5 min, 30 min, 2 h e 12 h; depois de 6 tentativas a entrega fica `FALHOU`; 5 entregas seguidas falhando, ou resposta 410, **desativam o endpoint** e mostram o motivo. Eventos e entregas ficam 14 dias.
- **Segurança (SSRF):** só HTTPS, sem usuário e senha na URL, e **só IP público**: loopback, redes privadas, link-local (inclui 169.254.169.254 dos metadados de nuvem), CGNAT, multicast, IPv6 local e faixas reservadas são recusados, inclusive IPv4 embutido em IPv6. A conferência acontece no cadastro, ao reativar **e a cada envio**, e a conexão vai direto ao IP conferido (sem segunda consulta de DNS), então um nome que passe a apontar para a rede interna depois do cadastro também é barrado. Certificado TLS validado contra o nome do endereço, sem redirecionamentos, tempo limite de 8 s, só a linha de status da resposta é lida. `ARARA_WEBHOOK_PERMITIR_LOCAL=true` libera http e IP interno **somente em desenvolvimento**.
- Testes: `UrlSeguraTest` (faixas de IP e regras de URL), `webhooks_lifecycle.py` (receptor HTTPS com certificado de teste: assinatura conferida de fora, TLS com nome errado falha, repetição, `FALHOU`, desativação, 410, isolamento e limites).
- Limite conhecido: a recusa de IP interno é coberta por teste de unidade; o teste de integração roda em modo local para poder usar um receptor em `localhost`.

## Marco 091 — hub de Integrações, OpenAPI e modelos n8n

- **Tela de Integrações** agora é um catálogo por categoria (Redes sociais, Avisos, Entrega e armazenamento, Afiliados e lojas, Dados) com a seção **Automação e API** no topo: criar e revogar chaves (cópia única, escopos em português, validade), cadastrar webhooks (eventos por caixa de seleção, segredo mostrado uma vez), pausar/reativar, enviar teste e ver as últimas entregas. O que depende de aprovação de terceiros aparece como "Em breve" com o motivo; o que já dá para ligar hoje por webhook ou API aparece como "Via automação".
- **OpenAPI 3.1** escrita à mão em `api/src/main/resources/static/openapi.yaml`, servida em `GET /api/v1/open/openapi.yaml` (pública). `OpenApiEspecificacaoTest` falha se uma rota existir sem estar documentada, ou o contrário.
- **Modelos n8n** em `docs/integracoes/n8n/` (vídeo pronto → Telegram; produto aprovado no Radar → Google Sheets; linha da planilha → projeto de vídeo; vídeo aprovado → Discord) e `docs/integracoes/README.md` (chaves, escopos, eventos, assinatura com exemplos em Node e Python, entrega e limites).
- **Verificado:** os 4 modelos **importam** numa instância real do n8n (contêiner descartável, `import:workflow`: "Successfully imported 4 workflows"), e o código do nó "Verificar assinatura" foi executado em Node contra uma assinatura real (válida passa; corpo adulterado, assinatura velha e cabeçalho ausente são recusados). **Não verificado:** a execução dos fluxos completos (Telegram, Sheets, Discord) com credenciais reais; nomes de parâmetros dos nós podem pedir ajuste conforme a versão do n8n.

## Marco 092 — comandos pelo WhatsApp e resumo diário do Radar (frente 2)

- **Comandos do operador** (só do contato já autenticado pelo webhook do Pombo; outro contato continua recebendo 403): `AJUDA`, `RADAR [nicho]` (3 melhores produtos que o operador ainda não decidiu e que não foram sugeridos nos últimos 7 dias, numerados), `VIDEO <n>` (cria o projeto do produto n da última lista, com um briefing padrão, **abre o pedido de aprovação do tema** e marca o produto como "virou vídeo"), `DESCARTAR <n>`, `STATUS` (o que espera você e o que anda). A lista vale 48 h. Texto livre é ignorado; `APROVAR/REJEITAR <código>` seguem como antes.
- **Nada novo é gasto ou publicado sem aprovação:** `VIDEO n` só leva o projeto ao mesmo ponto em que o botão "Novo vídeo" do painel o leva (aprovação do tema); roteiro, vídeo e publicação continuam pedindo o seu "APROVAR".
- **Resumo diário:** `ARARA_RADAR_RESUMO_HORA=HH:mm` (vazio = desligado, como está no ambiente real) manda "Bom dia!" com as 3 sugestões, uma vez por dia (`whatsapp_resumo`, protegido contra reinício da API).
- V29 (`whatsapp_sugestao`, `whatsapp_resumo`); `ProjectController.abrirAprovacaoTema` virou helper reaproveitado; `PomboComandos`; teste `whatsapp_comandos_lifecycle.py` (Pombo falso, contato errado, lote vencido, repetição, descarte, aprovação intacta, um resumo por dia).
- **Limite conhecido:** o briefing criado por `VIDEO n` é genérico (uso e ideia padrão, tom caótico, 30 s). O painel permite um briefing melhor; pelo WhatsApp a prioridade é velocidade.

## Marco 093 — montagem editável: placa, EDL e motor de edição (editor de vídeo, parte 1)

- **Ideia:** separar o caro do barato. O render 3D (~17 min na RX 580) agora deixa a **placa** (`saida/placa.mov`, MJPEG, vídeo 3D sem áudio nem legenda; `saida.manter_placa`, padrão ligado). Toda edição depois disso é só ffmpeg, em segundos, sem IA e sem Blender.
- **EDL** (`esteira/edl.py`): lista de decisões só de dados, com tipos fixos (`corte`, `velocidade`, `zoom`, `tremida`, `flash`, `musica`, `sfx`, `texto`, `legenda_estilo`), limites numéricos, no máximo 200 itens e limites por tipo. Tempos na linha do tempo original; o mapa de tempo converte depois dos cortes e das velocidades. Hash canônico para idempotência. Nada que o usuário escreve vira filtro do ffmpeg (o texto vai por `textfile`, `expansion=none`). Espelho em Java (`EdlValidador`) recusa antes de enfileirar.
- **Motor** (`esteira/editar.py`): placa + trilha + legendas + EDL → MP4. Zoom por quadro, tremida, flash, texto, legendas remapeadas para a linha editada, efeitos sintetizados (`audio.sfx`), música com ducking e loudness −16 LUFS. `nice 10` e `-threads 2`. Música só do catálogo curado (`acervo/musica/catalogo.json`, com `licenca` preenchida; os arquivos de áudio ficam fora do Git).
- **API** (V30: `edit_decision`, `edit_job`, `editor_catalogo`; `EditorController`): `GET/PUT /dashboard/projects/{id}/edicao`, `POST …/edicao/exportar` (idempotente por hash: 10 cliques = 1 job; falha volta à fila até 3 vezes), `GET …/edicao/video`, `GET /dashboard/musicas`. Rotas do worker em `/editor/*` (só token de serviço, fora da borda). Borda: limite próprio e corpo ≤ 80 KB em `/edicao`.
- **Worker:** fila de edição própria (thread), separada da de render, um job por vez; publica o catálogo a cada 5 min; devolve a prévia 360p do vídeo editado ao painel.
- **Testes:** `test_editar.py` (ffmpeg de verdade: duração, streams, LUFS, texto hostil, legenda remapeada, música sem licença, job do worker), `editor_lifecycle.py` (isolamento entre usuários, EDL inválida, rajada de exportações, reserva vencida, catálogo).
- **Limite conhecido:** vídeos produzidos antes deste marco não têm placa (a API avisa; precisam de novo render). Ainda não há tela (marco 094).

## Marco 094 — timeline do editor no painel (editor de vídeo, parte 2)

- **Onde:** na página do projeto, em "Editar o vídeo", quando a prévia existe (`web/src/paginas/Editor.tsx`, lógica pura em `web/src/editor.ts`).
- **Timeline:** régua com cabeça de reprodução, faixas Câmera (zoom, tremida, flash), Ritmo (corte, velocidade), Áudio (efeito, música) e Texto; arrastar para mover, puxar as bordas para aparar, inspetor com os números, Delete, Ctrl+Z/Ctrl+Y, espaço toca e pausa. Rascunho salvo sozinho 1,2 s depois da última mudança.
- **Prévia sem servidor:** o vídeo de 360p já existente com zoom, tremida, flash, texto, cortes e velocidade aplicados no navegador (CSS e `playbackRate`). Música e efeitos você ouve no vídeo exportado. O servidor só trabalha em **Exportar** (job idempotente; o painel mostra "Na fila", "Montando" e o vídeo pronto).
- **Pacote retenção** (um clique, sem IA): texto de gancho, flash e impacto na abertura, pulsos de zoom com whoosh a cada ~6 s e a primeira música do acervo, se houver.
- **Música:** só as faixas do acervo curado (`producao-audiovisual/acervo/musica`); sem faixas, o botão explica como adicionar.
- Testes: `editor.test.ts` (mapa de tempo igual ao do servidor, estado visual, limites, histórico). Verificação visual com o usuário (sem navegador automatizado nesta máquina).

## Marco 095 — marcadores na timeline e rodadas de correção no 3D (editor de vídeo, parte 3)

- **Marcadores** (V31 `edit_marker`): o usuário pausa no ponto, escreve o que mudar e escolhe a camada. **Camada 1** (ajuste de edição, grátis): fica de lembrete na timeline (bandeira azul) e vira "feito" quando aplicado com os itens do editor. **Camada 3** (correção no 3D, usa IA): bandeira vermelha. Até 100 marcadores por vídeo; ponto depois do fim do vídeo é recusado.
- **Rodadas de correção** (`edit_correcao`, máximo 2 por vídeo, em linha com "até 2 rodadas de ajuste" da oferta): "Pedir correção no 3D" junta **todos** os marcadores abertos de camada 3 numa rodada só, mostra o custo antes (≈ US$ 3–4 e ~20 min de render) e pede confirmação. Os marcadores viram `ENVIADO` (não se apagam mais) e o operador recebe o pedido no WhatsApp com o instante e o texto de cada um.
- **O que NÃO foi ligado, de propósito:** a rodada não dispara sozinha o gateway de cena. Reabrir a cena de um vídeo já produzido mexe no pacote aprovado e gasta IA e 17 min de GPU; fica registrada e o operador decide e executa. A **camada 2** (correção de cena por parâmetros, re-render só do trecho) não existe ainda: `render.py` aceita `--start/--end`, mas as cenas escritas pelo Claude não expõem parâmetros por trecho, e a API recusa marcador de camada 2.
- Teste: `editor_lifecycle.py` cobre isolamento, validações, rodada 1 e 2 e recusa da 3ª.

## Marco 096 — teto de gasto com IA e esteira como serviços do sistema (editor de vídeo, parte 4)

- **Teto de IA** (`IaTetoController`, sobre o registro de uso que já existia, `usage_event` kind CLAUDE): `ARARA_IA_TETO_DIA_USD` (padrão 25, ≈ 7 cenas por dia, fuso de São Paulo) e `ARARA_IA_TETO_VIDEO_USD` (padrão 12, ≈ 3 tentativas por vídeo); 0 desliga. O gateway de cena pergunta `GET /api/v1/ia/gasto?pacote=` **antes** de chamar o Claude; acima do teto ele não abre a tentativa (não conta como falha de cena) e o operador recebe um aviso no WhatsApp uma vez por dia. API fora = libera (o teto protege o bolso e não pode travar a produção). Só token de serviço.
- **Limite conhecido:** o agente de roteiro (Claude, um turno, alguns centavos) ainda não consulta o teto; o gasto grande é a cena.
- **Esteira como serviço:** `worker-pesquisa/arara-roteiro.service` e `scripts/esteira.sh instalar|status|remover` instalam roteiro, cena e audiovisual como serviços de usuário do systemd (token copiado de `.env` para arquivos 0600, nunca impresso). A instalação é decisão do operador e não roda sozinha; precisa de `sudo loginctl enable-linger <usuário>` para sobreviver ao logout.
- Testes: `editor_lifecycle.py` (teto por vídeo e por dia, aviso único, só serviço) e `test_gateway.py` (`TetoIaTest`).

## Marco 097 — redesenho do editor de vídeo (identidade roxa, ferramentas por categoria)

- **Referência:** protótipo `arara-editor-preview.html` (só visual; o JavaScript dele é simulação). O CSS foi adaptado com prefixo `ed-` e escopo `.ed`, sem conflito com o resto do painel (`web/src/editor/editor.css`).
- **Estrutura** (`web/src/editor/`): `Editor.tsx` (composição), `useEditor.ts` (rascunho com autosave, histórico, marcadores, rodadas, exportação), `usePlayer.ts` (vídeo real, cursor sincronizado, cortes e velocidade só enquanto toca), `Passos.tsx`, `Palco.tsx`, `Paineis.tsx`, `Campos.tsx`, `LinhaDoTempo.tsx`, `Exportar.tsx`. Lógica pura em `web/src/editor.ts` (testada).
- **Acompanhamento da produção** com estados reais do projeto (produto, roteiro, cenas 3D, revisão, exportação: feito, atual, processando, falhou, pendente).
- **Ferramentas:** Ajustes IA (sugestões ligadas ao momento do vídeo, 3D usa IA em até 2 rodadas com custo confirmado, edição é grátis), Vídeo (zoom, corte, velocidade), Áudio (música do acervo curado, volume, abaixar na fala), Texto, Legendas (ligar/desligar), Efeitos (tremida, flash, sons).
- **Timeline em camadas** (Cenas, Câmera, Áudio, Texto e legendas, Ajustes IA) com zoom e rolagem horizontal, arrastar/aparar, teclado (setas movem, Delete remove) e cursor que segue o vídeo. Histórico agrupa ajustes seguidos do mesmo item.
- **Exportação:** diálogo com o que o renderizador realmente faz (MP4 9:16 720×1280). Abas Editando/Montado depois da montagem.
- **Verificação:** vitest (20), Chromium com a API simulada em 1440, 820 e 390 px (autosave, arrastar, desfazer, adicionar, exportar). A rolagem horizontal em tablet e celular vem do menu lateral antigo do painel, não do editor.
- **Depende de backend (não existe ainda):** baixar/receber o arquivo final editado em qualidade total (hoje fica na máquina do worker; o painel mostra a prévia 360p montada); destino por plataforma, proporções 1:1 e 16:9 e qualidade; importar música própria; andamento da correção 3D depois de "enviado" (hoje só avisa o operador); legendas editáveis e estilos; lista de cenas/beats do roteiro para a faixa Cenas; nota de utilidade da Lumi nas etapas.

## Marco 098 — vídeo montado pelo editor vai para Arquivos

- O worker, depois de montar, envia o MP4 em qualidade total (streaming, SHA-256 conferido) para `PUT /api/v1/editor/jobs/{id}/final-file` (só serviço, só com o job `RUNNING`). Guarda em **Arquivos** do dono do projeto como `VIDEO_EDITADO` (V32), respeitando a cota (413 `COTA_EXCEDIDA` vira falha do job com a mensagem). Uma exportação nova **substitui** a anterior do mesmo pacote.
- O editor mostra "Baixar vídeo montado" (mesma rota de download de Arquivos, com dono e sem cache); a prévia 360p continua servindo o player.
- Testes: `editor_lifecycle.py` (só serviço, SHA errado, cota, download do dono e 404 para outro usuário, substituição) e `test_editar.py`.

## Marco 099 — editor em tela cheia, agulha arrastável e atalhos de editor

- **Tela própria** `#/projeto/<id>/editor` (`web/src/editor/EditorPagina.tsx`), sem menu lateral, tema escuro (`editor.css`, tokens `--ed-*`), pré-visualização grande e **timeline sempre visível embaixo**. A página do projeto ganhou o cartão "Editar vídeo" com o botão que abre o editor.
- **Agulha arrastável:** arrastar a régua, uma trilha vazia ou a cabeça move o vídeo continuamente (um seek por quadro de tela).
- **Atalhos:** S divide o clipe sob a agulha (sem clipe cria um Corte de 1 s; na música, só se selecionada, apara o resto), Delete, Espaço/K/L, J, setas (1 quadro; Shift 1 s), Home/End, Ctrl+Z/Y, M, +/−, ? (lista). Botões Dividir e Apagar na timeline. `dividir()` em `web/src/editor.ts`, com testes.
- **Bug corrigido:** o `usePlayer` registrava os eventos do `<video>` antes de ele existir; a agulha não acompanhava seek ou reprodução externos.
- Verificado em Chromium (API simulada) em 1440, 1024 e 390 px: arrasto contínuo, S, desfazer, reprodução, sem rolagem horizontal.

## Marco 100 — fala e legendas como clipes na timeline, com texto editável

- **Mídia do editor** (V33 `edit_midia`, `PUT /api/v1/editor/midia/{pacote}` só serviço, `GET …/edicao` devolve `midia`): blocos de legenda, trechos de fala e picos da narração (50/s, 0–100). O worker (`esteira/midia.py`, `publicar_midia` no ciclo da fila de edição) lê `legendas_eventos.json`, `palavras.json` e `narracao.wav` de cada pacote com placa e publica uma vez (marcador `midia_enviada.json`).
- **Timeline:** novas faixas **Fala** (forma de onda em SVG, escala sozinha com o zoom) e **Legendas** (um clipe por bloco; clicar leva a agulha ao trecho). Vídeos produzidos antes do editor mostram a faixa vazia com aviso.
- **Texto da legenda editável:** novo item EDL `legenda_texto` (`bloco`, `texto` de até 120 caracteres, sem `{ } \` por causa do ASS; um por bloco), validado em `edl.py` e `EdlValidador`, aplicado em `editar.ass_com_textos` no montar. O bloco editado vira uma fala só (perde o destaque palavra a palavra). Painel Legendas lista os blocos com um campo por bloco.
- Testes: `test_midia.py` (blocos, fala, picos, publicação única, ASS, EDL, trocas), `editor_lifecycle.py` (mídia e `legenda_texto`), navegador real com API simulada.

## Marco 101 — música e efeitos tocam na prévia do editor

- **Amostras leves:** o worker transcodifica (`nice`) os primeiros 90 s de cada música liberada em mp3 mono 64 kbps e sintetiza os 5 efeitos em wav, e envia por `PUT /api/v1/editor/amostras/{musica|efeito}/{id}` (só serviço, SHA-256 e tamanho conferidos, ≤ 3 MB, ids por regex). Estado em `amostras_enviadas.json`: só reenvia o que mudou. O painel toca por `GET /api/v1/dashboard/musicas|efeitos/{id}/amostra` (qualquer usuário logado, com Range).
- **Prévia no navegador** (`web/src/editor/audioPreview.ts`): a música acompanha o vídeo (posição pelo tempo editado, corrige desvio > 0,35 s), o volume é o ganho do item, abaixado a 30 % durante a fala quando o ducking está ligado (trechos de fala do marco 100), e cada efeito toca quando a agulha passa pelo instante dele (não em saltos). Botão ♫ liga e desliga. É aproximação: o ducking real e o −16 LUFS continuam sendo do servidor, ao exportar.
- Testes: `test_midia.py` (amostras), `editor_lifecycle.py` (envio, SHA, ids, leitura por outro usuário, 401), vitest (`tempoEditado`, `volumeMusica`) e navegador real (música tocando em sincronia, volume com ducking, pausa).
- Fica de fora: onda da música como forma na timeline.

## Marco 103 — correção no 3D aprovada no WhatsApp com custo, e o corpo que se desloca (pedalar)

Motivo: no vídeo "Alma fora do selim" o usuário pediu "o personagem está duro, sem movimento nas pernas, precisa andar de
verdade com a bicicleta em volta do parque". O pedido só virava um aviso no WhatsApp (nada rodava), e a biblioteca não
tinha ação de pedalar: a cena colou o boneco parado no selim.

- **Aprovação com custo** (V34, `Correcao3D.java`): "Pedir aprovação da correção 3D" cria uma aprovação `CORRECAO_3D`
  (24 h). A mensagem lista os pedidos com o instante, a estimativa de IA (1× a 3× o que a cena deste vídeo custou, medido em
  `usage_event`; sem medição, a média da plataforma), o render (último tempo de GPU do vídeo) e o teto de IA do vídeo.
  APROVAR cria a versão seguinte do pacote (mesmo roteiro e pasta de cena, `package.correcao` com os pedidos,
  `scene_last_error` com o motivo), encerra a aprovação de vídeo pendente e copia a EDL do editor. A própria aprovação da
  correção libera o render (janela de 10 h). REJEITAR ou vencer devolve a rodada e reabre os marcadores. As rodadas
  (2 por vídeo) passam a contar por projeto. Rodadas antigas, que nunca rodaram, foram devolvidas na migração.
- **Painel:** a lista de rodadas mostra o estado em palavras (aguardando aprovação, refazendo a cena, na fila, renderizando,
  prévia para aprovar) com a estimativa; o botão fica travado enquanto uma correção espera a aprovação.
- **Gateway:** pacote com `correcao` grava `correcao.md` (pedidos com instante) e vai direto ao Claude com o pedido de
  "mudar só o que foi pedido".
- **Corpo em movimento** (`estudio/animacao/ciclismo.py` puro + `veiculos.py`): `V.Bicicleta(objs["bike"], p)` ajusta a
  escala da bicicleta do acervo ao protagonista (perna de 0,61 m: escala ~0,70, perna a 93% no ponto mais baixo), põe o
  guidão alto (cruiser) para o braço não esticar e faz rodas e pedivela girarem pela distância. `pedalar` leva bicicleta
  e corpo juntos pelo caminho (`ciclismo.oval` = volta no parque), inclina para dentro da curva, `em_pe` levanta do selim
  e balança; `descer`/`montar` para mostrar o produto de pé.
- **Detecção:** o registro de ações ganhou `partes`, `desloca` e `sinonimos` (catálogo regenerado). `esteira/movimento.py`
  lê a `acao` de cada beat (e os pedidos da correção). O gateway grava `movimento.md` com a ação certa por beat, avisa o
  movimento que a biblioteca não tem (nadar, skate...) e não tenta o preset sem Claude quando há deslocamento.
- **Conferência:** a telemetria da cena exporta `pernas` (raiz no mundo e tornozelos no espaço da raiz). No `--teste`, um
  beat que pede deslocamento com a raiz andando menos de 0,5 m ou com os pés parados reprova com `CORPO_PARADO`, e o
  motivo volta ao Claude na tentativa seguinte.
- Testes: `editor_lifecycle.py` (custo na mensagem, rejeitar, vencer, aprovar, versão nova na fila de cena, 2 rodadas por
  projeto), vitest (`estadoCorrecao`), `test_animacao.Pedalar`, `test_movimento.py`, `test_gateway` (correção e
  movimento), `test_blender.Pedalar` (pés nos pedais e mãos no guidão em todo quadro montado, anda pelo parque, desce).

## Marco 104 — preset 2D "Recorte" (cor chapada e contorno, ~6× mais rápido)

Motivo: o usuário quer um plano barato para afiliado que ganha pouco (assinatura com créditos, V36). O 3D leva de 17 a 27 min
de render por vídeo de 28 s na RX 580, e essa é a limitação de vagas por dia. Um estilo 2D que reaproveita a esteira inteira
cabe no beta de Natal; o 2D com desenho e personagens próprios fica para janeiro.

- **Estilo no preset**: campo `estilo` ("3d" | "2d") em `presets/presets.py`; preset novo `presets/recorte_2d.json`.
- **Render** (`blender/estudio/render.py`): `configurar()` lê o estilo (`--estilo` ou o `preset.json` ao lado da cena, então
  vale também para a cena que o Claude reescreve) e, no 2D, usa Workbench com luz chapada, cor do Principled copiada para o
  material, fundo liso e contorno por casca invertida (`contornar`), com descarte global de faces de trás.
- **Telemetria** (`telemetria.sem_contorno`): mede sem a casca, senão a verificação de corpo reprovaria por engano
  ("manga dentro do moletom").
- **Medido** no episódio do headset (26,6 s, 670 quadros): os quadros saem em 75 s contra ~17 min no 3D. A esteira inteira
  em 2D (narração, legendas, render com telemetria, montagem e verificação aprovada) leva 4,5 min.
- Falta: marcar `pronto: true` no painel (`web/src/presets.ts`) depois que o Codex terminar a página de presets, e o vídeo
  de exemplo em `web/public/presets/`.

## Marco 105 — marco 104 revertido: o 2D tem de ser 2D de verdade

O "Recorte 2D" do marco 104 era o mesmo 3D com um filtro de desenho (Workbench, cor chapada e contorno). O usuário recusou:
o que ele quer é 2D de verdade, com boneco plano, parecendo de papel recortado (referência: vídeo do piolho de passarinho,
vetor chapado, corte seco a cada ~1,3 s e legenda no topo). O render, a telemetria e os presets voltaram ao estado anterior
ao 104 (`git revert`); o 3D não muda. Próximos passos, no plano de 18/12: preset v2 em JSON guardado no banco e criado pelo
cliente, motor `2d_papel` próprio (`blender/estudio2d/`), e depois os estilos explicativo e quiz.

## Marco 106 — presets no banco, criados pelo cliente (o PROMPT_MESTRE em JSON)

- **Formato único:** `producao-audiovisual/presets/schema.json` (JSON Schema do preset v2: motor, câmera, legendas,
  gráficos, paleta, voz, `instrucoes_claude`). A esteira valida com `presets.py`, sem dependências; a API valida com o
  networknt, usando a cópia `api/src/main/resources/preset-schema.json` (o teste da esteira confere que são iguais). O
  schema é público em `/api/v1/public/preset-schema.json`. `x-motores` diz o que cada motor tem e se já produz vídeo.
- **Banco (V37):** tabela `animation_preset`. Os do sistema têm dono NULL e vêm semeados dos `presets/*.json`; os de
  cliente têm dono, até 20 por conta, slug único por dono e sem repetir os do sistema. Apagar desativa.
- **API:** `/api/v1/presets` (painel) e `/api/v1/open/presets` (chave com `presets:read`/`presets:write`) para listar,
  ver, criar, editar (a versão sobe), apagar, duplicar e validar. Presets do sistema só o administrador edita.
- **Pedido:** `preset` aceita slug ou id. O custo vem do próprio preset (`claude: "sempre"` = 2 créditos; o resto, 1),
  no lugar do mapa fixo. O spec é **congelado** em `content_project.brief.preset_spec` e a API o põe no pacote
  (`visual.preset_spec`) ao gravar o roteiro; o que o agente de roteiro mandar nesse campo é descartado.
- **Gateway:** o preset do pacote vale mais que o arquivo; voz e estilo de legenda só mudam se o preset os define.
  `instrucoes_claude` vai para `pedido_cliente.md`, como conteúdo do usuário e não como instrução.
- **Testes:** `api/tests/preset_lifecycle.py` e `testes/test_presets.py`/`test_gateway.py`. A regressão de pagamento,
  editor, prévia, comandos de WhatsApp, API aberta, tarefa de roteiro e permissões passa.
- Falta: o editor na tela (Codex) e o motor `2d_papel` (Claude).

## Marco 107: motor 2D papel, versão 1

- **Motor próprio** em `producao-audiovisual/blender/estudio2d/`. O Blender é o mesmo, mas a cena é outra: polígonos
  chapados (bmesh ngon) com uma cópia escura levemente maior atrás de cada um, que faz o contorno. A câmera é
  ortográfica, de frente, e o render sai no Workbench chapado, sem luz.
- **Partes:**
  - `papel` (formas e animação em degrau);
  - `boneco` (boneco recortado com pivôs, IK de dois ossos, trocas de olho e boca, fala, piscada e respiração; o que
    está na mão fica em pé);
  - `acoes` (as reações do 3D mais coçar, apontar e joinha);
  - `graficos` (✓/✗, lupa, proibido, Z, confete, linhas de susto, queda com rastro, cartão do produto, calendário com X);
  - `cenarios` (quarto, cozinha, fachada; os cenários do 3D viram o 2D equivalente em `nomes.py`);
  - `camera` (corte seco a cada `camera.corte_s`, perto do começo de uma palavra, com zoom lento dentro do plano);
  - `medir` (telemetria de rosto e produto que ignora peça escondida).
- **Template e gateway:** `gateway/modelo_cena_2d.py` monta o episódio sem Claude. O gateway escolhe modelo e instruções
  pelo motor (`MODELOS`): no 2D grava só o nome do cenário e não manda movimento ao Claude, porque deslocamento vira
  corte de câmera. As instruções do Claude para o 2D ficam em `gateway/instrucoes-cena-2d.md`.
- **Legendas do estilo:** blocos de até 3 palavras em MAIÚSCULAS, a palavra falada na cor de destaque e uma
  palavra-chave por frase em caixa (número, senão a palavra forte mais longa). A posição (topo, meio, baixo) muda a
  faixa que a verificação protege (`faixa_legenda`).
- **Preset de sistema** `papel_2d` (V38). `x-motores.2d_papel.pronto` passa a `true` nas duas cópias do schema.
- **Medido:** no episódio de teste (Headset, 28 s, 720×1280, sem IA paga), os quadros de teste levaram 56 s e o episódio
  completo 2 min 34 s (narração, render, legendas, montagem e verificação aprovada). O 3D leva cerca de 4,5 min.
- **Falta:**
  - a prévia e o vídeo de exemplo do preset no painel (Codex);
  - mais cenários e gags de queda guiadas pelo roteiro;
  - os motores `3d_explicativo` e `lowpoly_quiz`.

## Marco 108: gerador de presets e cena sob medida em qualquer estilo

- **Gerador:** `POST /api/v1/presets/gerar` (também em `/open`, escopo `presets:write`) transforma uma descrição em
  texto livre num spec v2 válido, com notas do que foi entendido: estilo, ritmo, reações, cenário, figurino, voz,
  posição e cor da legenda, quiz e sob medida. São regras locais (`GeradorPreset.java`): sem IA, sem custo e sem
  gravar nada. O painel abre o editor já preenchido.
- **Sob medida:** o pedido de vídeo aceita `sobMedida: true` em qualquer preset. O spec é congelado com
  `claude: "sempre"` e custa +1 crédito. Preset com `claude: "nunca"` dá 400. A lista de presets traz `custoSobMedida`.

## Marco 109: motores explicativo (massinha) e quiz low-poly

- **Mesma cena 3D:** o protagonista, a encenação e a verificação continuam os mesmos. Em `gateway/modelo_cena.py`,
  quem muda o visual é `blender/estudio/estilos.py`, conforme `PRESET["motor"]`:
  - **explicativo:** fundo infinito creme com faixa na cor primária, luz de estúdio suave e materiais de massinha;
  - **low-poly:** malhas dizimadas, sombreado chapado e cores foscas mais vivas. O rosto é poupado.
- **Ritmo:** nos motores novos a câmera corta a cada `camera.corte_s`, alternando close de rosto e corpo entre as
  falas.
- **Gráficos de tela:** saem em vetor no ASS, por `esteira/graficos_ass.py`:
  - etiqueta de tema, passos numerados e ✓/✗;
  - quiz com pergunta, A/B/C, anel de contagem e a resposta certa em verde. A resposta é o produto; `roteiro.quiz`
    é opcional e, sem ele, o quiz é montado do produto.
  - Ficam em `graficos.ass`, queimado depois da legenda, para que a verificação da legenda continue medindo só
    `legendas.ass`.
- **Legenda embaixo** nos dois motores, porque no 3D o rosto fica no terço de cima.
- **Presets de sistema** `explicativo_natal` e `quiz_lowpoly` (V39). Todos os motores do schema estão prontos.

## Marco 110 — Integrações plug and play (18/12/2026)

- **Conectores OAuth com um botão** (`ProvedorOAuth`):
  - **Google** num botão só: YouTube para postar, Drive para entregar na pasta "Arara" do app (`drive.file`) e Analytics.
  - **TikTok:** Login Kit v2, com o refresh girado e guardado.
  - **Meta:** token longo, mais a Página com Instagram ligado, que o cliente pode trocar.
  - O segredo fica cifrado. O token curto só sai para o serviço (`/api/v1/integracoes/{usuario}/{provedor}/token`).
  - Quem concedeu só parte das permissões vê "falta permissão".
- **Afiliados** (`Afiliados`):
  - o cliente cola as credenciais, que são testadas antes de salvar e guardadas cifradas;
  - **Shopee** pela API: link curto e comissões;
  - **Mercado Livre, Magalu e Amazon** pelo ID de afiliado;
  - **Hotmart e Kiwify:** vendas.
  - O link do produto aprovado vira o do dono, e a URL original fica guardada.
- **Publicação com a conta do cliente:**
  - YouTube, Meta e **TikTok pela Content Posting API**. Até a auditoria, o vídeo chega como rascunho na caixa de entrada do app e a publicação fica `ASSISTED`.
  - **Kwai assistido:** o cliente posta e cola o link (`POST /api/v1/dashboard/publicacoes/{id}/confirmar`).
- **Métricas diárias:**
  - YouTube Analytics, TikTok `video.list`, Instagram insights e vendas, que vão para `metrica_video` e `venda_afiliado`.
  - O Radar soma ou tira até 5 pontos pelo desempenho do nicho (`GET /api/v1/radar/desempenho`).
- **Resumo do dia** (padrão 20h, hora do cliente):
  - sai por WhatsApp e e-mail pela fila `email_outbox`, só em dia com novidade e uma vez por dia;
  - ligado por `ARARA_RESUMO_ATIVO`.
- **Webhooks novos:** `publication.published`, `publication.assisted` e `daily.summary`.
- **Swagger** da API aberta e dos webhooks em `/api/docs`, servido pela própria API (webjar 5.20.1). O teste confere rotas e eventos.
- **Passo a passo** das contas de desenvolvedor em `docs/integracoes/credenciais.md`.
- **Falta:**
  - as chaves reais (Google, TikTok, Meta), que o usuário cadastra;
  - a auditoria do TikTok e a revisão da Meta para abrir ao público;
  - a tela nova (Codex).

## Marco 111 — Acervo do painel: modelos, cenários e bonecos, com envio de modelos (18/12/2026)

- **`GET /api/v1/dashboard/acervo`** devolve:
  - 55 objetos 3D, 10 cenários (7 em 3D e 3 em papel 2D) e 2 bonecos (o protagonista com os figurinos e o boneco de papel);
  - os modelos do cliente.
  
  O acervo do sistema vem de `api/src/main/resources/acervo/acervo.json`, gerado por `producao-audiovisual/ferramentas/exportar_acervo.py`. O teste `test_acervo_painel` avisa quando ele fica desatualizado.
- **Miniaturas do sistema:** 71 WebP em `web/public/acervo/`, renderizados por `ferramentas/miniaturas_acervo.py` (EEVEE para o 3D, Workbench para o papel).
- **Envio de modelos** (`POST /api/v1/dashboard/acervo/modelos`, arquivo cru, com confirmação dos direitos):
  - Formatos: `.glb` até 30 MB, `.png` e `.svg` até 5 MB.
  - A checagem é feita na hora (`AnaliseModelo`):
    - **GLB:** glTF 2.0, texturas embutidas, sem Draco/Meshopt, até 150 mil triângulos, medidas com as transformações dos nós entre 1 cm e 20 m;
    - **PNG:** com transparência, até 4096 px;
    - **SVG:** sem DTD, script, eventos ou referência externa. É servido com uma CSP `sandbox`.
  - Limites: 20 modelos por cliente, contando na cota de arquivos.
- **Miniatura do `.glb`:** o serviço `arara-miniaturas` (systemd --user, `gateway/miniaturas_modelos.py`) baixa o arquivo pela rota de serviço, renderiza no Blender e devolve um WebP. Se o Blender não abrir o arquivo, o modelo é recusado com o motivo.
- **Falta:**
  - a tela (Codex, `prompt-codex-acervo.md`);
  - usar os modelos do cliente dentro das cenas: hoje a referência `@slug` é só texto para as instruções do preset sob medida.

## Marco 112 — Radar sempre atualizado, com comissão e link (18/12/2026)

- **Coleta agendada pela plataforma:**
  - agenda em `radar_agenda`;
  - serviço `arara-radar` no host, com lease;
  - Lumi ligado só durante a coleta, com cache e orçamento.
- **Comissão com origem:** Shopee pela API, Mercado Livre pela central, Amazon estimada pela tabela oficial por categoria. O valor em R$ aparece no painel, no WhatsApp e no resumo.
- **`AFILIADO <n>` e "Gerar meu link"** com as credenciais do próprio usuário.
- **Preferências do Radar por cliente:** lojas, nichos, preço, comissão mínima e achados por dia (V43).
- **Plano "Radar + Afiliado"** a R$ 19,90/mês.
- **Correção:** um `LINK` recusado no WhatsApp marcava a transação do webhook para rollback (regressão do marco 110). Agora o comando roda num savepoint.
- **Falta:**
  - a tela (Codex, `prompt-codex-radar.md`);
  - a API de afiliados da Shopee, cujo acesso o usuário vai pedir. Quando sair, testar `radar rodar --fonte shopee_br --api` com a credencial real.
