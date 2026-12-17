"""Demonstração visual de pedalar (veiculos.Bicicleta): volta no parque, trecho em pé, descer e montar -> folha.

  BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh) blender -b --factory-startup \\
    --python producao-audiovisual/testes/demo_pedalar.py -- [--saida /tmp/pedalar.png] [--lado 300] [--json medidas.json]

Com --json grava medidas da pose avaliada (pés nos pedais, mãos no guidão, raiz andando) para o teste automático.
"""
import argparse
import json
import math
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "blender"))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from acervo import montar_cenario  # noqa: E402
from estudio import base, folha, render  # noqa: E402
from estudio.animacao import base as vida  # noqa: E402
from estudio.animacao import veiculos as V  # noqa: E402
from estudio.animacao.ciclismo import oval  # noqa: E402
from estudio.camera import Camera  # noqa: E402
from estudio.luzes import luz, mundo  # noqa: E402
from estudio.protagonista import Protagonista  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--saida", default=str(Path(tempfile.gettempdir()) / "pedalar.png"))
ap.add_argument("--lado", type=int, default=300)
ap.add_argument("--samples", type=int, default=12)
ap.add_argument("--json")
ap.add_argument("--sem-render", action="store_true")
ap.add_argument("--perto", action="store_true", help="câmera de lado, seguindo o boneco (confere a pose)")
args = ap.parse_args(argv)

base.limpar()
T = Tempo.fixo(14.0)
M = Protagonista.paleta("moletom")
objs = montar_cenario({"comodo": {"ativo": "parque"}, "objetos": [
    {"ativo": "banco_praca", "nome": "banco", "pos": [0.5, 1.1, 0]},
    {"ativo": "arvore", "pos": [-2.8, 3.5, 0]},
    {"ativo": "bicicleta", "nome": "bike", "pos": [3.0, 1.0, 0]}]}, M)
p = Protagonista(M, T, figurino="moletom")
p.expressao(0, "sorriso", (0.015, 4), p.ABERTO, 1.0, peso=0.5)
bici = V.Bicicleta(objs["bike"], p)
volta = oval((0.3, 1.2), 2.7, 1.9, n=10, inicio=0.0)
t = bici.pedalar(0.0, 6.5, volta, fechado=True, em_pe=[(3.0, 4.6)], parar=True)
desceu = bici.descer(t + 0.1)
montou = bici.montar(desceu + 0.8)
fim = bici.pedalar(montou, 13.5, [bici.ultimo[:2], (0.3, -1.5), (-2.5, -0.8)], parar=True)
print("VIDA", vida.vida(p))

mundo((0.85, 0.9, 1.0), 0.7)
luz("sol", "SUN", 3.5, (1.0, 0.95, 0.88), (2, -3, 6), (0, 0, 0), 0.5)
cam = Camera(T, lente=24, fstop=11)
cam.pose(0, (0.3, -6.0, 3.2), (0.3, 1.0, 0.6))

picos = [("sentado, curva", 1.6), ("sentado, pedal em cima", 2.2), ("em pé", 3.6), ("em pé (outra perna)", 4.0),
         ("parando", 6.3), ("desceu", desceu + 0.2), ("montou", montou + 0.1), ("saindo", montou + 2.0)]


def medir():
    sc = bpy.context.scene
    out = []
    for nome, s in picos + [(f"q{f}", T.S(f)) for f in range(1, T.F(13.0), 6)]:
        sc.frame_set(T.F(s))
        bpy.context.view_layer.update()
        rig = p.rig_pernas
        pe = {l: rig.matrix_world @ rig.pose.bones[f"pe_{l}"].head for l in ("e", "d")}
        ped = {l: bici.pedais[l].matrix_world.translation for l in ("e", "d")}
        mao = {l: p.rig.matrix_world @ p.rig.pose.bones[f"mao_{l}"].head for l in ("e", "d")}
        man = {l: objs["bike"].matrix_world @ Vector(V.C.MANOPLAS[l]) for l in ("e", "d")}
        out.append({"nome": nome, "seg": round(s, 3), "raiz": list(p.raiz.matrix_world.translation),
                    "bici": list(objs["bike"].matrix_world.translation),
                    "pe_pedal": {l: round((pe[l] - ped[l]).length, 3) for l in pe},
                    "mao_guidao": {l: round((mao[l] - man[l]).length, 3) for l in mao},
                    "pe_z": {l: round(pe[l].z, 3) for l in pe}, "montado": not (t + 0.1 <= s <= montou)})
    return out


if args.json:
    Path(args.json).write_text(json.dumps({"escala": bici.s, "medidas": medir()}, indent=1))
if not args.sem_render:
    ns = argparse.Namespace(res=args.lado, formato="PNG", samples=args.samples, view="AgX", look="AgX - Punchy", exposure=0.0)
    sc = render.configurar(ns, T.total)
    sc.render.resolution_y = round(args.lado * 1.25)
    tmp = Path(tempfile.mkdtemp(prefix="pedalar_"))
    pngs, rotulos = [], []
    from estudio.camera import mirar
    if args.perto:
        sc.camera.animation_data_clear()
        sc.camera.data.animation_data_clear()
    for nome, s in picos:
        sc.frame_set(T.F(s))
        if args.perto:
            bpy.context.view_layer.update()
            alvo = p.raiz.matrix_world.translation + Vector((0, 0, 0.6))
            rumo = objs["bike"].rotation_euler.z
            lado_cam = Vector((math.cos(rumo), math.sin(rumo), 0))          # x local da bicicleta = de lado
            if lado_cam.dot(alvo.to_2d().to_3d() - Vector((0.3, 1.2, 0))) < 0:   # lado de fora da volta (sem banco na frente)
                lado_cam = -lado_cam
            sc.camera.location = alvo + lado_cam * 2.0 + Vector((0, 0, 0.25))
            mirar(sc.camera, alvo)
            sc.camera.data.lens = 35
        sc.render.filepath = str(tmp / f"{len(pngs):02d}.png")
        bpy.ops.render.render(write_still=True)
        pngs.append(sc.render.filepath)
        rotulos.append(nome)
    print("FOLHA", folha.folha(pngs, rotulos, args.saida, colunas=4))
