# Produção audiovisual: esteira reutilizável

Esta é a frente audiovisual do Arara Autônomo. Ela transforma um **pacote de episódio
aprovado** em um vídeo vertical revisável, sem publicar nada:

```
API (pacote aprovado) ──► worker/worker.py ──┐
                                              ▼
pacote.json ──► narração Kokoro (pm_santa) + pausas ──► trilha (bipe parcial, efeitos, estouro, −16 LUFS)
            ──► legendas palavra a palavra ──► quadros de teste ──► render Blender EEVEE (rig + ragdoll)
            ──► montagem (FFmpeg | FilmCraft com destaque) ──► verificação ──► resultado.json ──► API
```

O estilo visual é o da v3 aprovada (`experimentos/animacao-01/v3`, `PROMPT_MESTRE.md`):
3D cartoon colorido, personagem procedural e legendas brancas com a palavra falada em amarelo.
A v3 não foi alterada; a biblioteca é uma cópia refatorada dela.

## Estrutura

| Caminho | Papel |
|---|---|
| `esteira/executar.py` | Linha de comando: recebe um `pacote.json` e grava `resultado.json` (status, etapas, artefatos com SHA-256, metadados, erros) |
| `esteira/pacote.py` | Lê o pacote, aplica os padrões e valida as regras (voz, produto, links, formato) |
| `esteira/narracao.py` | Kokoro local: WAV e tempos de cada palavra **na mesma execução**, com mapa de pronúncia e pausas extras (roda no `.venv-kokoro`) |
| `esteira/pausas.py` | Silêncio de ênfase depois de uma palavra, sem ressintetizar; desloca os tempos seguintes |
| `esteira/caminhos.py` | Acha `modelos/` e `.venv-kokoro` (variável de ambiente → raiz → checkout principal, para worktrees) |
| `esteira/audio.py` | Trilha a 48 kHz: voz, bipe de censura **parcial** (só o miolo da palavra, limpo, somado depois do estouro), efeitos sintetizados, estouro proposital, loudness |
| `esteira/legendas.py` | ASS palavra a palavra com quebra automática equilibrada, máscara para palavrões, SRT e `eventos_destaque` (formato neutro) |
| `esteira/legendas_filmcraft.py` | Palavra falada em amarelo **dentro do FilmCraft**: gráficos de texto com `setCharStyle`, editáveis |
| `esteira/montagem.py` | `montar(backend)`: `ffmpeg` (padrão) ou `filmcraft` (CLI headless, também gera um `.fcproj` editável) |
| `esteira/verificar.py` | Verificações automáticas: grava `relatorio.json` e `conferencia.png` |
| `blender/estudio/` | Biblioteca Blender: `base`, `materiais`, `personagem` (+ `rig_corpo`: coluna, pernas com IK, punhos, falanges, braços de borracha, gestos), `ragdoll` (física Bullet na queda), `camera` (com tremor), `luzes`, `tempo`, `render`, `telemetria`, `liquido`, `cabo`, `objetos`, `cenario_sala` (v3) e `cenario_quarto` |
| `blender/estudio/protagonista.py` + `figurinos.py` | **Protagonista fixo da série** (identidade travada) e 5 figurinos: moletom, pijama, camiseta e bermuda, social e avental por cima. Ver `elenco/protagonista.md` |
| `blender/estudio/animacao/` | **Biblioteca de animação**: `base` (fala com visemas, piscadas, respiração, olhar, `vida`), `reacoes` (susto, facepalm, sei_la, comemorar, raiva, cochilar, olhar_camera, desmaiar), `locomocao` (andar com pés plantados, virar, sentar, levantar, deitar), `maos` (segurar, celular, pegar/soltar, apontar, mostrar produto), `poses.parado`; lógica pura em `logica.py` |
| `blender/estudio/estilo.py` + `BIBLIA.md` | Constantes e regras de estilo (timing, lentes, tremor, figurino por contexto) |
| `elenco/` | Ficha do protagonista (`protagonista.md`) e `ficha.py`, que gera as folhas de vistas, expressões, gestos, braço e figurinos (PNG fora do Git) |
| `blender/acervo/` | **Acervo de ativos** (62, procedurais, origem na base e frente para −Y): quarto e sala da v3, mais cozinha, home office, sala de estar, banheiro, garagem e parque (geladeira, fogão, pia, escrivaninha, cadeira giratória, sofá, TV, vaso sanitário, box, carro, bicicleta, árvore, banco de praça…). `construir(nome, M, pos)` e `montar_cenario(cenario.json)`; índice em `catalogo.json` |
| `blender/acervo/cenarios/*.json` + `preset.py` | **7 cenários prontos** (quarto, cozinha, escritorio, sala, banheiro, garagem, parque): cômodo, objetos, luz (`dia_interno`, `noite_interna`, `externo_sol`), figurino sugerido, marcas do protagonista e planos de câmera com nome (`geral`, `medio`, `close`…) lidos por `Camera(T, planos=...)` e `cam.plano(seg, nome)` |
| `worker/` | `worker.py`: consulta a API, reserva o pacote, roda a esteira e devolve o resultado; `arara-audiovisual.service` (não instalado) |
| `blender/ocio.sh` | Contorno da configuração de cor (AgX) para o Blender 5.2 do Fedora |
| `contrato/` | Contrato **proposto** com o Arara: `CONTRATO.md`, esquemas e exemplo |
| `ferramentas/filmcraft/` | Avaliação do ArtCraft e do FilmCraft, mais a instalação e a remoção (no nível do usuário) |
| `testes/` | `test_esteira.py`, `test_worker.py`, `test_elenco.py` e `test_animacao.py` (unitários), `demo_acoes.py` (folha com as ações), `api_falsa.py` (endpoints propostos), `regressao_v3.py` (biblioteca × v3) e `demo_rig.py` (poses do rig) |
| `ferramentas/git/` | `commit_marco.sh` + `plano-marco.txt`: commits assinados por área e tag de marco, com barreira contra mídia, modelos e arquivos grandes; sem push |
| `CHECKLIST.md` | Checklist de qualidade, com itens automáticos e humanos |
| `TERMOS.md` | Licenças e termos de uso dos componentes; pendências de plataforma |
| `CONTEXTO_CODEX.md` | Resumo para o Codex: contrato v0.2, endpoints que a API precisa ter e divisão de trabalho |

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
2. Escrever o `pacote.json` com o texto aprovado (pausas de ênfase em `narracao.pausas`).
3. Partir de um cenário pronto: `objs, spec = acervo.preset.montar("cozinha", M)` (ou copiar
   `blender/acervo/cenarios/cozinha.json` para o `cenario.json` do episódio e ajustar). Os planos
   do preset garantem o mesmo enquadramento do cômodo em todos os episódios. Para ver o que existe, ler
   `blender/acervo/catalogo.json`: nomes, dimensões, âncoras (`"sobre": "criado.tampo"`) e
   parâmetros. Objeto novo vira ativo com `@ativo(...)` e entra no catálogo.
