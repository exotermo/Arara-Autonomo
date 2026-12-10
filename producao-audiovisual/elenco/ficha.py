"""Ficha do protagonista: vistas, expressões, gestos, braço (cotovelo/punho) e figurinos.

  BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh) blender -b --factory-startup \\
    --python producao-audiovisual/elenco/ficha.py -- [--so vistas,expressoes,gestos,braco,figurinos] [--lado 360]

Gera em producao-audiovisual/elenco/ (fora do Git, regeneráveis):
  ficha_vistas.png  ficha_expressoes.png  ficha_gestos.png  ficha_braco.png  figurinos.png
"""
import argparse
import math
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "blender"))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from estudio import base, folha, render  # noqa: E402
from estudio.camera import Camera  # noqa: E402
from estudio.luzes import luz, mundo  # noqa: E402
from estudio.materiais import principled  # noqa: E402
from estudio.protagonista import Protagonista  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--so", default="vistas,expressoes,gestos,braco,figurinos")
ap.add_argument("--lado", type=int, default=360, help="largura de cada quadro")
ap.add_argument("--samples", type=int, default=24)
ap.add_argument("--saida", default=str(AQUI))
args = ap.parse_args(argv)
SAIDA = Path(args.saida)
TMP = Path(tempfile.mkdtemp(prefix="ficha_"))
SO = set(args.so.split(","))

EXPRESSOES = [("neutra", None, (0.0, 0), -62.0, 1.0), ("sorriso", "sorriso", (0.02, 6), -62.0, 1.0),
              ("O (susto)", "O", (0.035, -12), -88.0, 1.2), ("grito", "grito", (0.04, -14), -88.0, 1.25),
              ("malícia", "malicia", (0.01, 8), -50.0, 1.0), ("ops", "ops", (0.015, -16), -40.0, 1.0),
              ("bocejo", "bocejo", (0.02, 0), -12.0, 1.0), ("dor", "dor", (0.03, -14), -55.0, 1.0)]
GESTOS = ["aberta", "relaxada", "punho", "agarrar", "segurar_celular", "apontar", "joia", "garra", "espalhada"]
FIGURINOS = [("moletom", False), ("pijama", False), ("camiseta_bermuda", False), ("social", False),
             ("camiseta_bermuda", True)]


def cena(figurino="moletom", avental=False, quadrado=False, segundos=1.0):
    base.limpar()
    T = Tempo.fixo(segundos)
    M = Protagonista.paleta(figurino, avental)
    p = Protagonista(M, T, figurino=figurino, avental=avental)
    parado(p, 0)
    chao = principled("estudio_chao", (0.82, 0.8, 0.78), 0.7)
    base.prim("plane", "chao", chao, (0, 0, 0), (8, 8, 1))
    base.prim("plane", "fundo", principled("estudio_fundo", (0.86, 0.88, 0.92), 0.9), (0, 3, 0), (8, 8, 1),
              rotation=(90, 0, 0))
    mundo((0.85, 0.88, 0.95), 0.6)
    luz("chave", "AREA", 300, (1.0, 0.93, 0.85), (-1.8, -2.4, 2.8), (0, 0, 1.0), 2.0)
    luz("preench", "AREA", 120, (0.8, 0.88, 1.0), (2.2, -1.8, 1.6), (0, 0, 1.0), 2.5)
    luz("contra", "AREA", 160, (1.0, 0.9, 0.75), (0.6, 1.6, 2.6), (0, 0, 1.3), 1.5)
    ns = argparse.Namespace(res=args.lado, formato="PNG", samples=args.samples, view="AgX", look="AgX - Punchy",
                            exposure=0.0)
    sc = render.configurar(ns, T.total)
    if quadrado:
        sc.render.resolution_y = args.lado
    return p, T


def parado(p, seg):
    """Pose neutra de pé (a mesma da biblioteca de animação)."""
    for lado, s in (("e", -1), ("d", 1)):
        p.alvo(lado, seg, 0.27 * s, -0.02, 0.74)
        p.polo(lado, seg, 0.4 * s, 0.45, 0.05)
        p.gesto(lado, seg, "relaxada")
        p.punho(lado, seg, 0, 0)
    p.expressao(seg, "sorriso", (0.015, 4), p.ABERTO, 1.0, peso=0.6)


def fotografar(nome, quadros):
    sc = bpy.context.scene
    saidas = []
    for k in quadros:
        sc.frame_set(k)
        sc.render.filepath = str(TMP / f"{nome}_{k:03d}.png")
        bpy.ops.render.render(write_still=True)
        saidas.append(sc.render.filepath)
    return saidas


