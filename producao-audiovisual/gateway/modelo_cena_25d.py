"""Modelo de cena do motor 2.5D (marco 121): roda como está, sem Claude.

Monta o cenário 2D (quarto, cozinha ou fachada), põe os atores 2.5D do pacote (`elenco.atores`: camadas recortadas com profundidade),
faz cada um falar nas suas falas (boca pela energia do áudio), piscar, respirar e gesticular, mostra o produto com ✓ e corta a câmera
no ritmo do preset, como o 2D papel.

  blender -b --factory-startup --python cena.py -- --palavras <saida>/palavras.json --out <saida>/frames

pacote.json: {"elenco": {"atores": [{"quem": "personagem", "pasta": "atores/obelisco", "altura_m": 1.75}]}, ...}
`pasta` (relativa a este arquivo) tem ator25d.json e camada-*.png.
"""
import copy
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
from estudio2d import cenarios, medir  # noqa: E402
from estudio2d import graficos as G  # noqa: E402
from estudio2d import papel as P  # noqa: E402
from estudio2d.camera import Camera2D  # noqa: E402
from estudio25d.ator import ALTURA_PADRAO_M, Ator25D  # noqa: E402

args = render.argumentos("episódio 2.5D",
                         lambda ap: (ap.add_argument("--palavras", required=True),
                                     ap.add_argument("--atraso", type=float, default=0.35),
                                     ap.add_argument("--cauda", type=float, default=0.9)))
base.limpar()
PACOTE = json.loads((AQUI / "pacote.json").read_text(encoding="utf-8"))
# O motor 25d_camadas ainda não está no schema de presets (só entra quando o gateway o produzir de ponta a ponta), então os padrões
# dele vivem aqui: mesmo ritmo e legenda do 2D papel, com zoom lento um pouco menor.
PADRAO_25D = {"camera": {"corte_s": 1.3, "zoom_lento": 0.04}, "graficos": {"lupa": True, "icones_certo_errado": True},
              "legendas": {"posicao": "topo", "palavras_por_bloco": 3, "caixa_palavra_chave": True}}
SPEC_PRESET = json.loads((AQUI / "preset.json").read_text(encoding="utf-8")) if (AQUI / "preset.json").exists() else {}
PRESET = presets_animacao.completo(presets_animacao._mesclar(copy.deepcopy(PADRAO_25D), SPEC_PRESET))
FPS = (PACOTE.get("visual") or {}).get("fps", 24)
T = Tempo(args.palavras, atraso=args.atraso, cauda=args.cauda, fps=FPS)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, T.total
PALAVRAS = T.palavras
WAV = Path(args.palavras).resolve().parent / "narracao.wav"


def instante(palavra, padrao):
    try:
        return T.W(palavra)
    except (KeyError, IndexError):
        return padrao


# =================================================================== cenário e atores
CEN_JSON = AQUI / "cenario.json"
nome_cen = PRESET["cenario"] or (json.loads(CEN_JSON.read_text())["nome"] if CEN_JSON.exists() else None) \
    or (PACOTE.get("roteiro") or {}).get("cenario")
CEN = cenarios.montar(nome_cen, PRESET["visual"]["paleta"])
elenco = (PACOTE.get("elenco") or {}).get("atores") or []
if not elenco:
    raise SystemExit("pacote sem elenco.atores: o motor 2.5D precisa de pelo menos um ator")
if len(elenco) > 6:
    raise SystemExit("o motor 2.5D aceita até 6 atores por cena")
n_at = len(elenco)
passo_x = 0.0 if n_at == 1 else min(1.0, 3.2 / (n_at - 1))
atores = []
for i, a in enumerate(elenco):
    x = CEN["marca_x"] + (i - (n_at - 1) / 2) * passo_x
    atores.append(Ator25D(T, AQUI / a["pasta"], x, quem=a["quem"], altura_m=a.get("altura_m", ALTURA_PADRAO_M), nome=a["quem"]))
heroi = atores[0]
rosto = heroi.centro_rosto()
escala = heroi.altura / ALTURA_PADRAO_M
cam = Camera2D(T, PRESET["camera"]["zoom_lento"])

# =================================================================== produto e gestos nos beats
produto_nome = ((PACOTE.get("produto") or {}).get("nome_generico") or "produto").split("—")[0].strip()
produto = G.produto_cartao("produto", produto_nome, PRESET["visual"]["paleta"]["primaria"], PRESET["visual"]["paleta"]["destaque"],
                           largura=0.5 * escala, altura=0.62 * escala, camada=45.0)
