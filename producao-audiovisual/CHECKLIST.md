# Checklist de qualidade por episódio

**[auto]** = conferido por `esteira/verificar.py` (resultado em `saida/relatorio.json`).
**[humano]** = precisa de olho e ouvido. Marque no README do episódio o que foi conferido.

## Antes do render completo
- [ ] [humano] O texto da narração é exatamente o aprovado: palavrões, intensidade do humor, nenhuma risada acrescentada.
- [ ] [humano] Ouvir `saida/narracao.wav` e conferir a pronúncia. Se uma palavra soar errada, ajustar `narracao.pronuncia` no pacote, com os fonemas que aparecem em `resultado.json → etapas.narracao.fonemas`.
- [ ] [auto] O pacote é válido: sem voz da Microsoft, sem preço ou link, toda afirmação tem fonte.
- [ ] [humano] Folha de teste (`--teste` → `saida/folha_teste.png`):
  - rosto legível em todos os planos;
  - mãos e objetos se tocam (cabo na tomada, celular na mão);
  - nada atravessa o corpo de forma visível;
  - o produto aparece com clareza;
  - os planos cortam nos beats.

## Imagem
- [ ] [auto] H.264, yuv420p, 720×1280, 24 fps e o número de quadros esperado.
- [ ] [auto] O vídeo decodifica do começo ao fim sem erro.
- [ ] [humano] `saida/conferencia.png` sem deformações graves: dedos, braços que atravessam, olhos.
- [ ] [humano] Física da queda: o corpo não atravessa chão nem cama, não "decola" na soltura e termina dentro do quadro.
- [ ] [humano] O tremor de câmera não esconde a ação principal.

## Áudio
- [ ] [auto] AAC 48 kHz, loudness integrada de −16 ± 1,5 LUFS e pico verdadeiro ≤ −1 dBTP.
- [ ] [auto] Nenhuma palavra cortada: a última palavra termina ao menos 0,2 s antes do fim.
- [ ] [auto] A fala começa no instante esperado (silencedetect, tolerância de 0,25 s).
- [ ] [humano] Bipe parcial (padrão): dá para reconhecer o palavrão ("ca-BIP-lho") e o bipe
  soa limpo, não estourado. Com `censura.bipe.modo: "inteiro"`, ele cobre a palavra toda.
- [ ] [humano] As pausas de ênfase (`narracao.pausas`) caem onde a piada pede, sem silêncio morto.
- [ ] [humano] O estouro proposital soa como piada, não como defeito: só no trecho marcado.
- [ ] [humano] Os efeitos sonoros caem nos beats certos.

## Legendas
- [ ] [auto] Todos os blocos ficam na faixa vertical segura (58–88 % da altura) e longe das laterais.
- [ ] [auto] As legendas não cobrem as zonas protegidas (rosto e produto), pela telemetria do Blender.
- [ ] [auto] A palavra censurada aparece mascarada (ex.: `c#r@lh%`).
- [ ] [humano] A palavra amarela acompanha a fala, e os blocos não trocam rápido demais.

## Duração e compatibilidade
- [ ] [auto] MP4 com `+faststart` (moov antes de mdat).
- [ ] [humano] Abrir o arquivo no celular: tocar, com som, e conferir a legenda dentro da tela.

## Direitos e conteúdo
- [ ] [auto] `recursos.json` lista todos os recursos. Nenhuma mídia fora do inventário, e nenhum `images.load` ou `sounds.load` no script de cena.
- [ ] [humano] Produto genérico, sem marca de terceiros visível.
- [ ] [humano] Nenhuma afirmação de benefício, preço ou disponibilidade sem fonte.
- [ ] [humano] Revisar os termos da voz Kokoro antes de uso comercial.

## Entrega
- [ ] Os quadros PNG apagados (`manter_quadros: false`); ficam o MP4, o `.blend`, as legendas, a trilha e os relatórios.
- [ ] Nada de `saida/`, modelo, vídeo ou segredo no Git.
- [ ] Nada publicado e nenhuma mensagem enviada.
