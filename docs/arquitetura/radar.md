# Radar de produtos (marcos 060–064)

Fluxo: **coletores → sinais → funil Lumi (só títulos) → score determinístico → produto no banco → painel → "Criar vídeo"**.
Nada aprova, cria projeto ou publica sozinho; o operador decide.

## Fontes (estado real em 15/12/2026)
| Fonte | Estado | Observação |
|---|---|---|
| Amazon BR, Mais vendidos | **funciona** (Playwright, página pública) | preço, nota, nº de avaliações e foto; um departamento por nicho, 6 s entre categorias |
| Google Trends (RSS Em alta) | funciona, mas é só notícia | filtrado por compras costuma render 0 sinais |
| YouTube Data API | pronto, **falta `YOUTUBE_API_KEY` no `.env`** | busca por nicho, 30 dias |
| Shopee (páginas públicas) | **bloqueada** (redireciona para `verify/traffic`) | não contornamos; o painel mostra BLOQUEADO |
| Mercado Livre (páginas e API pública) | **bloqueada** (HTTP 403 sem token) | idem |

Caminho estável para Shopee e Mercado Livre: **APIs oficiais de afiliados** (precisam das credenciais da conta do operador). É o próximo passo para ter preço, comissão e link afiliado reais.

## Score (0–100, `radar/pesos.json`)
Demanda 30 · prova social 25 · preço 15 (ideal R$ 25–150) · comissão 10 (desconhecida = neutra) · cabe em vídeo 3D 20 (nota do Lumi) − saturação até 10.
Categoria de risco (saúde, adulto, armas, apostas, financeiro, falsificado, tabaco) zera o score e o produto não entra no Radar.
Avaliações do marketplace são proxy de popularidade, **não vendas**; o painel explica cada parte.

## Funil do Lumi 4B (avaliação em 60 títulos rotulados, `tests/fixtures/avaliacao_funil.json`)
| Método | Acerto de nicho | Nota de vídeo na faixa |
|---|---|---|
| Palavras-chave | 68,3 % | — |
| Lumi sozinho | 61,7 % | 80 % |
| **Híbrido (usado)**: palavra-chave, senão Lumi | **76,7 %** | 80 % |
Os erros restantes são em boa parte nichos sobrepostos (suporte de celular: tecnologia ou carro). `python -m arara_pesquisa.radar.avaliar_funil [--regras|--hibrido]` repete a medição (~5 min com o Lumi ligado).

## Comandos (raiz do repositório, `ARARA_API_TOKEN` no ambiente; use `worker-pesquisa/.venv/bin/python` para Playwright)
```
PYTHONPATH=worker-pesquisa python -m arara_pesquisa.radar semear                       # 15 nichos
PYTHONPATH=worker-pesquisa python -m arara_pesquisa.radar rodar --fonte amazon_br [--nicho cozinha] [--lumi]
PYTHONPATH=worker-pesquisa python -m arara_pesquisa.radar rodar --fonte shopee_br      # sonda: registra BLOQUEADO
PYTHONPATH=worker-pesquisa python -m arara_pesquisa.radar sugerir                      # nichos específicos sugeridos
```
`--lumi` exige o servidor local (`scripts/iniciar-lumi.sh`) e `LUMI_API_TOKEN`.

## Painel
`#/radar`: status da última coleta por fonte, nichos, cartões com foto, preço, nota explicada, **Criar vídeo** (abre o assistente com o produto preenchido e, ao criar, marca o candidato como VIROU_VIDEO), Descartar/Reavaliar (administrador) e nichos sugeridos (Acompanhar).


## Cobertura ampla, limpeza e navegação assistida (marcos 072–074, 15/12/2026)

