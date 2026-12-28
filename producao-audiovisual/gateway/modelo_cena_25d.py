"""Modelo de cena do motor 2.5D (marco 122): roda como está, sem Claude.

2.5D = o ator desenhado em camadas recortadas (cada uma com a sua profundidade) DENTRO de um cenário 3D de verdade: o cômodo do acervo
(quarto, cozinha, escritório...) com luz, móveis e câmera em perspectiva com foco. O ator fica de pé no chão do cenário, fala (boca pela
energia do áudio), pisca, respira e gesticula; o produto aparece com ✓; a câmera corta no ritmo do preset e deriva um pouco em cada plano,
o que mostra a profundidade (o fundo desliza mais que o ator). Até 6 atores.

  blender -b --factory-startup --python cena.py -- --palavras <saida>/palavras.json --out <saida>/frames

pacote.json: {"elenco": {"atores": [{"quem": "obelisco", "pasta": "atores/obelisco", "altura_m": 1.75}]}, "roteiro": {"beats": [...]}, ...}
cenario.json: o preset de cenário 3D do acervo (producao-audiovisual/blender/acervo/cenarios/<nome>.json).
`pasta` (relativa a este arquivo) tem ator25d.json e camada-*.png.
"""
import copy
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

AQUI = Path(__file__).resolve().parent
RAIZ_REPO = next(p for p in AQUI.parents if (p / "producao-audiovisual").is_dir())
sys.path.insert(0, str(RAIZ_REPO / "producao-audiovisual/blender"))
sys.path.insert(0, str(RAIZ_REPO / "producao-audiovisual/presets"))

import presets as presets_animacao  # noqa: E402

from acervo import montar_cenario  # noqa: E402
from estudio import base, render, telemetria  # noqa: E402
from estudio.camera import Camera  # noqa: E402
from estudio.protagonista import Protagonista  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402
from estudio2d import graficos as G  # noqa: E402
from estudio2d import papel as P  # noqa: E402
from estudio25d.ator import ALTURA_PADRAO_M, Ator25D, emissivo, material_3d  # noqa: E402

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
SPEC = json.loads((AQUI / "cenario.json").read_text(encoding="utf-8"))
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


# =================================================================== cenário 3D e atores
M = Protagonista.paleta(SPEC.get("figurino", "moletom"), SPEC.get("avental", False))
montar_cenario(SPEC, M)
if SPEC.get("luz"):
    from estudio import luzes
    luzes.PRESETS[SPEC["luz"]["preset"]](**SPEC["luz"].get("params", {}))
marca = SPEC["marcas"]["protagonista"]
elenco = (PACOTE.get("elenco") or {}).get("atores") or []
if not elenco:
    raise SystemExit("pacote sem elenco.atores: o motor 2.5D precisa de pelo menos um ator")
if len(elenco) > 6:
    raise SystemExit("o motor 2.5D aceita até 6 atores por cena")
n_at = len(elenco)
passo_x = 0.0 if n_at == 1 else min(0.9, 2.8 / (n_at - 1))
atores = []
for i, a in enumerate(elenco):
    x = marca["pos"][0] + (i - (n_at - 1) / 2) * passo_x
    y = marca["pos"][1] - (0.18 if i % 2 else 0.0)                 # os atores alternam de profundidade: não ficam numa fila reta
    atores.append(Ator25D(T, AQUI / a["pasta"], x, quem=a["quem"], altura_m=a.get("altura_m", ALTURA_PADRAO_M), nome=a["quem"],
                          y=y, material=material_3d))
heroi = atores[0]
rosto = heroi.centro_rosto()
escala = heroi.altura / ALTURA_PADRAO_M
Y0 = heroi.y_base
cam = Camera(T, lente=35, fstop=4.0)

# =================================================================== produto e gestos nos beats
produto_nome = ((PACOTE.get("produto") or {}).get("nome_generico") or "produto").split("—")[0].strip()
antes = set(bpy.data.objects)
produto = G.produto_cartao("produto", produto_nome, PRESET["visual"]["paleta"]["primaria"], PRESET["visual"]["paleta"]["destaque"],
                           largura=0.5 * escala, altura=0.62 * escala)
