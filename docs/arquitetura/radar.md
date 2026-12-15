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
