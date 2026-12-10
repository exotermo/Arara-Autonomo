"""Demonstração visual das ações da biblioteca (uma por quadro de pico) -> folha de contato.

  BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh) blender -b --factory-startup \\
    --python producao-audiovisual/testes/demo_acoes.py -- [--saida /tmp/acoes.png] [--lado 300]
"""
import argparse
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "blender"))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from estudio import base, folha, render  # noqa: E402
from estudio.animacao import base as vida  # noqa: E402
from estudio.animacao import locomocao as L  # noqa: E402
from estudio.animacao import maos as H  # noqa: E402
from estudio.animacao import reacoes as R  # noqa: E402
from estudio.animacao.poses import parado  # noqa: E402
from estudio.camera import Camera  # noqa: E402
from estudio.luzes import luz, mundo  # noqa: E402
from estudio.materiais import principled  # noqa: E402
from estudio.protagonista import Protagonista  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--saida", default=str(Path(tempfile.gettempdir()) / "acoes.png"))
ap.add_argument("--lado", type=int, default=300)
ap.add_argument("--samples", type=int, default=12)
args = ap.parse_args(argv)

base.limpar()
T = Tempo.fixo(24.0)
M = Protagonista.paleta("camiseta_bermuda")
p = Protagonista(M, T, figurino="camiseta_bermuda")
p.raiz.rotation_mode = "XYZ"
base.prim("plane", "chao", principled("chao", (0.8, 0.78, 0.75), 0.7), (0, 0, 0), (8, 8, 1))
base.prim("plane", "fundo", principled("fundo", (0.85, 0.88, 0.92), 0.9), (0, 3, 0), (8, 8, 1), rotation=(90, 0, 0))
banco = base.caixa("banco", principled("banco", (0.5, 0.3, 0.15), 0.5), 1.3, 1.8, 0.0, 0.45, 0.0, 0.45, chanfro=0.01)
cama = base.caixa("cama", principled("colchao", (0.9, 0.9, 0.95), 0.8), -1.9, -1.0, -0.2, 1.9, 0.0, 0.5, chanfro=0.03)
caixa_p = base.prim("cube", "produto", principled("produto", (0.1, 0.5, 0.9), 0.4), (0.4, -0.3, 0.05),
                    (0.06, 0.03, 0.09))
mundo((0.85, 0.88, 0.95), 0.6)
luz("chave", "AREA", 300, (1.0, 0.93, 0.85), (-1.8, -2.4, 2.8), (0, 0, 1.0), 2.0)
luz("preench", "AREA", 120, (0.8, 0.88, 1.0), (2.2, -1.8, 1.6), (0, 0, 1.0), 2.5)
CAM = Vector((0.0, -3.2, 1.2))

picos = []
p.raiz.keyframe_insert("location", frame=1)
p.raiz.keyframe_insert("rotation_euler", frame=1)
caixa_p.keyframe_insert("location", frame=1)
parado(p, 0)
p.expressao(0, "sorriso", (0.015, 4), p.ABERTO, 1.0, peso=0.5)
t = 0.6
picos.append(("susto", t))
t = R.susto(p, t) + 0.3
picos.append(("comemorar", t))
t = R.comemorar(p, t) + 0.3
picos.append(("raiva", t + 0.4))
t = R.raiva(p, t, duracao=0.8) + 0.3
picos.append(("facepalm", t + 0.2))
t = R.facepalm(p, t) + 0.3
picos.append(("sei_la", t + 0.15))
t = R.sei_la(p, t) + 0.3
picos.append(("olhar_camera", t + 0.3))
t = R.olhar_camera(p, t, CAM) + 0.3
picos.append(("apontar_para", t + 0.1))
H.apontar_para(p, "d", t, (1.6, -0.5, 1.4))
parado(p, t + 0.6)
t += 0.9
picos.append(("mostrar_produto", t + 0.05))
H.mostrar_produto(p, caixa_p, t, CAM)
parado(p, t + 0.6)
t += 0.9
picos.append(("andar + sentar", t + 2.0))
chegou = L.andar(p, t, [(0.0, 0.0), (1.55, -0.55)])
virou = L.virar(p, chegou + 0.05, (0, -1), 0.4)
sentou = L.sentar(p, virou + 0.75, assento=(1.55, 0.22, 0.45), rumo_frente=(0, -1), duracao=0.7)
picos[-1] = ("andar + sentar", sentou + 0.1)
picos.append(("levantar", None))
levantou = L.levantar(p, sentou + 0.6)
picos[-1] = ("levantar", levantou + 0.05)
t = levantou + 0.4
picos.append(("cochilar (deitado)", t + 1.4))
L.deitar(p, t, cabeca=(-1.45, 1.55, 0.62), direcao_pes=(0, -1, 0))
R.cochilar(p, t + 0.1, duracao=1.2)
L.deitar(p, t + 1.75, cabeca=(-1.45, 1.55, 0.62), direcao_pes=(0, -1, 0))
t += 1.8
picos.append(("desmaiar", t + 0.6))
p.raiz.location = (0, 0, 0)
p.raiz.rotation_euler = (0, 0, 0)
p.raiz.keyframe_insert("location", frame=T.F(t))
p.raiz.keyframe_insert("rotation_euler", frame=T.F(t))
R.desmaiar(p, t + 0.5)
print("VIDA", vida.vida(p))

cam = Camera(T, lente=32, fstop=8)
cam.pose(0, CAM, (0.2, 0.2, 0.9))
cam.pose(picos[8][1] - 2.0, CAM, (0.2, 0.2, 0.9))
cam.pose(picos[8][1] - 1.5, (0.9, -3.0, 1.2), (1.2, 0.0, 0.8))
cam.pose(picos[9][1] + 0.2, (0.9, -3.0, 1.2), (1.2, 0.0, 0.8))
cam.corte(picos[10][1] - 1.3, (-0.4, -1.4, 2.4), (-1.4, 0.7, 0.5))
cam.corte(picos[11][1] - 1.0, CAM, (0.2, 0.2, 0.9))

ns = argparse.Namespace(res=args.lado, formato="PNG", samples=args.samples, view="AgX", look="AgX - Punchy",
                        exposure=0.0)
sc = render.configurar(ns, T.total)
sc.render.resolution_y = round(args.lado * 1.25)
tmp = Path(tempfile.mkdtemp(prefix="acoes_"))
pngs, rotulos = [], []
for nome, s in picos:
    sc.frame_set(T.F(s))
    sc.render.filepath = str(tmp / f"{len(pngs):02d}.png")
    bpy.ops.render.render(write_still=True)
    pngs.append(sc.render.filepath)
    rotulos.append(nome)
print("FOLHA", folha.folha(pngs, rotulos, args.saida, colunas=6))
