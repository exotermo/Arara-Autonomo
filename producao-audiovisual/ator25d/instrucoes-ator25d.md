# Arte em camadas de um ator 2.5D

Você desenha UM personagem como uma pilha de camadas recortadas, para ser animado em 2.5D (camadas em profundidade, câmera com paralaxe).
Trabalhe só na pasta indicada no pedido. Escreva os arquivos SVG e o `camadas.json`. Não rode comandos.

## Regras da tela
- Cada camada é um `.svg` com `viewBox="0 0 1024 1024"` (width e height 1024). Todas usam a MESMA tela: as partes já nascem no lugar certo do
  personagem, e empilhadas formam o desenho completo.
- Fundo transparente. Nada de fundo, cenário ou chão (a única exceção é a `sombra`, uma mancha escura no chão).
- Só formas vetoriais (`path`, `rect`, `circle`, `ellipse`, `polygon`, `line`, `g`). Sem `<image>`, `<script>`, `<use>`, texto, fontes ou
  qualquer endereço externo.
- Personagem de frente, em pé, ocupando de 55% a 80% da altura, centralizado, com pelo menos 48 px de margem da borda em todos os lados (cabelo, chapéu e mãos contam).
- Estilo: vetor chapado, contorno escuro de uns 6 a 8 px, cores saturadas e poucas sombras (como desenho animado recortado em papel).
  Mantenha o mesmo contorno e a mesma paleta em todas as camadas.

## Papéis (cada um aparece uma vez; os obrigatórios precisam existir)
{PAPEIS}

## Como as camadas se encaixam
- `olhos` e `olhos_fechados` ficam EXATAMENTE no mesmo lugar (o personagem pisca trocando uma pela outra). Mesmo vale para `boca` e
  `boca_aberta` (o personagem fala trocando uma pela outra).
- Olhos, boca e `acessorio` ficam em cima da `cabeca` e vão junto com ela quando ela mexe. A `cabeca` não tem olhos nem boca desenhados.
- Partes que se sobrepõem (braço sobre o corpo) devem se encaixar sem buraco: avance um pouco por baixo da camada vizinha.
- Mantenha de 6 a 12 camadas.

## camadas.json
```json
{"personagem": "Nome", "camadas": [
  {"papel": "sombra", "arquivo": "sombra.svg"},
  {"papel": "corpo", "arquivo": "corpo.svg", "pivo": [512, 940]},
  {"papel": "cabeca", "arquivo": "cabeca.svg", "pivo": [512, 520]}
]}
```
- `pivo` é o ponto [x, y] da tela (0 a 1024; y cresce para baixo) em torno do qual a parte gira: o pescoço para a `cabeca`, o ombro para os
  braços e a base (onde pisa) para o `corpo`. É obrigatório nos papéis marcados "pede pivô".
- O `arquivo` fica na mesma pasta, sem subpastas, e termina em `.svg`.

## Se o pedido trouxer correção
Leia o problema apontado, corrija só as camadas afetadas e mantenha o resto do desenho igual.
