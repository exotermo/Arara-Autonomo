# Episódio 01: "Cabo curto" (teste da esteira audiovisual)

Primeiro episódio feito de ponta a ponta com `producao-audiovisual/`. É um vídeo vertical de
720×1280 e 13,67 s, no estilo da v3, com palavrão bipado, áudio estourado na queda e câmera
tremida. **Não foi publicado.** O texto da narração ainda depende de aprovação (ver `roteiro.md`).

## Arquivos

| Arquivo | Papel |
|---|---|
| `pacote.json` | Entrada da esteira (contrato v0.1): texto, voz, pronúncia, censura, efeitos, produto, visual |
| `roteiro.md` | Narração, planos e beats, para revisão e aprovação |
| `cena.py` | Cena Blender montada com `producao-audiovisual/blender/estudio` (quarto, celular, cabos, planos) |
| `recursos.json` | Inventário de recursos e licenças, conferido pela verificação |
| `narracao.txt` | Texto da narração (o mesmo do pacote) |
| `saida/` (fora do Git) | MP4, `.blend`, WAVs, legendas, telemetria, `conferencia.png`, `relatorio.json`, `resultado.json` e projeto FilmCraft |

## Como gerar

```bash
python3 producao-audiovisual/esteira/executar.py experimentos/episodio-01-cabo-curto/pacote.json --teste   # cerca de 35 s
python3 producao-audiovisual/esteira/executar.py experimentos/episodio-01-cabo-curto/pacote.json           # cerca de 10 min
```

## Resultado da execução de 2026-12-09

`resultado.json` terminou com status `concluido`, e `relatorio.json` aprovou todos os itens:

| Item | Medido |
|---|---|
| Vídeo | H.264 High, yuv420p, 720×1280, 24 fps, 328 quadros, decodificação sem erro, `+faststart` |
| Áudio | AAC 48 kHz estéreo, −16,0 LUFS, pico verdadeiro −5,6 dBTP |
| Duração | 13,67 s; a última palavra termina em 12,77 s (0,9 s de folga) |
| Sincronia | O som começa em 0,40 s, e a 1ª palavra estava prevista para 0,40 s |
| Legendas | 12 blocos dentro da faixa segura, sem cobrir rosto nem produto (telemetria); `c#r@lh%!` mascarado |
| Censura e efeitos | Bipe de 7,28 a 7,72 s; estouro de 6,65 a 7,83 s; "ploc" em 3,18, "whoosh" em 6,30, impacto em 7,00 e "bonk" em 12,40 s |
| Direitos | Nenhuma mídia externa; tudo procedural ou sintetizado, exceto a voz (Kokoro) e a fonte (Noto, OFL) |
| Tempo | Render de 519 s (1,56 s/quadro, EEVEE na RX 580), montagem de 12 s, verificação de 20 s |

Também saiu uma versão montada pelo FilmCraft (`saida/episodio-01-cabo-curto_filmcraft.mp4`,
com legenda em bloco e sem destaque amarelo), junto com o projeto editável `saida/episodio-01-cabo-curto.fcproj`.
Os quadros PNG foram apagados depois da montagem.

## O que falta conferir (humano)

Faltam a pronúncia e o timing cômico, a intensidade do bipe e do estouro, e a leitura no
celular (ver `producao-audiovisual/CHECKLIST.md`).

## Limitações visíveis

- **Pose de cabeça para baixo:** foi resolvida com rotações rígidas de quadril e pescoço. O tronco não dobra, e a silhueta fica "em blocos".
- **Queda:** feita com keyframes, sem física. O impacto é vendido pelo tremor, pelo som e pelo squash.
- **Cabo:** segue uma flecha calculada e só respeita o chão. Em alguns quadros ele passa rente ao corpo ou ao colchão sem colidir.
- **Mão no close da tela (0–1,2 s):** a pose dos dedos não é natural.
- **Cobertor:** é trocado de forma (liso ou amassado), não simulado.
