# Produção audiovisual: esteira reutilizável

Esta é a frente audiovisual do Arara Autônomo. Ela transforma um **pacote de episódio
aprovado** em um vídeo vertical revisável, sem publicar nada:

```
pacote.json ──► narração Kokoro (pm_santa) ──► trilha (bipe, efeitos, estouro, −16 LUFS)
            ──► legendas ASS palavra a palavra ──► quadros de teste ──► render Blender EEVEE
            ──► montagem (FFmpeg | FilmCraft) ──► verificação ──► resultado.json
```

O estilo visual é o da v3 aprovada (`experimentos/animacao-01/v3`, `PROMPT_MESTRE.md`):
3D cartoon colorido, personagem procedural e legendas brancas com a palavra falada em amarelo.
A v3 não foi alterada; a biblioteca é uma cópia refatorada dela.

## Estrutura

| Caminho | Papel |
|---|---|
| `esteira/executar.py` | Linha de comando: recebe um `pacote.json` e grava `resultado.json` (status, etapas, artefatos com SHA-256, metadados, erros) |
| `esteira/pacote.py` | Lê o pacote, aplica os padrões e valida as regras (voz, produto, links, formato) |
| `esteira/narracao.py` | Kokoro local: WAV e tempos de cada palavra **na mesma execução**, com mapa de pronúncia (roda no `.venv-kokoro`) |
| `esteira/audio.py` | Trilha a 48 kHz: voz, bipe de censura, efeitos sintetizados, estouro proposital, loudness |
| `esteira/legendas.py` | ASS palavra a palavra com quebra automática equilibrada, máscara para palavrões e SRT para o FilmCraft |
| `esteira/montagem.py` | `montar(backend)`: `ffmpeg` (padrão) ou `filmcraft` (CLI headless, também gera um `.fcproj` editável) |
| `esteira/verificar.py` | Verificações automáticas: grava `relatorio.json` e `conferencia.png` |
| `blender/estudio/` | Biblioteca Blender: `base`, `materiais`, `personagem`, `camera` (com tremor), `luzes`, `tempo`, `render`, `telemetria`, `liquido`, `cabo`, `objetos`, `cenario_sala` (v3) e `cenario_quarto` |
| `blender/ocio.sh` | Contorno da configuração de cor (AgX) para o Blender 5.2 do Fedora |
| `contrato/` | Contrato **proposto** com o Arara: `CONTRATO.md`, esquemas e exemplo |
| `ferramentas/filmcraft/` | Avaliação do ArtCraft e do FilmCraft, mais a instalação e a remoção (no nível do usuário) |
| `testes/` | `test_esteira.py` (unitários) e `regressao_v3.py` (biblioteca × v3) |
| `CHECKLIST.md` | Checklist de qualidade, com itens automáticos e humanos |

O primeiro episódio feito com a esteira está em `experimentos/episodio-01-cabo-curto/`.

## Como usar

```bash
# requisitos: blender 5.2, ffmpeg com libass, .venv-kokoro (kokoro-onnx) e modelos em experimentos/vozes-kokoro
python3 producao-audiovisual/esteira/executar.py experimentos/episodio-01-cabo-curto/pacote.json --teste
#   -> saida/folha_teste.png (cerca de 35 s): conferir antes do render completo
python3 producao-audiovisual/esteira/executar.py experimentos/episodio-01-cabo-curto/pacote.json
#   -> saida/<id>.mp4, conferencia.png, relatorio.json, resultado.json (cerca de 10 min neste PC: 1,6 s por quadro a 720p com 48 amostras)
python3 producao-audiovisual/esteira/executar.py <pacote> --etapas montagem,verificacao   # refaz só essas etapas

# testes
python3 -m unittest discover -s producao-audiovisual/testes -v
export BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh)
blender -b --factory-startup --python producao-audiovisual/testes/regressao_v3.py -- --out /tmp/reg --frames 12 --res 540
```

Peças avulsas:
- `narracao.py --texto ... --wav ... --palavras ...`
- `audio.py palavras.json trilha.wav --duracao 13.7 --censura caralho`
- `legendas.py palavras.json legendas.ass --censura caralho`
- `verificar.py video.mp4 --palavras ... --ass ...`

Para um episódio novo:
1. Copiar a pasta do episódio 01.
2. Escrever o `pacote.json` com o texto aprovado.
3. Montar o `cena.py` com a biblioteca. Os tempos vêm de `T.W("palavra")`, e os planos usam
   `cam.corte`, `cam.pose` e `cam.tremor`.
