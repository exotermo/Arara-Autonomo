# Teste 01 — roteiro técnico

Animação 3D procedural original, vertical 9:16, 8 s a 24 fps (192 quadros), sem texto, sem áudio, sem marca. Tudo é gerado por `cena.py` com primitivas do Blender; nenhum modelo, textura ou dependência externa.

## Arquivos

| Arquivo | Papel |
|---|---|
| `briefing-claude.md` | pedido original |
| `cena.py` | cena, animação e configurações de render (fonte única) |
| `render.sh` | renderiza, codifica o MP4 e roda as verificações |
| `saida/` (ignorado no Git) | `frames/`, `cena.blend`, `teste01-copo-mesa.mp4`, `prancha.png` |

## Como renderizar

```bash
cd experimentos/animacao-01
./render.sh          # 540×960; ./render.sh 720 para 720×1280
```

Variações diretas pelo script:

```bash
blender -b --factory-startup --python cena.py -- --out saida/teste --frames 1,60,120,192
blender -b --factory-startup --python cena.py -- --engine cycles --samples 24 --out saida/cycles
blender -b --factory-startup --python cena.py -- --light flat --outline --out saida/flat
```

## Estilo

- Motor Workbench (rápido em CPU): cores de `object.color`, luz de estúdio `paint.sl`, sombra suave (intensidade 0,35), sem especular.
- Paleta chapada: parede verde-água, piso areia, mesa laranja-madeira, camisa coral, calça azul-marinho, água azul, pano amarelo liso.
- Personagem original: corpo em ovo, cabeça esférica, olhos grandes, boca e sobrancelhas que mudam de forma; sem relação com os personagens da referência.
- Câmera única, frontal e um pouco elevada (lente 36 mm), com aproximação suave no pânico e abertura no final.

## Decupagem

| Tempo | Ação | Câmera |
|---|---|---|
| 0,0–1,5 s | Personagem atrás da mesa, balança, pisca e olha para o copo cheio | Plano geral |
| 1,5–2,2 s | O braço varre a mesa e derruba o copo, que quica e fica deitado | Leve aproximação |
| 1,8–3,3 s | Poça cresce na mesa em manchas escalonadas | — |
| 2,2–4,9 s | Susto (corpo estica, boca em "O") e pânico: quatro pulos com squash e stretch, braços agitados, cabeça tremendo, gotas de suor | Aproxima no rosto e na mesa |
| 3,0–4,4 s | A água escorre da borda num fio até o chão; a poça do chão cresce até 5,6 s | — |
| 4,9–5,5 s | Um pano liso cai do alto, achata e quica sobre a poça; o personagem congela e olha | Recentra na mesa |
| 5,5–7,0 s | O pano esfrega de um lado a outro; a poça da mesa some sob ele; o pano escurece (molhado) | — |
| 7,0–8,0 s | Alívio, depois "ops": o personagem olha para a poça no chão, que continua lá, e dá de ombros | Abre para mostrar o chão |

O final mostra uso realista e um limite: o pano resolve só onde passou. Não há promessa de eficácia, preço, marca nem link.

## Verificações realizadas (06/12/2026)

- Blender 5.2.4 LTS e FFmpeg 8.1.3 encontrados no sistema.
- `render.sh` concluído em cerca de 21 s numa CPU de 24 threads, sem GPU dedicada configurada.
- `ffprobe`: `h264`, perfil High, 540×960, `yuv420p`, 24/1 fps, 192 quadros lidos, duração 8,000 s, cerca de 1,8 MB.
- Inspeção visual de quadros-chave: copo tomba, poças sem z-fighting, fio visível fora da borda, pano invisível antes da queda, poça do chão permanece no final.
- `python3 -m py_compile cena.py` e `bash -n render.sh` sem erros.

## Limitações

- **Cor**: o Blender do Fedora não carrega o OCIO 2.5 que acompanha o pacote (biblioteca 2.4.2). Sem view transform, a imagem sai lavada; `cena.py` compensa saturando a paleta (`--sat 1.35`). Com um Blender oficial a mesma paleta pode ficar saturada demais: use `--sat 1.0`.
- **Codificador**: o FFmpeg instalado não tem `libx264`; o script usa `libopenh264` por taxa de bits (2,5 Mb/s). Se `libx264` existir, `render.sh` passa a usá-lo com CRF 20.
- A física é simulada por quadros-chave: poças são discos que crescem, o pano é uma caixa arredondada sem simulação de tecido e o copo não tem transparência real (Workbench).
- O braço que derruba o copo é legível, mas o contato é aproximado. O personagem é rígido, sem rig nem deformação de malha.
- O modo `--engine cycles` foi testado só em um quadro (16 amostras): funciona, mas a iluminação ficou clara demais e não foi ajustada.
- Áudio, legendas e texto ficaram para outra etapa, como pedido. As faixas superior e inferior do quadro estão livres para legendas.
