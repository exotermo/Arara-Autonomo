"""Exporta, por quadro, a caixa 2D (em pixels) de objetos importantes vistos pela câmera.

Serve para a verificação automática das legendas: a esteira compara a caixa de
cada legenda com estas "zonas protegidas" (rosto, produto, ação). Não renderiza
nada — só avalia a cena quadro a quadro — e leva poucos segundos.
"""
import json

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def _caixa(sc, cam, objetos, W, H, dg):
    xs, ys = [], []
    for o in objetos:
        ev = o.evaluated_get(dg)
        mw = ev.matrix_world
        for c in ev.bound_box:
            p = world_to_camera_view(sc, cam, mw @ Vector(c))
            if p.z <= 0:
                continue
            xs.append(p.x * W)
            ys.append((1 - p.y) * H)
    if not xs:
        return None
    x0, x1 = max(0, min(xs)), min(W, max(xs))
    y0, y1 = max(0, min(ys)), min(H, max(ys))
    if x0 >= x1 or y0 >= y1:
        return None          # fora do quadro
    return [round(x0), round(y0), round(x1), round(y1)]


def exportar(caminho, zonas, total, passo=1):
    """zonas: {"rosto": [obj, ...], "produto": [...]} -> JSON {quadro: {zona: [x0,y0,x1,y1]}}."""
    sc = bpy.context.scene
    cam = sc.camera
    W = sc.render.resolution_x
    H = sc.render.resolution_y
    saida = {"largura": W, "altura": H, "quadros": {}}
    for f in range(1, total + 1, passo):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        saida["quadros"][f] = {z: _caixa(sc, cam, objs, W, H, dg) for z, objs in zonas.items()}
    with open(caminho, "w") as fh:
        json.dump(saida, fh)
    print(f"TELEMETRIA {caminho}: {len(saida['quadros'])} quadros, zonas {list(zonas)}")