4. Iterar com `--teste` até a folha ficar boa.

## O que foi testado

| Teste | Resultado |
|---|---|
| Regressão da biblioteca: sala e personagem da v3, quadro 12 | Praticamente idêntico ao quadro 0012 da v3 (o copo ficou de fora de propósito); 8,7 s/quadro a 540 px |
| Regressão da narração com o texto da v3 | Tempos iguais aos de `v3/palavras.json` (diferença máxima de 0,0 s) |
| Narração do episódio 01, ressintetizada pela esteira | Tempos idênticos à execução anterior (diferença de 0,0 s) |
| Trilha do episódio 01 | −15,9 LUFS, pico verdadeiro −5,6 dBTP; bipe de 7,28 a 7,72 s; estouro de 6,65 a 7,83 s |
| `test_esteira.py` | 9 testes ok: máscara, quebra de blocos, ASS, estouro, efeitos, regras do pacote, esquemas, `--help` |
| FilmCraft (CLI headless) | Importação, timeline, legenda SRT estilizada e exportação H.264/AAC ok (ver `ferramentas/filmcraft/AVALIACAO.md`) |
| Episódio 01 completo pela esteira | Ver `experimentos/episodio-01-cabo-curto/README.md` |

## Limitações reais (RX 580, Blender e aproximações)

**Hardware e ferramentas**
- **RX 580 (Polaris, GCN 4) só renderiza no EEVEE**, via OpenGL. No Blender 5.2.4, o Cycles com
  HIP lista apenas a CPU (Xeon E5-2650 v4), porque o HIP não suporta Polaris. Em CPU, o Cycles
  seria lento demais para a série. Testado em 2026-12-09.
- O EEVEE não faz cáusticas, refração física nem GI em path tracing. O raytracing de tela
  falha nas bordas (reflexos somem fora da tela).
- O Blender 5.2 do Fedora vem com OCIO 2.5 e a configuração exige 2.4. `blender/ocio.sh`
  cria uma cópia ajustada em `~/.cache`. Sem `BLENDER_OCIO`, a cor sai errada.
- O FFmpeg do Fedora não tem `libx264`. A montagem usa `libopenh264` a 6 Mb/s e troca
  sozinha para o `libx264` CRF 18 quando ele existir.
- Disco: um episódio de 13 s gera cerca de 0,5 GB de PNG, que são apagados depois da montagem.
  Há pouco espaço livre em `/home`, então nada de 4K nem de quadros guardados.

**Aproximações: nada aqui é simulação física**
- **Água** (`liquido.py`): campo de alturas em Geometry Nodes controlado por empties. O Mantaflow
  foi testado na v3 e reprovado (granulado e lento).
- **Cabo** (`cabo.py`): curva com flecha parabólica calculada pela distância entre as pontas,
  presa ao chão por um limite simples. Não colide com o corpo nem com os móveis e não tem
  inércia. Cabo "esticado" significa distância ≥ comprimento, e é a animação que garante isso.
- **Cobertor**: malha com subdivisão posta sobre o corpo e trocada por uma versão amassada.
  Não há simulação de pano.
- **Queda, plugue saltando e celular caindo**: keyframes à mão, sem rigid body.
- **Tremor de câmera**: ruído procedural nas curvas de animação, reproduzível pela semente.
- **Personagem**: braços com IK de 2 ossos. Tronco, pescoço e pernas são rotações simples,
  sem coluna flexível nem deformação de pele, e os dedos têm poses fixas. Poses extremas
  (de cabeça para baixo) precisam ser ajustadas plano a plano na folha de teste.
- **Telemetria das legendas**: caixa envolvente 2D dos objetos (rosto ≈ crânio). Ela é
  conservadora e não detecta oclusão.

**Voz**
- Kokoro pm_santa, local. A pronúncia de algumas palavras em PT-BR precisa de ajuste por fonemas
  (no episódio 01: "contorcionista", "cento" e "caralho"). A entonação não é controlável além da
  pontuação e da velocidade.

## Regras desta frente

- Nenhum serviço de voz da Microsoft. Nenhum serviço pago. Nada de publicar ou enviar mensagens.
- Palavrões e intensidade do humor seguem o texto aprovado de cada episódio. Nenhuma risada
  artificial sem aprovação.
- Nada de benefício, preço ou disponibilidade do produto sem fonte (o validador bloqueia).
- `saida/` fica fora do Git: nenhum vídeo, quadro, `.blend`, WAV ou modelo vai para o repositório.