resultado = {}

if "vistas" in SO:
    p, T = cena(segundos=0.5)
    cam = Camera(T, lente=40, fstop=8)
    cam.pose(0, (0, -3.6, 1.0), (0, 0, 0.86))
    angulos = [("frente", 0), ("3/4", -40), ("perfil", -90), ("costas", 180)]
    for k, (_, a) in enumerate(angulos):
        p.raiz_em(T.S(1 + k), rotacao=(0, 0, a))
    base.interpolacao(p.raiz, "CONSTANT")
    resultado["vistas"] = folha.folha(fotografar("vistas", range(1, 5)), [n for n, _ in angulos],
                                      SAIDA / "ficha_vistas.png", colunas=4)

if "expressoes" in SO:
    p, T = cena(quadrado=True)
    cam = Camera(T, lente=60, fstop=8)
    cam.pose(0, (0.18, -1.05, 1.5), (0, 0, 1.45))
    for k, (_, boca, sob, palp, olho) in enumerate(EXPRESSOES):
        p.expressao(T.S(1 + k), boca, sob, palp, olho)
        p.olhar(T.S(1 + k), 0, 0)
    for o in [*p.sobrancelhas, *p.palpebras, *p.olhos]:
        base.interpolacao(o, "CONSTANT")
    resultado["expressoes"] = folha.folha(fotografar("expr", range(1, len(EXPRESSOES) + 1)),
                                          [e[0] for e in EXPRESSOES], SAIDA / "ficha_expressoes.png", colunas=4)

if "gestos" in SO:
    p, T = cena(quadrado=True)
    cam = Camera(T, lente=55, fstop=8)
    cam.pose(0, (0.3, -1.15, 1.38), (0.3, -0.2, 1.33))
    for k, g in enumerate(GESTOS):
        s = T.S(1 + k)
        p.alvo("d", s, 0.34, -0.2, 1.3)        # mão erguida ao lado do rosto, dedos para cima
        p.polo("d", s, 0.55, 0.1, -0.35)
        p.mira("d", s, 1.0, (0.36, -0.24, 2.2))
        p.gesto("d", s, g)
    base.interpolacao(p.rig, "CONSTANT")
    resultado["gestos"] = folha.folha(fotografar("gesto", range(1, len(GESTOS) + 1)), GESTOS,
                                      SAIDA / "ficha_gestos.png", colunas=5)

if "braco" in SO:
    p, T = cena(quadrado=True)
    cam = Camera(T, lente=45, fstop=8)
    cam.pose(0, (1.25, -1.15, 1.15), (0.25, -0.12, 1.0))
    OMB = Vector((0.19, 0, 0.74 + 0.45))
    poses = [("cotovelo 0°", 0, 0), ("cotovelo 45°", 45, 0), ("cotovelo 90°", 90, 0), ("cotovelo 135°", 135, 0),
             ("punho +60°", 90, 60), ("punho -60°", 90, -60), ("punho +120° (limitado)", 90, 120),
             ("borracha 0,12", 90, 0)]
    for k, (_, b, w) in enumerate(poses):
        s = T.S(1 + k)
        cot = OMB + Vector((0.02, 0.02, -0.25))
        br = math.radians(b)
        p.alvo("d", s, *(cot + 0.24 * Vector((0, -math.sin(br), -math.cos(br)))))
        p.polo("d", s, 0.35, 0.5, -0.1)
        p.punho("d", s, w, 0)
        p.borracha("d", s, 0.12 if k == 7 else 0.0)
        p.gesto("d", s, "relaxada")
    base.interpolacao(p.rig, "CONSTANT")
    resultado["braco"] = folha.folha(fotografar("braco", range(1, len(poses) + 1)), [n for n, _, _ in poses],
                                     SAIDA / "ficha_braco.png", colunas=4)

if "figurinos" in SO:
    pngs, rotulos = [], []
    for k, (fig, av) in enumerate(FIGURINOS):
        p, T = cena(fig, av, segundos=0.2)
        p.raiz_em(0, rotacao=(0, 0, -22))
        cam = Camera(T, lente=40, fstop=8)
        cam.pose(0, (0, -3.5, 1.0), (0, 0, 0.86))
        pngs += fotografar(f"fig{k}", [1])
        rotulos.append(fig + (" + avental" if av else ""))
    resultado["figurinos"] = folha.folha(pngs, rotulos, SAIDA / "figurinos.png", colunas=5)

for k, v in resultado.items():
    print("FOLHA", k, v)
