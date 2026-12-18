"""Modelo de cena do motor 2D papel (marco 107): roda como está, sem Claude.

Monta o cenário 2D (quarto, cozinha ou fachada), põe o boneco recortado, encaixa uma ação em cada fala do roteiro
(pacote.json ao lado) conforme o preset (preset.json ao lado), mostra o produto em close com ✓ e lupa, e corta a
câmera no ritmo do preset (camera.corte_s, padrão 1,3 s) com zoom lento dentro de cada plano. Referência visual: o
vídeo do piolho de passarinho (vetor chapado, traço fino, legenda no topo).

  blender -b --factory-startup --python cena.py -- --palavras <saida>/palavras.json --out <saida>/frames
"""
import json
import sys
from pathlib import Path

import bpy

AQUI = Path(__file__).resolve().parent
RAIZ_REPO = next(p for p in AQUI.parents if (p / "producao-audiovisual").is_dir())
sys.path.insert(0, str(RAIZ_REPO / "producao-audiovisual/blender"))
sys.path.insert(0, str(RAIZ_REPO / "producao-audiovisual/presets"))

import presets as presets_animacao  # noqa: E402

from estudio import base, render  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402
from estudio2d import acoes as A  # noqa: E402
from estudio2d import cenarios, medir  # noqa: E402
from estudio2d import graficos as G  # noqa: E402
from estudio2d import papel as P  # noqa: E402
from estudio2d.boneco import Boneco  # noqa: E402
from estudio2d.camera import Camera2D  # noqa: E402

args = render.argumentos("episódio 2D papel",
                         lambda ap: (ap.add_argument("--palavras", required=True),
                                     ap.add_argument("--atraso", type=float, default=0.35),
                                     ap.add_argument("--cauda", type=float, default=0.9)))
base.limpar()
PACOTE = json.loads((AQUI / "pacote.json").read_text(encoding="utf-8"))
PRESET = presets_animacao.completo(json.loads((AQUI / "preset.json").read_text(encoding="utf-8"))
                                  if (AQUI / "preset.json").exists() else {"motor": "2d_papel"})
FPS = (PACOTE.get("visual") or {}).get("fps", 24)
T = Tempo(args.palavras, atraso=args.atraso, cauda=args.cauda, fps=FPS)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, T.total
PALAVRAS = T.palavras


def instante(palavra, padrao):
    try:
        return T.W(palavra)
    except (KeyError, IndexError):
        return padrao


# =================================================================== cenário, boneco e produto
CEN_JSON = AQUI / "cenario.json"
nome_cen = PRESET["cenario"] or (json.loads(CEN_JSON.read_text())["nome"] if CEN_JSON.exists() else None) \
    or (PACOTE.get("roteiro") or {}).get("cenario")
CEN = cenarios.montar(nome_cen, PRESET["visual"]["paleta"])
b = Boneco(T, CEN["marca_x"], PRESET["personagem"])
produto_nome = ((PACOTE.get("produto") or {}).get("nome_generico") or "produto").split("—")[0].strip()
produto = G.produto_cartao("produto", produto_nome, PRESET["visual"]["paleta"]["primaria"],
                           PRESET["visual"]["paleta"]["destaque"], camada=1.5, pai=b.mao["d"])
produto.location.x, produto.location.z = 0.12, 0.16         # na mão direita, ao lado do ombro (longe do rosto)
P.chave(produto, "scale", 1, (0.0, 0.0, 0.0), interp="CONSTANT")
b.segurar("d", produto)
cam = Camera2D(T, PRESET["camera"]["zoom_lento"])