px, pz = rosto[0] + 0.85 * escala, 0.85 * escala     # ao lado do corpo, abaixo da boca; fica em quadro até o fim
produto.location.x, produto.location.z = px, pz
P.chave(produto, "scale", 1, (0.0, 0.0, 0.0), interp="CONSTANT")
beats = (PACOTE.get("roteiro") or {}).get("beats", [])
fim_fala = T.fim - args.cauda
n = max(1, len(beats))
i_produtos = [i for i, bt in enumerate(beats) if bt.get("mostra_produto")] or [max(0, len(beats) - 2)]
mostras, acoes_t = [], []
ultimo_gesto = {a.quem: -10.0 for a in atores}
por_quem = {a.quem: a for a in atores}
for i, beat in enumerate(beats):
    t = max(0.2, instante(beat.get("ancora", ""), fim_fala * i / n))
    if t > fim_fala - 0.3:
        break
    ator = por_quem.get(beat.get("quem")) or heroi
    if i in i_produtos:
        t0 = max(0.2, t - 0.2)
        heroi.gesto(t0, "braco_frente" if i % 2 == 0 else "braco_tras", graus=38)
        P.chave(produto, "scale", T.F(t0 + 0.1), (0.0, 0.0, 0.0), interp="CONSTANT")
        P.chave(produto, "scale", T.F(t0 + 0.3), (1.15, 1.15, 1.15))
        P.chave(produto, "scale", T.F(t0 + 0.42), (1.0, 1.0, 1.0))
        if PRESET["graficos"]["icones_certo_errado"]:
            G.icone(T, t + 0.5, (px + 0.28 * escala, pz + 0.38 * escala), "certo", 1.4)
        baixa = min(t + PRESET["produto"]["baixa_apos_s"] + 0.6, fim_fala)
        P.chave(produto, "scale", T.F(baixa), (1.0, 1.0, 1.0))
        P.chave(produto, "scale", T.F(baixa + 0.3), (0.8, 0.8, 0.8))      # menor, mas em quadro até o fim (regra do produto)
        mostras.append((t0, baixa + 0.2))
        ultimo_gesto[heroi.quem] = baixa
    elif beat.get("quem") in por_quem and t - ultimo_gesto[ator.quem] > 2.2:
        acoes_t.append(t)
        ator.gesto(t, "braco_tras" if i % 2 else "braco_frente", graus=26)
        ultimo_gesto[ator.quem] = t
for a in atores:
    a.falar(PALAVRAS, args.atraso, WAV)
    a.piscar(de=1.4 + 0.5 * atores.index(a))
    a.idle()
rosto_marca = heroi.marcador_rosto()

# =================================================================== cortes (ritmo do preset)
corte = PRESET["camera"]["corte_s"]
inicios = sorted({round(w["inicio"] + args.atraso, 3) for w in PALAVRAS})


def perto_de_palavra(t):
    melhor = min(inicios, key=lambda x: abs(x - t), default=t)
    return melhor if abs(melhor - t) <= 0.35 else t


cortes = [0.0]
t = corte
while t < T.fim - 0.6:
    c = perto_de_palavra(t)
    if c - cortes[-1] >= 0.75:
        cortes.append(c)
    t = cortes[-1] + corte
for a, _ in mostras:
    cortes.append(max(0.0, a - 0.05))
cortes = sorted(set(round(c, 3) for c in cortes))
cortes = [c for k, c in enumerate(cortes) if k == 0 or c - cortes[k - 1] >= 0.5]

caixa_cab = heroi.caixa_mundo("cabeca")
h_cab = caixa_cab[3] - caixa_cab[1]            # altura da cabeça (com cabelo e acessório) em metros


def enquadrar(fracao):
    """(largura visível, posição vertical do rosto) para a cabeça ocupar `fracao` da altura do quadro e ficar abaixo da faixa da
    legenda (que no topo vai até 38% da altura): o topo da cabeça fica a pelo menos 42%."""
    altura = h_cab / fracao
    return altura / (16 / 9), min(0.7, 0.42 + fracao / 2 + 0.03)


L_CLOSE, V_CLOSE = enquadrar(0.30)
L_MEDIO, V_MEDIO = enquadrar(0.24)
L_GERAL, V_GERAL = enquadrar(0.19)
meio_x = sum(a.x for a in atores) / n_at
L_GERAL = max(L_GERAL, (max(a.x for a in atores) - min(a.x for a in atores)) + 2.2 * escala)   # todos os atores cabem
seq = ["medio", "close", "geral", "medio", "close", "geral"]
pontos = list(CEN["pontos"].items())
k_det, ultimo_det = 0, -10.0
for k, c in enumerate(cortes):
    fim = cortes[k + 1] if k + 1 < len(cortes) else T.fim
    em_mostra = any(a - 0.1 <= c < m for a, m in mostras) or any(c <= a < fim for a, _ in mostras)
    deriva = (0.04 * (1 if k % 2 else -1), 0.0)
    dx = 0.4 * escala if mostras and c >= mostras[0][0] - 0.05 else 0.0     # depois de mostrado, enquadra rosto e produto juntos
    if k == 0:
        cam.plano(c, (meio_x, rosto[1]), L_GERAL, V_GERAL)
    elif em_mostra:
        cam.plano(c, (rosto[0] + 0.45 * escala, rosto[1]), max(L_MEDIO, 2.2 * escala), V_MEDIO, deriva=(0.0, 0.01))
    else:
        tipo = seq[k % len(seq)]
        if tipo == "geral" and pontos and fim - c <= 1.8 and c - ultimo_det > 4.0:
            _, (x, z, larg) = pontos[k_det % len(pontos)]
            k_det += 1
            ultimo_det = c
            cam.plano(c, (x, z), larg, 0.55, deriva=deriva)      # detalhe do cenário (b-roll)
        elif tipo == "close":
            cam.plano(c, (rosto[0] + dx, rosto[1]), L_CLOSE + 2 * dx, V_CLOSE, deriva=deriva)
        elif tipo == "geral":
            cam.plano(c, (meio_x + dx, rosto[1]), L_GERAL, V_GERAL, deriva=deriva)
        else:
            cam.plano(c, (rosto[0] + dx, rosto[1]), L_MEDIO + 2 * dx, V_MEDIO, deriva=deriva)
cam.finalizar()

# =================================================================== render
sc.frame_set(1)
P.configurar(args, T.total, CEN["fundo"], FPS)
if args.telemetria:
    malhas = lambda raiz: [o for o in P.objetos_de(raiz) if o.type == "MESH"]  # noqa: E731
    medir.exportar(args.telemetria, {"rosto": [rosto_marca], "produto": malhas(produto)}, T.total)
render.executar(args, T.total)
