# Teste 01 v3 — o copo e a mesa

Vídeo vertical 720×1280 com cerca de 10,75 s, em 3D cartoon colorido. Tem a narração Kokoro (voz Santa, sem risada) e legendas palavra por palavra. Personagem, objetos e cenário são originais e procedurais: nada foi baixado e nenhum modelo foi importado. O v1 (`../cena.py`) e o v2 (`../v2/`) ficaram intactos.

## Arquivos

| Arquivo | Papel |
|---|---|
| `cena.py` | Cena, materiais, rig, animação, câmera e luzes (Blender 5.2, EEVEE). Os tempos vêm de `palavras.json`. |
| `alinhar_narracao.py` | Extrai do próprio Kokoro o início e o fim de cada palavra e grava `palavras.json`. |
| `palavras.json` | 32 palavras com tempos, em segundos dentro do WAV. |
| `legendas.py` | Gera `saida/legendas.ass`: blocos curtos, palavra falada em amarelo, demais em branco, contorno escuro. |
| `render.sh` | Pipeline completo: cor (OCIO), quadros + `.blend`, legendas, MP4 com áudio, conferência. |
| `verificar.sh` | Mostra streams, duração, contagem de quadros, início da fala, loudness e uma prancha de quadros. |
| `testes/teste_liquido.py` | Teste de viabilidade da simulação Mantaflow (ver "Água"). |
| `saida/` (ignorada no Git) | `teste01-v3.mp4`, `cena-v3.blend`, `frames/`, `legendas.ass`, `conferencia.png`, `render.log`. |

## Como renderizar de novo

```bash
cd experimentos/animacao-01/v3
./render.sh --teste             # 12 quadros representativos em saida/teste/ (~45 s)
./render.sh                     # vídeo completo: saida/teste01-v3.mp4 (~15 min)
RES=540 SAMPLES=24 ./render.sh  # versão mais leve para iterar
bash verificar.sh               # só a conferência do MP4 existente
```

Requisitos: Blender 5.2 (testado no 5.2.4 do Fedora, EEVEE na GPU RX 580 via OpenGL), FFmpeg com `libass` e um encoder H.264, e a fonte Noto Sans Black. O `palavras.json` já vem pronto. Se o texto da narração mudar, rode `../../../.venv-kokoro/bin/python -I alinhar_narracao.py` (o script aborta se a ressíntese não bater com o WAV).

O `.blend` salvo tem a cena completa e a narração no editor de vídeo (canal 1, a partir de 0,35 s), para conferir a sincronia dentro do Blender. O MP4 final, porém, é montado pelo FFmpeg.

## O que melhorou em relação ao v1/v2

- **Render**: saiu do Workbench (cores chapadas) para o EEVEE, com sombras suaves, reflexos em raytracing de tela, GI rápida, profundidade de campo e tonemapping AgX "Punchy". A luz tem três pontos: área quente de chave, preenchimento frio e spot de recorte por trás.
- **Cenário**:
  - assoalho em tábuas com veios e frestas (textura procedural de tijolo);
  - parede quente com lambri verde-azulado de réguas, roda-meio e rodapé;
  - janela com moldura, peitoril, céu e morros, e cortina;
  - quadro abstrato sem texto, prateleira com livros e vaso, planta grande no chão;
  - mesa de madeira envernizada com saia e pernas torneadas, e uma suculenta.
- **Copo**: tumbler afunilado com parede espessa, vidro estilizado translúcido e água dentro que esvazia quando ele tomba.
- **Pano**: microfibra rosa com relevo de waffle, debrum escuro e rugas. Dobra enquanto cai e fica mais escuro e brilhante conforme absorve água.
- **Personagem**:
  - **Proporções e roupa**: cabeça grande, moletom laranja em caixa arredondada com bolso canguru, capuz, cordões com ponteiras e punhos; calça jeans; tênis com faixa.
  - **Rosto**: olhos com íris, pupila e brilho; pálpebras animadas (sonolento, aberto, arregalado, piscadas); sobrancelhas expressivas; nariz, bochechas, orelhas, cabelo com topete e costeletas.
  - **Boca**: dentes e língua, com seis formas (neutra, malícia, sorriso, "O", grito e "ops" ondulado) misturadas por shape keys.
  - **Braços e mãos**: armature com IK e polos de cotovelo; manga única com pesos suaves, que dobra sem emendas. Mãos com palma, quatro dedos de duas falanges e polegar, com poses (relaxada, apontando, agarrando, aberta).