- **Amazon em profundidade** (`radar rodar --fonte amazon_br --profundo [--departamento X]`): 18 departamentos, cada um com Mais vendidos (páginas 1 e 2, com rolagem até 50 itens), Novidades, Em alta e as 8 principais subcategorias. O produto soma um sinal por lista em que aparece (`score_detalhe.listas`) e guarda a subcategoria real, que vira nome de nicho sugerido ("Pet Shop: Gatos"). Piloto: Pet Shop = 224 produtos em 2 min.
- **36 nichos semente** (eram 15), um para cada departamento mapeado mais nichos de interesse (churrasco, café e chá, camping, ciclismo, fotografia, papelaria, festa, segurança, solar, áudio, cama-mesa-banho, ferramentas elétricas...).
- **Painel**: resumo (produtos e nichos), filtros por nicho, lista (mais vendidos, novidades, em alta) e busca, com paginação ("Carregar mais"). API: `GET /dashboard/radar/products?nicho&status&lista&q&limit&offset` devolve `total`.
- **Limpeza a cada 30 h** (`RadarLimpeza`, `ARARA_RADAR_RETENCAO_DIAS`, padrão 30, mínimo 7): apaga sinais e produtos (Novo/Descartado, sem vídeo) não revistos há mais que a retenção, coletas velhas (menos a última de cada fonte) e nichos sugeridos vazios. Produto revisto renova `ultimo_visto`; aprovados e os que viraram vídeo ficam. Sob demanda: `POST /api/v1/radar/limpeza?dias=30` (token de serviço).
- **Shopee: Feed de produto** (`radar rodar --fonte shopee_br --feed`, links do portal em `SHOPEE_FEED_URLS`, são segredo): CSV oficial atualizado todo dia, sem credenciais de API. Traz título, preço, notas, curtidas, categoria e link; não traz vendas nem comissão. Funciona hoje.
- **Shopee: API oficial de afiliados** (`radar rodar --fonte shopee_br --api`, exige `SHOPEE_APP_ID` e `SHOPEE_APP_SECRET` no `.env`, do portal de afiliados). Traz vendas e comissão reais para o score. A navegação assistida NÃO funciona na Shopee (ela identifica o navegador automatizado, confirmado em 15/12/2026) e não é contornada. O coletor segue a descrição pública da API (assinatura SHA256 de app+timestamp+corpo+secret, `productOfferV2`) e **ainda não foi testado com credenciais reais**.
- **Mercado Livre: páginas salvas da Central de afiliados** (`radar importar-ml "~/Downloads/pagina.html" ...`): no painel de afiliados (mercadolivre.com.br/afiliados/hub), filtre (Mais vendidos, categoria), role até o fim e salve com Ctrl+S (página completa). O arquivo traz os cartões com vendas e % de ganho reais. É um passo manual seu, sem automação; salve fora do repositório. Funciona hoje.
- **Mercado Livre: API oficial** (`radar rodar --fonte mercado_livre_br --api`, exige `ML_CLIENT_ID` e `ML_CLIENT_SECRET`, app criado em developers.mercadolivre.com.br; token `client_credentials`, mais vendidos por categoria via `/highlights`). Comissão de afiliado do ML não tem API pública (fica neutra). **Não testado com credenciais reais.** A navegação assistida também foi barrada pela verificação humana do ML (confirmado em 15/12/2026) e não é contornada.
- **Navegação assistida** (sem uso hoje: Shopee e ML barraram): as páginas públicas bloqueiam navegador automatizado sem sessão. Agora há um perfil persistente por fonte em `~/.local/share/arara/radar/<fonte>` e janela visível.
  1. `radar abrir --fonte shopee_br` (ou `mercado_livre_br`): você entra na conta e resolve a verificação **uma vez**, na janela, e fecha com Enter.
  2. `radar rodar --fonte shopee_br --assistido [--nicho X]` (ML: lê Mais vendidos e até 15 categorias): lê só páginas públicas, devagar (8 s entre páginas), grava produtos com marketplace correto.
  Sem disfarce de automação: se o site pedir verificação ou login de novo, a coleta para como BLOQUEADO e a mensagem diz para repetir o passo 1. Os seletores desses dois sites ainda não foram validados contra as páginas reais (só contra páginas falsas).