4. Montar o `cena.py` com a biblioteca. Os tempos vêm de `T.W("palavra")`, e os planos usam
   `cam.corte`, `cam.pose` e `cam.tremor`. O personagem usa `p.gesto`, `p.punho`, `p.coluna`,
   `p.perna`, `p.borracha` e `p.atraso_secundario`, e a queda usa `ragdoll.Ragdoll(p, ini, fim, empurrao=...)`.
5. Iterar com `--teste` até a folha ficar boa.

Acervo:

```bash
blender -b --factory-startup --python producao-audiovisual/blender/acervo/catalogo.py              # catalogo.json + catalogo.png (~10 s)
blender -b --factory-startup --python producao-audiovisual/blender/acervo/catalogo.py -- --blend ~/acervo.blend   # Asset Browser
blender -b --factory-startup --python experimentos/vitrine/cenarios.py -- --res 432 --samples 12 --planos geral,medio  # um quadro por cenário
```

## O que foi testado

| Teste | Resultado |
|---|---|
| Regressão da biblioteca: sala e personagem da v3, quadro 12 | Praticamente idêntico ao quadro 0012 da v3 (o copo ficou de fora de propósito); 8,7 s/quadro a 540 px |
| Regressão da narração com o texto da v3 | Tempos iguais aos de `v3/palavras.json` (diferença máxima de 0,0 s) |
| Narração do episódio 01, ressintetizada pela esteira | Tempos idênticos à execução anterior (diferença de 0,0 s) |
| Trilha do episódio 01 v2 | −16,4 LUFS, pico −1,3 dBTP no MP4; bipe parcial de 8,41 a 8,51 s, com 1 kHz limpo (harmônicos < −80 dB); pausas de 1 s |
| Testes unitários | 25 ok: legendas, `eventos_destaque`, destaque no FilmCraft, pausas, bipe parcial e limpo, regras do pacote v0.2, catálogo do acervo e `cenario.json`, worker com API falsa (fluxo, 409, falha, cena fora do repositório, heartbeat, reenvio idempotente) |
| Acervo | Quarto montado pelo acervo × quarto antigo: SSIM ≥ 0,9988 em 4 quadros; sala da v3 pelo acervo: SSIM 1,000 |
| Cenários (marco 035) | 7 presets validados por teste (ativos, âncoras, luz, planos, marcas, figurino); folhas `geral` e `medio` com o protagonista em pose conferidas (escala, sem objetos atravessando); regressão da v3 idêntica (SSIM 1,000) |
| Worker de ponta a ponta | `worker.py --uma-vez -- --teste` contra a API falsa com o pacote real: reserva, esteira (`parcial`) e resultado entregue |
| FilmCraft (CLI headless) | Timeline, exportação H.264/AAC e **destaque amarelo palavra a palavra** com gráficos de texto (ver `ferramentas/filmcraft/AVALIACAO.md`) |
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
- **Queda do personagem: física de verdade** (Bullet, `ragdoll.py`): 11 cápsulas ligadas por
  juntas com limites angulares e colisores de chão, cama e parede, com cache assado antes do
  render (determinístico). O corpo segue a animação até soltar e volta aos keyframes depois.
  Cuidados aprendidos:
  - proxy precisa de malha **fechada** com a origem no centro de massa;
  - colisor caixa centrado na origem do objeto;
  - nenhum proxy pode começar dentro do piso (o `Ragdoll` sobe o corpo sozinho).
  Plugue saltando e celular caindo continuam em keyframes.
- **Tremor de câmera**: ruído procedural nas curvas de animação, reproduzível pela semente.
- **Personagem** (`rig="completo"`, padrão; `"classico"` mantém a v3):
  - coluna de 3 ossos e pernas com IK e joelho;
  - punho, 3 falanges por dedo (2 no polegar) e braços de borracha (B-bones);
  - **cotovelo articulado** (marco 033): até o marco 030 a cadeia do braço era reta, então o IK
    só apontava o braço e a curva vinha dos B-bones ("boneco de posto"). Agora o braço tem
    pré-dobra de 2 cm, `pole_angle` de 180° (o cotovelo aponta para o polo), transição de pesos
    de 2,5 cm com volume preservado, saliência no cotovelo, pulso de pele e punho limitado
    (±75°/±30°/±25°). `borracha()` só curva quando é chamada;
  - pesos por geometria, não pintados à mão.
  - Poses de cabeça para baixo ainda pedem ajuste plano a plano.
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
