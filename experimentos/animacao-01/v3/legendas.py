"""Gera legendas ASS palavra por palavra a partir de palavras.json.

- Blocos curtos (1 ou 2 linhas), centralizados na faixa inferior segura
  (base em 80% da altura, topo do bloco por volta de 69%), longe do rosto e
  acima da área coberta pela interface das plataformas verticais.
- Palavras em branco com contorno escuro; a palavra sendo falada fica amarela.
- Tempos = início/fim de cada palavra + atraso do áudio no vídeo.

Uso: python3 legendas.py [--atraso 0.35] [--fim 10.75] [--saida saida/legendas.ass]
"""
import argparse
import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--atraso", type=float, default=0.35)
ap.add_argument("--fim", type=float, default=None, help="fim do vídeo (s); padrão: atraso + narração + 0,75")
ap.add_argument("--saida", default=str(AQUI / "saida/legendas.ass"))
ap.add_argument("--largura", type=int, default=720)
args = ap.parse_args()

dados = json.loads((AQUI / "palavras.json").read_text())
P = dados["palavras"]
fim_video = args.fim or (args.atraso + dados["duracao"] + 0.75)

# Blocos: número de palavras por linha. Soma = total de palavras (32).
BLOCOS = [
    [2],        # Tudo tranquilo
    [3, 1],     # até que esse / arrombado
    [2],        # decidiu derrubar
    [4],        # a porra do copo.
    [1],        # Calma,
    [3, 1],     # ninguém entra em / pânico,
    [3, 2],     # o pano entra / em cena
    [2, 2],     # e salva / o roteiro,
    [3],        # já o chão
    [2, 1],     # é outra / história...
]
assert sum(sum(b) for b in BLOCOS) == len(P), (sum(sum(b) for b in BLOCOS), len(P))

ESCALA = args.largura / 720
H = round(args.largura * 16 / 9)
TAM = round(68 * ESCALA)
MARGEM_V = round(H * 0.20)          # base do bloco a 80% da altura
BRANCO, AMARELO = "&H00FFFFFF&", "&H0000E6FF&"   # BGR
GRACA = 0.12                         # a palavra fica amarela um pouquinho após terminar


def ts(t):
    t = max(0.0, t)
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def texto(linhas, ativa):
    partes = []
    for linha in linhas:
        ws = []
        for i, w in linha:
            cor = AMARELO if i == ativa else BRANCO
            ws.append(f"{{\\c{cor}}}{w['palavra']}")
        partes.append(" ".join(ws))
    return "\\N".join(partes)


eventos = []
k = 0
inicios_blocos = []
blocos_idx = []
for b in BLOCOS:
    linhas, idx = [], []
    for n in b:
        linhas.append([(k + j, P[k + j]) for j in range(n)])
        idx += [k + j for j in range(n)]
        k += n
    blocos_idx.append((linhas, idx))
    inicios_blocos.append(P[idx[0]]["inicio"] + args.atraso)

for nb, (linhas, idx) in enumerate(blocos_idx):
    t_ini = inicios_blocos[nb]
    t_fim = inicios_blocos[nb + 1] if nb + 1 < len(blocos_idx) else fim_video
    marcas = {t_ini, t_fim}
    for i in idx:
        a = P[i]["inicio"] + args.atraso
        e = P[i]["fim"] + args.atraso + GRACA
        marcas.update(x for x in (a, e) if t_ini <= x <= t_fim)
    marcas = sorted(marcas)
    for a, b in zip(marcas, marcas[1:]):
        if b - a < 0.005:
            continue
        meio = (a + b) / 2
        ativa = None
        for i in idx:   # a mais recente que começou e ainda não terminou (+ graça)
            if P[i]["inicio"] + args.atraso <= meio < P[i]["fim"] + args.atraso + GRACA:
                ativa = i
        eventos.append((a, b, texto(linhas, ativa)))

# junta eventos consecutivos idênticos
compactos = []
for ev in eventos:
    if compactos and compactos[-1][2] == ev[2] and abs(compactos[-1][1] - ev[0]) < 1e-3:
        compactos[-1] = (compactos[-1][0], ev[1], ev[2])
    else:
        compactos.append(ev)

cab = f"""[Script Info]
Title: Teste 01 v3 - o copo e a mesa
ScriptType: v4.00+
PlayResX: {args.largura}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Fala,Noto Sans Black,{TAM},&H00FFFFFF,&H00FFFFFF,&H00141414,&H96000000,0,0,0,0,100,100,1,0,1,{round(5 * ESCALA)},{round(3 * ESCALA)},2,{round(40 * ESCALA)},{round(40 * ESCALA)},{MARGEM_V},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
linhas_ev = [f"Dialogue: 0,{ts(a)},{ts(b)},Fala,,0,0,0,,{t}" for a, b, t in compactos]
Path(args.saida).parent.mkdir(parents=True, exist_ok=True)
Path(args.saida).write_text(cab + "\n".join(linhas_ev) + "\n", encoding="utf-8")
print(f"{args.saida}: {len(compactos)} eventos, {len(BLOCOS)} blocos, fim {fim_video:.2f}s")