- `scripts/rodar-radar.sh` roda tudo à mão (sem serviço).

### Mercado Livre com um clique (bookmarklet)
1. Crie um favorito no navegador com o conteúdo de `scripts/bookmarklet-ml.txt` como endereço (nome: "Enviar para o Arara").
2. No hub de afiliados (mercadolivre.com.br/afiliados/hub), escolha Mais vendidos e uma categoria e clique no favorito. Ele rola até carregar tudo e baixa `arara-ml-<hora>.json` em Downloads. Roda só no seu navegador, quando você clica; não envia nada pela rede.
3. `radar importar-ml --pasta ~/Downloads` importa os arquivos novos e marca como `.importado`; com `--observar` fica vigiando a pasta.
Os seletores do bookmarklet (`a.poly-component__title`, `aria-label` de preço) foram inferidos de um link real e **ainda não foram testados na página viva**.

## Agenda, comissão e link (marco 112, 18/12/2026)

- **Agenda configurável pela plataforma** (`radar_agenda`; painel admin `GET/PUT /api/v1/dashboard/admin/radar/agenda` e `POST …/rodar-agora`):
  - horários em São Paulo, fontes e Lumi ligado ou desligado.
  - **No host:** o serviço `arara-radar` (systemd --user, `worker-pesquisa/arara-radar.service`, `radar/agendado.py`) pergunta a cada 5 min `POST /api/v1/radar/agenda/vez` e recebe um lease de 3 h.
  - **Durante a coleta:**
    - sobe o Lumi só enquanto ela dura;
    - roda as fontes em processos separados e pula as que não têm credencial;
    - informa `…/agenda/fim`.
  - **Lumi:** os títulos já classificados ficam em cache (`~/.local/share/arara/radar/lumi_cache.json`). Cada fonte classifica até `ARARA_LUMI_ORCAMENTO` (800) títulos novos.
- **Comissão** (`radar_product.comissao_origem`):
  - `API` = Shopee pela API de afiliados;
  - `CENTRAL` = central do Mercado Livre;
  - `TABELA` = Amazon, estimada pela Comissão Padrão Fixa por categoria (`radar/comissao_amazon.json`, fonte e data no arquivo).
  
  O score dá peso menor à estimada (`comissao_estimada_fator`). O painel recebe `comissaoValor` em R$.
- **Link de afiliado:**
  - pelo painel: `POST /api/v1/dashboard/radar/products/{id}/link` (frente LINK, credencial em Integrações → Afiliados);
  - pelo WhatsApp: `AFILIADO <n>`.
  
  A lista do `RADAR` manda a comissão e o link normal do produto. O link de afiliado só sai quando a pessoa pede.
- **Resumo das 20h:** quem tem a frente RADAR recebe até 3 achados novos, com a comissão e o link.
- **Plano `radar-afiliado`:** R$ 19,90/mês, frentes RADAR e LINK, sem vídeo.
- **Preferências de cada cliente** (`radar_preferencia`, `GET/PUT /api/v1/dashboard/radar/preferencias`, frente RADAR):
  - o que se escolhe: lojas, nichos, faixa de preço, comissão mínima e achados por dia no resumo (0 a 10);
  - onde vale: no painel (`?todas=true` ignora), na lista `RADAR` do WhatsApp e no resumo das 20h;
  - a coleta continua uma só, na agenda do admin; a API aberta não aplica o filtro;
  - com comissão mínima, o produto sem comissão conhecida fica de fora.
- **Aviso no WhatsApp (21/12):** quando a busca termina (OK ou parcial), o operador recebe os 3 melhores com comissão e link.
- **Tempo da coleta (21/12):** as fontes rápidas rodam primeiro e a Amazon por último; a Amazon não começa departamento novo depois de 75 min e a coleta seguinte começa pelos que ficaram de fora (`amazon_rodizio.json`). "Sugerir" tem 5 min reservados e roda sempre. O cache do Lumi é gravado a cada lote.
