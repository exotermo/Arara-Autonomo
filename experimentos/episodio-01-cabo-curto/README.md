# Episódio 01: "Cabo curto" (teste da esteira audiovisual)

Primeiro episódio feito de ponta a ponta com `producao-audiovisual/`. É um vídeo vertical de
720×1280 e 15,67 s (v2), no estilo da v3, com palavrão bipado só no miolo, áudio estourado na
queda e câmera tremida. A v2 traz o rig completo (dedos, punhos, coluna e joelhos), a queda com
física (ragdoll), +1 s de pausa nas duas reticências e o cenário montado pelo acervo. **Não foi publicado.** O texto da narração ainda depende de aprovação (ver `roteiro.md`).

## Arquivos

| Arquivo | Papel |
|---|---|
| `pacote.json` | Entrada da esteira (contrato v0.2, versão 2): texto, voz, pronúncia, pausas, censura com bipe parcial, efeitos, produto, visual |
| `cenario.json` | Quarto montado com o acervo (`blender/acervo`): cômodo, cama, criado-mudo, abajur, livros, vaso, tapete, meias e quadro |
| `roteiro.md` | Narração, planos e beats, para revisão e aprovação |
| `cena.py` | Cena Blender montada com `producao-audiovisual/blender/estudio`: personagem com rig completo, gestos, ragdoll na queda, celular, cabos e planos |
| `recursos.json` | Inventário de recursos e licenças, conferido pela verificação |
| `narracao.txt` | Texto da narração (o mesmo do pacote) |
| `saida/` (fora do Git) | MP4, `.blend`, WAVs, legendas, telemetria, `conferencia.png`, `relatorio.json`, `resultado.json` e projeto FilmCraft |

## Como gerar

```bash
python3 producao-audiovisual/esteira/executar.py experimentos/episodio-01-cabo-curto/pacote.json --teste   # cerca de 35 s
python3 producao-audiovisual/esteira/executar.py experimentos/episodio-01-cabo-curto/pacote.json           # cerca de 11 min
```

## Resultado da execução de 2026-12-10 (v2)

`resultado.json` terminou com status `concluido`, e `relatorio.json` aprovou todos os itens:

| Item | Medido |
|---|---|
| Vídeo | H.264 High, 720×1280, 24 fps, 376 quadros, 15,67 s, decodificação sem erro |
| Áudio | AAC 48 kHz estéreo, −16,4 LUFS, pico verdadeiro −1,3 dBTP |
| Fala | 14,42 s com as duas pausas de 1 s ("contorcionista..." e o segundo "cama..."); a 1ª palavra entra em 0,40 s e a última termina em 14,77 s |
| Censura | Bipe **parcial** de 8,41 a 8,51 s, só no miolo de "caralho", e somado depois do estouro (1 kHz limpo); o estouro vai de 7,65 a 8,33 s; legenda `c#r@lh%!` |
| Efeitos | "ploc" em 3,18, "whoosh" em 7,30, impacto em 8,00 e "bonk" em 14,40 s |
| Legendas | 12 blocos na faixa segura, sem cobrir rosto nem produto (telemetria) |
| FilmCraft | `episodio-01-cabo-curto_filmcraft.mp4` + `.fcproj` com **destaque amarelo palavra a palavra** (45 clipes de texto na V2) |
| Tempo | Render de 594 s (1,58 s/quadro), montagem de 16 s, verificação de 22 s |

Ajustes até a aprovação automática:
- o 1º render reprovou porque a caixa do rosto encostava na legenda no plano pendurado; o
  enquadramento foi aberto;
- o 2º reprovou porque o AAC levou o pico a −0,8 dBTP; o alvo do limitador passou para −2 dBTP.

## O que falta conferir (humano)

Faltam a pronúncia e o timing cômico, a intensidade do bipe e do estouro, e a leitura no
celular (ver `producao-audiovisual/CHECKLIST.md`).

## Limitações visíveis

- **Pose de cabeça para baixo:** agora a coluna dobra e as pernas pedalam, mas a pose ainda parte de rotações de quadril e pescoço.
- **Queda:** física de verdade (ragdoll Bullet) entre "cai" e o corte para o produto. Ele cai de cara no vão entre a cama e a parede, e a nuca fica para a câmera no fim.
- **Cabo:** segue uma flecha calculada e só respeita o chão. Em alguns quadros ele passa rente ao corpo ou ao colchão sem colidir.
- **Mão no close da tela (0–1,2 s):** os dedos agora dobram por falange, mas a pegada ainda é genérica.
- **Cobertor:** é trocado de forma (liso ou amassado), não simulado.