- **Interação braço–copo**: uma restrição Damped Track faz a mão apontar o indicador para o copo, e o alvo do punho recua ao longo dessa direção. O dedo encosta na borda do copo e o empurra durante "derrubar", como um gato derrubando um copo. Em seguida vêm o susto, o pânico, o pano, a esfregação, o pano erguido como troféu e o "ops" para a poça do chão.
- **Água**: poças que avançam e se fundem, com borda orgânica e menisco brilhante; jorro curto na boca do copo, respingos ao bater, fio escorrendo pela borda e poça no chão. No fim, pingos com ondinhas.
- **Áudio e legendas**: narração integrada e legendas sincronizadas palavra a palavra, numa faixa segura abaixo da ação.

## Água: simulação real × aproximação (escolha documentada)

Testei o Mantaflow (FLIP) nesta máquina (Xeon E5-2650 v4, 24 threads) com `testes/teste_liquido.py`. O teste cobre 60 quadros de um copo de água derramado na metade direita da mesa, caindo no chão:

| Resolução | Bake | Cache | Resultado visual |
|---|---|---|---|
| 64 | 28 s | 36 MB | Lâmina granulosa cobrindo a mesa inteira; no chão sobram bolinhas soltas. |
| 128 | 3 min 38 s | 248 MB | Mais detalhe, mas ainda granuloso; a poça fina do chão vira pontinhos. |

Simular é viável em tempo, mas o resultado não serve:
- Uma poça de poucos milímetros precisaria de resolução 300 ou mais, o que daria horas de bake e gigabytes de cache.
- O FLIP não deixa decidir para onde a água vai nem quando ela chega, e a piada precisa dessa marcação.
- Não há como o pano absorver líquido simulado.

**Por isso usei uma aproximação procedural, documentada em `cena.py`, função `poca`.** Cada poça é uma grade densa de Geometry Nodes cuja altura vem da soma de gaussianas. Cada gaussiana é um empty animado: posição, raios e peso. A grade sobe onde o campo passa do limiar e afunda sob a mesa ou o chão no resto. A borda visível é a interseção suave com a superfície, e manchas vizinhas se fundem como metaballs, com um ruído que deixa o contorno irregular. A absorção é cada mancha zerar o peso quando o pano passa por cima. O jorro e o fio são curvas com bevel crescendo ao longo do caminho; respingos e pingos seguem parábolas calculadas.

Também tentei metaballs. No Blender 5.2 em modo headless, famílias de metaballs não geraram malha confiável, então descartei.

## Narração e sincronia

- **Áudio**: `experimentos/vozes-kokoro/saida/santa-frase-sem-risada.wav`, 9,664 s, mantido integralmente, com os palavrões. No vídeo entra com 0,35 s de atraso e termina 0,75 s antes do fim, então nenhuma palavra é cortada. Leva ganho de +8 dB com limitador de pico (−1,5 dBFS); o original era baixo, com −25,9 LUFS.
- **Tempos das palavras**: sem reconhecimento de fala. O modelo Kokoro devolve a duração prevista de cada fonema. `alinhar_narracao.py` refaz a síntese com o mesmo texto, voz e velocidade e confere duas coisas: comprimento idêntico (231.936 amostras) e envelope de volume com correlação 1,000 em relação ao WAV. Só então converte as durações em tempos de palavra. A forma de onda não repete amostra a amostra porque o decodificador do Kokoro injeta ruído, mas o ritmo é determinístico.
- **Animação**: `cena.py` lê `palavras.json`. Cada ação é marcada pela palavra correspondente:

