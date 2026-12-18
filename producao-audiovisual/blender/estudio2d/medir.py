"""Telemetria do 2D: caixa (px) do rosto e do produto em cada quadro, no mesmo JSON de estudio/telemetria.exportar.

A esteira usa para LEGENDA_COBRE_ZONA, PRODUTO_ILEGIVEL e PERSONAGEM_FORA_DE_QUADRO. Diferente do 3D, aqui peça
escondida (hide_render) ou com escala ~0 (antes do "pop") não conta. As checagens de corpo do 3D (interpenetração,
cotovelo, braço duro, pernas) não se aplicam ao boneco recortado e não são exportadas.
"""
import json

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def _caixa(sc, cam, objetos, W, H):
    xs, ys = [], []
    for o in objetos:
        if o.hide_render or abs(o.matrix_world.determinant()) < 1e-8:
            continue
        mw = o.matrix_world
        for c in o.bound_box:
            p = world_to_camera_view(sc, cam, mw @ Vector(c))
            xs.append(p.x * W)
            ys.append((1 - p.y) * H)
    if not xs:
        return None
    x0, x1 = max(0, min(xs)), min(W, max(xs))
    y0, y1 = max(0, min(ys)), min(H, max(ys))
    if x1 - x0 < 1 or y1 - y0 < 1:
        return None
    return [round(x0), round(y0), round(x1), round(y1)]


def exportar(caminho, zonas, total, passo=1):
    sc = bpy.context.scene
    cam = sc.camera
    W, H = sc.render.resolution_x, sc.render.resolution_y
    saida = {"largura": W, "altura": H, "motor": "2d_papel", "quadros": {}}
    for f in range(1, total + 1, passo):
        sc.frame_set(f)
        saida["quadros"][f] = {z: _caixa(sc, cam, objs, W, H) for z, objs in zonas.items()}
    with open(caminho, "w") as fh:
        json.dump(saida, fh)
    print(f"TELEMETRIA {caminho}: {len(saida['quadros'])} quadros, zonas {list(zonas)}")
