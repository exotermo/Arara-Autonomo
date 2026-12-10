# Protagonista da série

O boneco do episódio 01 ("cabo curto") é o protagonista fixo. No código ele é
`estudio.protagonista.Protagonista`; a identidade fica em `IDENTIDADE` (mesmo arquivo).

```python
from estudio.protagonista import Protagonista
M = Protagonista.paleta("social")                        # materiais da identidade + figurino
p = Protagonista(M, T, figurino="social")                # rig completo sempre
p = Protagonista(M, T, figurino="camiseta_bermuda", avental=True, raiz=(0.4, 0.2, 0))
```

## Nome (a escolher)

| Sugestão | Fonemas no Kokoro `pm_santa` | Observação |
|---|---|---|
| **Dinho** | `/dʒˈiɲʊ/` | Pronúncia certa sem ajuste. Curto, simpático. |
| **Beto** | `/bˈɛtʊ/` | Pronúncia certa sem ajuste ("Béto"). |
| **Juca** | `/ʒˈukæ/` | O "a" final sai aberto demais; precisa de `"pronuncia": {"Juca": "ʒˈukɐ"}` no pacote. |

Para ouvir: `elenco/nomes/{Dinho,Beto,Juca}.wav`, com a frase "Oi, eu sou o ___. E o meu cabo é curto demais!".
Esses arquivos ficam fora do Git. Até a escolha, o código usa o nome "protagonista".

## O que não muda (identidade)

| Item | Valor |
|---|---|
| Altura | ~1,69 m (pés em z=0 da raiz). A cabeça tem cerca de 1/4 da altura. |
| Cabeça | Elipsoide 0,40 × 0,37 × 0,41 m; olhos grandes (raio 4,7 cm) com pálpebra animável |
| Cabelo | Calota com 4 mechas na testa e costeletas, cor `#654535` |
| Pele | `#EDB189`; bochechas `#FFB3AD` |
| Íris | Verde `#89C461` |
| Mãos | 4 dedos + polegar; palma em "luva" com nós dos dedos |
| Braço | Braço 0,25 m, antebraço 0,24 m, mão 0,075 m. Cotovelo e punho articulados. |
| Boca | Recortada, com dentes e língua; 8 formas: neutra, sorriso, O, grito, malícia, ops, bocejo, dor |

Um episódio pode escolher figurino, avental, posição, animação e câmera. Rosto, proporções e cores
da identidade não mudam; se precisar de variação (ex.: suado, sujo), ela entra como acessório ou
efeito, sem alterar a malha base.

## Figurinos (`estudio/figurinos.py`)

| Figurino | Peças | Cores principais | Quando usar |
|---|---|---|---|
| `moletom` (padrão) | Moletom com capuz e bolso, jeans, tênis | `#FF9527` / `#CE6919`, jeans `#617CAD` | Dia a dia, qualquer cômodo |
| `pijama` | Listrado, gola com botões, meias xadrez | Azul `#C4E5FF` e branco | Quarto, noite, cama |
| `camiseta_bermuda` | Manga curta, bermuda, chinelo | Camiseta `#FDD450`, bermuda `#C4BC99` | Sala, parque, garagem, calor |
| `social` | Camisa com colarinho, gravata, calça, sapato | Camisa `#DDEDFF`, calça `#696C79`, gravata `#E75059` | Home office, trabalho |
| `+ avental` | Por cima de qualquer figurino | Xadrez `#ED5959` e branco | Cozinha |

## Rig (o que dá para animar)

- Coluna com 3 ossos: `coluna(seg, flexao, lateral, torcao)`.
- Braços com IK e **cotovelo de verdade**:
  - pré-dobra de 2 cm, e o cotovelo aponta para o polo;
  - transição de pesos de 2,5 cm e volume preservado;
  - `alvo`, `polo`, `mira`, `borracha` (curva de mangueira só quando pedida).
- **Punho limitado:** ±75° de flexão, ±30° de desvio e ±25° de giro, com pulso de pele visível. API: `punho(lado, seg, flexao, desvio)`.
- 9 gestos de mão: aberta, relaxada, punho, agarrar, segurar_celular, apontar, joia, garra, espalhada.
- Pernas com IK (joelho): `perna(lado, seg, pe, joelho)`.
- Ragdoll para quedas: `ragdoll.Ragdoll`.

## Ficha visual

```bash
BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh) blender -b --factory-startup \
  --python producao-audiovisual/elenco/ficha.py -- [--so vistas,expressoes,gestos,braco,figurinos]
```

Gera em `elenco/` as folhas `ficha_vistas.png`, `ficha_expressoes.png`, `ficha_gestos.png`, `ficha_braco.png` e
`figurinos.png`. Ficam fora do Git e são regeneradas em cerca de 1 minuto.
