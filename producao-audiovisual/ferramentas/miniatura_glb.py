"""Miniatura de um .glb enviado ao Acervo: importa, enquadra no mesmo estilo das miniaturas do sistema e grava PNG.
Sai com código 3 se o Blender não conseguir abrir o arquivo (o serviço recusa o modelo com esse motivo).

  blender -b --factory-startup --python producao-audiovisual/ferramentas/miniatura_glb.py -- <entrada.glb> <saida.png> [--lado 384]
"""
import argparse
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "producao-audiovisual" / "blender"))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from estudio import base, render  # noqa: E402
from estudio.luzes import luz, mundo  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("entrada")
ap.add_argument("saida")
ap.add_argument("--lado", type=int, default=384)
args = ap.parse_args(argv)

base.limpar()
render.configurar(argparse.Namespace(res=args.lado, formato="PNG", samples=16, view="AgX", look="AgX - Punchy", exposure=0.0), 1)
sc = bpy.context.scene
sc.render.resolution_x = sc.render.resolution_y = args.lado
try:
    bpy.ops.import_scene.gltf(filepath=args.entrada)
except Exception as e:  # noqa: BLE001
    print("FALHA_IMPORTAR", e)
    sys.exit(3)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
pts = []
for o in sc.objects:
    if o.type == "MESH":
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        pts += [o.matrix_world @ v.co for v in me.vertices]
        ev.to_mesh_clear()
if not pts:
    print("FALHA_IMPORTAR sem malha")
    sys.exit(3)
lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
centro, raio = (lo + hi) / 2, max((hi - lo).length / 2, 0.03)
dist = raio / math.tan(math.atan(18 / 50)) * 1.12
cam = bpy.data.objects.new("cam_min", bpy.data.cameras.new("cam_min"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.lens, cam.data.clip_start, cam.data.clip_end = 50, dist / 100, dist * 20
cam.location = centro + Vector((0.55, -1.0, 0.45)).normalized() * dist
cam.rotation_euler = (centro - cam.location).to_track_quat("-Z", "Y").to_euler()
base.prim("plane", "chao_min", None, (centro.x, centro.y, lo.z - 0.0005), (raio * 10, raio * 10, 1))
mundo((0.86, 0.88, 0.92), 0.9)
luz("chave_min", "SUN", 3.2, (1, 0.95, 0.9), (2, -3, 4), (0, 0, 0), 3)
sc.render.filepath = args.saida
bpy.ops.render.render(write_still=True)
print("MINIATURA_OK", args.saida)
