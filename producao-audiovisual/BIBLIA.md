# Bíblia de estilo da série

Fonte da coesão entre episódios. O que dá para virar número está em
`blender/estudio/estilo.py` e é aplicado pelo código; este documento explica o porquê.

## Protagonista

- É sempre o mesmo boneco (`Protagonista`). Rosto, proporções, pele, cabelo e olhos não mudam; ver `elenco/protagonista.md`.
- O figurino segue o contexto:

  | Contexto | Figurino |
  |---|---|
  | Cama e noite | `pijama` |
  | Cozinha | qualquer figurino `+ avental` |
  | Trabalho e home office | `social` |
  | Calor, parque, garagem e sala de estar | `camiseta_bermuda` |
  | Resto | `moletom` (padrão) |

- Nome: um apelido por episódio, de `elenco/apelidos.json` (ex.: "Encosto de Air Fryer"), ligado ao produto quando der. Use o `artigo` e a `pronuncia` do arquivo.

## Personalidade em movimento

- É exagerado e "cartoon", mas legível. Cada ação tem **antecipação** (4 quadros no sentido contrário), **ação** (5 quadros), **exagero** (passa 12% do ponto e volta), **assentamento** (5 quadros) e **pose mantida** de pelo menos 8 quadros.
- Toda ação parte da pose `parado` e volta a ela (`animacao.poses.parado`). Por isso um corte nunca pega o boneco numa pose "quebrada".
- **Gag recorrente:** `reacoes.olhar_camera`, a quebra da quarta parede depois da piada ou do produto. Use uma vez por episódio, no máximo duas.
- Reações prontas: susto, facepalm, sei_la, comemorar, raiva, cochilar e desmaiar. Prefira uma delas antes de animar à mão; se criar uma nova, ela entra em `reacoes.py` com `@acao`.
- **Vida automática:** `base.vida(p)` liga fala, piscadas, respiração e microssacadas. Chame por último, porque ela lê o que já foi animado.
- **Fala:** visemas somados à emoção. Durante falas longas, use emoções de boca fechada (sorriso ou malícia com peso ≤ 0,7) para a boca não abrir demais.

## Câmera

| Plano | Lente | Uso |
|---|---|---|
| Geral | 26 mm | Abertura, entrada no cômodo, ação física grande |
| Médio | 35 mm | Diálogo e reação (padrão) |
| Close | 50 mm | Rosto, piada, olhar para a câmera |
| Produto | 50 mm | Produto em destaque, luz de produto ligada |

- A câmera fica na altura dos olhos (1,45 m). Use plongée e contra-plongée só para gag.
- Tremor (`estilo.TREMOR`): `leve` no esforço, `climax` na queda ou no impacto, `impacto` em pancadas curtas. Fora disso, câmera parada.
- Cortes secos (`Camera.corte`) entre planos. Movimento de câmera só para acompanhar a entrada ou uma revelação.
- Cada cenário tem planos com nome, guardados no preset (`acervo/cenarios/*.json`), para o mesmo cômodo ser filmado igual em todos os episódios: `cam = Camera(T, planos=spec["planos"])` e `cam.plano(seg, "medio")` (corte seco a partir do segundo plano).
- Cenários prontos: quarto (noite, pijama), cozinha (avental), escritorio (social, sentado atrás da mesa), sala (sofá e TV), banheiro (moletom), garagem e parque (camiseta e bermuda).

## Cor e luz

- Paleta saturada e quente nos interiores de dia. À noite, azul-violeta com luz de abajur quente.
- O produto sempre ganha luz própria (spot quente) no plano de produto.
- O render é EEVEE com AgX Punchy (ver `README.md`, Limitações).

## Legendas e som

- Legenda palavra a palavra, com a palavra falada em amarelo e base a 80% da altura. O rosto nunca fica na faixa da legenda (a verificação automática reprova).
- Voz Kokoro `pm_santa`. As pausas de ênfase vêm do campo `pausas` do pacote, e não de texto com reticências.
- Palavrão só quando o roteiro aprovado tiver, sempre bipado parcial. Risada de fundo só com aprovação.

## Fluxo de um episódio (econômico em tokens)

1. Ler `blender/acervo/catalogo.json`: ativos, figurinos, ações e cenários. Não abrir código.
2. Copiar o preset do cenário (`acervo/cenarios/<nome>.json`) para `cenario.json` do episódio e ajustar.
3. Escrever `cena.py` só com chamadas de alto nível: `Protagonista`, `locomocao`, `veiculos`, `reacoes`, `maos`, `Camera`, e `base.vida(p)` no fim.
   Ação que desloca o corpo (andar, pedalar) usa a biblioteca, que move a raiz e as pernas juntas; nunca uma pose parada no
   lugar. Bicicleta: `veiculos.Bicicleta(objs["bike"], p)` ajusta a escala ao protagonista (perna de 0,61 m) e faz rodas e
   pedais girarem; montado, só reações de rosto e cabeça.
4. Rodar a esteira com `--teste` (folha de quadros), conferir e só então fazer o render completo.