# =================================================================== ações nos beats
beats = (PACOTE.get("roteiro") or {}).get("beats", [])
fim_fala = T.fim - args.cauda
n = max(1, len(beats))
reacoes = [A.REACOES[r] for r in PRESET["gags"]["reacoes"] if r in A.REACOES] or [A.susto]
i_produtos = [i for i, bt in enumerate(beats) if bt.get("mostra_produto")] or [max(0, len(beats) - 2)]
livre = 0.2
mostras = []                 # (início, fim do close) de cada vez que o produto é mostrado
acoes_t = []                 # instantes das ações (os cortes vão para o plano médio, para ver o corpo)
mostrado = False
rosto = b.centro_rosto()
for i, beat in enumerate(beats):
    t = max(livre, instante(beat.get("ancora", ""), fim_fala * i / n))
    if t > fim_fala - 0.3:
        break
    if i in i_produtos:
        # mão sobe com o produto ao lado do rosto, pop do produto, ✓ e, se houver tempo, a lupa
        t0 = max(livre, t - 0.3)
        b.mao_em("d", t0, t0 + 0.3, (0.44, 0.42))
        b.rosto(t0 + 0.3, "aberto", "sorriso")
        if not mostrado:
            P.chave(produto, "scale", b.T.F(t0 + 0.15), (0.0, 0.0, 0.0), interp="CONSTANT")
            P.chave(produto, "scale", b.T.F(t0 + 0.3), (1.15, 1.15, 1.15))
            P.chave(produto, "scale", b.T.F(t0 + 0.42), (1.0, 1.0, 1.0))
        px, pz = rosto[0] + 0.56, rosto[1] - 0.12
        if PRESET["graficos"]["icones_certo_errado"]:
            G.icone(T, t + 0.5, (px + 0.2, pz + 0.32), "certo", 1.4)
        baixa = min(t + PRESET["produto"]["baixa_apos_s"] + 0.6, fim_fala)
        if PRESET["graficos"]["lupa"] and baixa - t > 2.4:
            G.lupa(T, t + 1.3, baixa - 0.2, (rosto[0] - 0.42, pz - 0.05), 0.28,
                   lambda g, r: G.produto_cartao("produto_lupa", produto_nome, PRESET["visual"]["paleta"]["primaria"],
                                                 PRESET["visual"]["paleta"]["destaque"], r * 0.9, r * 1.1, 1.0, g))
        b.mao_em("d", baixa, baixa + 0.35, (0.36, 0.1))     # baixa o produto (segue na mão, em pé)
        b.ocupado.append((t0, baixa + 0.35))
        mostras.append((t0, baixa + 0.35))
        mostrado = True
        livre = baixa + 0.45
    elif i == len(beats) - 1:
        acoes_t.append(t)
        livre = A.FINAIS.get(PRESET["final"], A.olhar_camera)(b, t) + 0.1
    else:
        acoes_t.append(t)
        r = reacoes[i % len(reacoes)]
        if mostrado and r in (A.facepalm, A.cocar):     # mão direita ocupada com o produto: usa a esquerda
            r = (lambda b_, t_, f=r: f(b_, t_, lado="e"))
        livre = r(b, t) + 0.1

b.falar(PALAVRAS, args.atraso)
b.piscar()
b.respirar()

# =================================================================== cortes (ritmo do preset)
corte = PRESET["camera"]["corte_s"]
inicios = sorted({round(w["inicio"] + args.atraso, 3) for w in PALAVRAS})


def perto_de_palavra(t):
    """O corte cai no começo da palavra mais próxima (até 0,35 s), como na referência."""
    melhor = min(inicios, key=lambda x: abs(x - t), default=t)
    return melhor if abs(melhor - t) <= 0.35 else t


cortes = [0.0]
t = corte
while t < T.fim - 0.6:
    c = perto_de_palavra(t)
    if c - cortes[-1] >= 0.75:
        cortes.append(c)
    t = cortes[-1] + corte
for a, _ in mostras:                       # o close do produto começa um pouco antes da mão subir
    cortes.append(max(0.0, a - 0.05))
for a in acoes_t:
    cortes.append(max(0.0, a - 0.05))
cortes = sorted(set(round(c, 3) for c in cortes))
cortes = [c for k, c in enumerate(cortes) if k == 0 or c - cortes[k - 1] >= 0.5]

pontos = list(CEN["pontos"].items())
seq = ["medio", "close", "detalhe", "medio", "close", "geral"]
k_det, ultimo_det = 0, -10.0
for k, c in enumerate(cortes):
    fim = cortes[k + 1] if k + 1 < len(cortes) else T.fim
    em_mostra = any(a - 0.1 <= c < m for a, m in mostras) or any(c <= a < fim for a, _ in mostras)
    em_acao = any(c - 0.1 <= a < fim for a in acoes_t)
    deriva = (0.04 * (1 if k % 2 else -1), 0.0)
    if k == 0:
        cam.plano(c, (CEN["marca_x"] + 0.55, 1.15), 2.7, 0.5)
    elif em_mostra:
        cam.plano(c, (rosto[0] + 0.22, rosto[1] - 0.1), 1.4, 0.55, deriva=(0.0, 0.01))
    elif em_acao:
        cam.plano(c, (rosto[0], rosto[1] - 0.25), 1.75, 0.5, deriva=deriva)
    else:
        tipo = seq[k % len(seq)]
        if tipo == "detalhe" and pontos and fim - c <= 1.8 and c - ultimo_det > 4.0:
            nome_p, (x, z, larg) = pontos[k_det % len(pontos)]
            k_det += 1
            ultimo_det = c
            cam.plano(c, (x, z), larg, 0.55, deriva=deriva)
        elif tipo == "close":
            cam.plano(c, (rosto[0], rosto[1]), 1.15, 0.55, deriva=deriva)
        elif tipo == "geral":
            cam.plano(c, (CEN["marca_x"] + 0.7, 1.2), 2.9, 0.5, deriva=deriva)
        else:
            cam.plano(c, (rosto[0] + 0.1, rosto[1] - 0.3), 1.8, 0.48, deriva=deriva)
cam.finalizar()

# =================================================================== render
sc.frame_set(1)
P.configurar(args, T.total, CEN["fundo"], FPS)
if args.telemetria:
    malhas = lambda raiz: [o for o in P.objetos_de(raiz) if o.type == "MESH"]  # noqa: E731
    medir.exportar(args.telemetria, {"rosto": [b.cabeca], "produto": malhas(produto)}, T.total)
render.executar(args, T.total)