| Palavra (tempo no vídeo) | Ação |
|---|---|
| "Tudo tranquilo" (0,40 s) | Balança cantarolando; dedos tamborilam na mesa. |
| "arrombado" (1,63 s) | Olha para a câmera com cara de arte. |
| "decidiu" (2,15 s) | Mira o copo e estica o indicador. |
| "derrubar" (2,75 s) | Hesita, encosta e empurra; o copo tomba aos ~2,87 s. |
| "porra" / "copo" (3,28–3,6 s) | Susto, água jorra. |
| "Calma, ninguém entra em pânico" (4,35–6,0 s) | Pânico: pulos, braços para cima, suor. |
| "pano" (6,20 s) | O pano cai do alto. |
| "cena" (6,93 s) | Ele agarra o pano. |
| "salva o roteiro" (7,35–8,4 s) | Esfrega; a mesa seca; ergue o pano como troféu. |
| "já o chão" (8,5–9,05 s) | A câmera desce para a poça. |
| "é outra história" (9,1–10,0 s) | Cara de "ops"; pingos caem na poça. |

## Legendas

- **Fonte**: Noto Sans Black, 68 px, branca, contorno escuro de 5 px e sombra.
- **Posição**: centralizadas, com a base a 80% da altura. Um bloco de duas linhas ocupa mais ou menos de 68% a 80%, abaixo do rosto e do tampo da mesa e acima da área da interface das plataformas.
- **Destaque**: em amarelo desde o início da palavra até 0,12 s depois do fim; as outras palavras ficam brancas.
- **Blocos**: dez blocos de uma ou duas linhas curtas (ex.: "até que esse / arrombado", "é outra / história...").

## Verificação

Rodar `bash verificar.sh` (já incluído no final de `render.sh`). Resultado da última execução:

- **Vídeo**: H.264 High, 720×1280, `yuv420p`, 24 fps, 258 quadros lidos, 10,750 s, 7,75 MB (cerca de 5,8 Mb/s no total).
- **Áudio**: AAC LC, 48 kHz, estéreo, 10,750 s. A fala começa em 0,393 s (primeira palavra prevista em 0,40 s) e termina em 9,93 s, deixando 0,8 s de silêncio no fim, sem corte. Loudness integrada de −18,1 LUFS e pico de −1,52 dBFS.
- **Render**: 10 min 40 s no total, cerca de 2,35 s por quadro no EEVEE (RX 580), com 48 amostras.
- **Conferência visual** (`saida/conferencia.png`, 12 quadros de 0,5 s a 10,6 s): em cada quadro a palavra amarela é a que está sendo falada naquele instante, e a legenda não cobre o rosto, o copo, a mão nem as poças. Inclui o derrubar, o pânico, a esfregação e o final com a poça no chão, que fica acima da legenda.
- **Testes anteriores** (`./render.sh --teste` e closes do rosto com `--rosto`) usados para ajustar poses, olhos, boca e enquadramento.

## Limitações

- **Água**: é uma aproximação artística, não física. Não há volume conservado, e a poça "aparece" sob o fio em vez de ser alimentada por ele. O fio é um tubo liso, sem turbulência, e os respingos são poucas esferas.
- **Pano**: não há simulação de tecido. Quedas e dobras são deformações animadas (bend e rugas), o que dá uma silhueta meio "espinhuda" durante a queda. Ele também não envolve de fato a mão que o segura.
- **Personagem**: as peças do rosto são primitivas sobrepostas, não uma malha esculpida única. De perto aparecem encaixes (pálpebras, sobrancelhas). As pernas não andam e os pés ficam fixos. O IK não tem limites articulares; as poses foram conferidas quadro a quadro, mas mudar os tempos pode gerar cotovelos estranhos.
- **Interação**: o contato dedo–copo é aproximado. Não há colisão; o copo tomba por quadros-chave sincronizados com o empurrão.
- **Cor**: o Blender do Fedora traz um `config.ocio` versão 2.5 que a OpenColorIO 2.4 do sistema não lê. `render.sh` cria em `saida/ocio/` uma cópia marcada como 2.4, porque sem isso não há AgX. Num Blender oficial isso não é necessário, mas também não atrapalha.
- **Codificador**: o FFmpeg instalado não tem `libx264`, então o vídeo sai em `libopenh264` (6 Mb/s). O script usa `libx264` com CRF 18 automaticamente se ele existir.
- **Duração**: o vídeo dura 10,75 s, um pouco acima dos 10 s do briefing original, para caber a narração inteira.
- **Conteúdo**: a narração tem palavrões ("arrombado", "porra"), mantidos como pedido. Avalie a adequação antes de publicar em qualquer plataforma. Não há marca, preço nem promessa sobre o pano; a cena mostra explicitamente o limite (o chão continua molhado).