px, pz = rosto[0] + 0.85 * escala, 0.85 * escala     # ao lado do corpo, abaixo da boca; fica em quadro até o fim
produto.location = (px, Y0 - 0.30, pz)                # um pouco à frente do ator
emissivo(set(bpy.data.objects) - antes)
P.chave(produto, "scale", 1, (0.0, 0.0, 0.0), interp="CONSTANT")
beats = (PACOTE.get("roteiro") or {}).get("beats", [])
fim_fala = T.fim - args.cauda
n = max(1, len(beats))
i_produtos = [i for i, bt in enumerate(beats) if bt.get("mostra_produto")] or [max(0, len(beats) - 2)]
mostras = []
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
            antes = set(bpy.data.objects)
            ic = G.icone(T, t + 0.5, (px + 0.28 * escala, pz + 0.38 * escala), "certo", 1.4, camada=0.0)
            ic.location.y = Y0 - 0.32
            emissivo(set(bpy.data.objects) - antes)
        baixa = min(t + PRESET["produto"]["baixa_apos_s"] + 0.6, fim_fala)
        P.chave(produto, "scale", T.F(baixa), (1.0, 1.0, 1.0))
        P.chave(produto, "scale", T.F(baixa + 0.3), (0.8, 0.8, 0.8))      # menor, mas em quadro até o fim (regra do produto)
        mostras.append((t0, baixa + 0.2))
        ultimo_gesto[heroi.quem] = baixa
    elif beat.get("quem") in por_quem and t - ultimo_gesto[ator.quem] > 2.2:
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
LENTE = {"geral": 26, "medio": 35, "close": 50}


def enquadrar(fracao):
    """(altura visível em m, posição vertical do rosto no quadro) para a cabeça ocupar `fracao` da altura e ficar abaixo da faixa da
    legenda (no topo ela vai até 38% da altura): o topo da cabeça fica a pelo menos 42%."""
    return h_cab / fracao, min(0.7, 0.42 + fracao / 2 + 0.03)


ENQ = {"close": enquadrar(0.30), "medio": enquadrar(0.24), "geral": enquadrar(0.19)}
meio_x = sum(a.x for a in atores) / n_at
largura_atores = max(a.x for a in atores) - min(a.x for a in atores)


def plano(seg, tipo, centro_x, lado=0.0, extra_h=0.0, deriva=0.0, altura=None):
    """Câmera horizontal (sem inclinação: os planos do ator ficam de pé) que enquadra o rosto em `centro_x`. `lado`: ângulo, em
    fração da distância, da câmera para a direita/esquerda (mostra a profundidade). `extra_h`: altura visível a mais (mostrar o produto)."""
    h, v = ENQ[tipo]
    if tipo == "geral":
        h = max(h, (largura_atores + 2.4 * escala) * 16 / 9)       # todos os atores cabem
    h += extra_h
    lente = LENTE[tipo]
    dist = h / (2 * math.tan(math.atan(18.0 / lente)))
    alvo = Vector((centro_x, Y0, rosto[1] - (0.5 - v) * h))
    pos = Vector((alvo.x + lado * dist, Y0 - dist, alvo.z))
    foco = (centro_x, Y0, rosto[1])
    cam.plano(seg, {"posicao": tuple(pos), "alvo": tuple(alvo), "foco": foco, "lente": lente})
    if deriva:                                                     # desliza para o lado durante o plano: paralaxe real
        from estudio.base import loc
        fim = (cortes[cortes.index(seg) + 1] if seg in cortes and cortes.index(seg) + 1 < len(cortes) else T.fim)
        loc(cam.tremor_obj, T.F(seg), -deriva, 0, 0)
        loc(cam.tremor_obj, max(T.F(seg) + 1, T.F(fim) - 1), deriva, 0, 0)


seq = ["medio", "close", "geral", "medio", "close", "geral"]
for k, c in enumerate(cortes):
    fim = cortes[k + 1] if k + 1 < len(cortes) else T.fim
    em_mostra = any(a - 0.1 <= c < m for a, m in mostras) or any(c <= a < fim for a, _ in mostras)
    lado = 0.10 * (1 if k % 2 else -1)
    deriva = 0.10
    mostrado = bool(mostras) and c >= mostras[0][0] - 0.05
    dx = 0.42 * escala if mostrado else 0.0                        # depois de mostrado, enquadra rosto e produto juntos
    extra = 1.8 * dx
    if k == 0:
        plano(c, "geral", meio_x, 0.0, deriva=deriva)
    elif em_mostra:
        plano(c, "medio", rosto[0] + 0.45 * escala, lado, extra_h=1.0 * escala, deriva=deriva)
    else:
        tipo = seq[k % len(seq)]
        plano(c, tipo, (meio_x if tipo == "geral" else rosto[0]) + dx, lado, extra_h=extra, deriva=deriva)

# =================================================================== render
sc.frame_set(1)
render.configurar(args, T.total, FPS)
if args.telemetria:
    malhas = lambda raiz: [o for o in P.objetos_de(raiz) if o.type == "MESH"]  # noqa: E731
    telemetria.exportar(args.telemetria, {"rosto": [rosto_marca], "produto": malhas(produto)}, T.total)
render.executar(args, T.total)
