"""Estilos de motor sobre a cena 3D (marco 109): o mesmo protagonista e a mesma encenação, outro visual.

- explicativo (vídeo da herpes): o cômodo dá lugar a um fundo infinito creme com faixa laranja, a luz fica suave e
  os materiais ficam de massinha (pastel fosco);
- lowpoly (vídeo da geladeira): todas as malhas são dizimadas e sombreadas chapado, com materiais foscos e cores
  mais vivas.
Chamar depois de montar o cenário e o protagonista e antes de render.configurar.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from .luzes import luz, mundo


def _rgb(hexa):
    h = hexa.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def _material(nome, cor, rugosidade=1.0):
    m = bpy.data.materials.new(nome)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*cor, 1)
    b.inputs["Roughness"].default_value = rugosidade
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = 0.1
    return m


def _bsdfs():
    for m in bpy.data.materials:
        if m.use_nodes and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "BSDF_PRINCIPLED":
                    yield m, n


def _misturar(c, alvo, t):
    return tuple(a + (b - a) * t for a, b in zip(c, alvo))


def estudio_infinito(marca, paleta, manter=()):
    """Remove o cômodo (malhas e luzes que não estão em `manter`) e monta o fundo infinito em volta da marca:
    piso que curva para uma parede ao fundo, faixa da cor primária na parede e luz suave de estúdio."""
    pos = Vector((*marca["pos"], 0.0))
    r = marca.get("rumo", (0, -1))
    frente = Vector((r[0], r[1], 0)).normalized()
    ang = math.atan2(frente.y, frente.x) + math.pi / 2          # rumo (0,-1) → 0: o fundo fica em +Y
    remover = [o for o in bpy.data.objects
               if o.type in ("MESH", "LIGHT", "CURVE", "FONT", "EMPTY") and o.name not in manter
               and not o.name.startswith(("protagonista", "produto", "camera"))]
    bpy.data.batch_remove(remover)
    creme = _rgb(paleta.get("fundo") or "#fbe7d3")
    # ciclorama: perfil em L com curva de raio 1,5 m, extrudado em X
    me = bpy.data.meshes.new("ciclorama")
    bm = bmesh.new()
    raio, y_curva = 1.5, 1.4
    perfil = [(-6.0, 0.0)] + [(y_curva + raio * math.sin(math.pi / 2 * i / 12), raio - raio * math.cos(math.pi / 2 * i / 12))
                              for i in range(13)] + [(y_curva + raio, 8.0)]
    larg = 9.0
    vs_e = [bm.verts.new((-larg, y, z)) for y, z in perfil]
    vs_d = [bm.verts.new((larg, y, z)) for y, z in perfil]
    for i in range(len(perfil) - 1):
        bm.faces.new((vs_e[i], vs_d[i], vs_d[i + 1], vs_e[i + 1]))
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    cic = bpy.data.objects.new("ciclorama", me)
    bpy.context.scene.collection.objects.link(cic)
    cic.data.materials.append(_material("ciclorama", creme))
    cic.matrix_world = Matrix.Translation(pos) @ Matrix.Rotation(ang, 4, "Z")
    # faixa horizontal na parede do fundo (marca visual do estilo)
    faixa = bpy.data.objects.new("faixa", bpy.data.meshes.new("faixa"))
    bpy.context.scene.collection.objects.link(faixa)
    bm = bmesh.new()
    y = y_curva + raio - 0.02
    vs = [bm.verts.new(v) for v in ((-larg, y, 1.05), (larg, y, 1.05), (larg, y, 1.4), (-larg, y, 1.4))]
    bm.faces.new(vs)
    bm.to_mesh(faixa.data)
    bm.free()
    faixa.data.materials.append(_material("faixa", _rgb(paleta.get("primaria") or "#f26b1d")))
    faixa.matrix_world = cic.matrix_world.copy()
    # luz: mundo creme claro + chave grande e suave + preenchimento + contra
    mundo(creme, 0.35)
    alvo = pos + Vector((0, 0, 1.1))
    m = Matrix.Rotation(ang, 4, "Z")
    for nome, off, e, tam in (("chave", (-1.8, -2.6, 2.6), 380, 3.0), ("preenche", (2.2, -2.2, 1.6), 120, 3.5),
                              ("contra", (0.6, 1.2, 3.0), 120, 2.0)):
        luz(f"luz_{nome}", "AREA", e, (1.0, 0.97, 0.92), tuple(pos + m @ Vector(off)), tuple(alvo), tam)
    return cic


def massinha():
    """Materiais de massinha: fosco, sem brilho especular e um pouco mais pastel."""
    for m, b in _bsdfs():
        if m.name in ("ciclorama", "faixa"):
            continue
        c = tuple(b.inputs["Base Color"].default_value)[:3]
        b.inputs["Base Color"].default_value = (*_misturar(c, (1.0, 0.93, 0.85), 0.05), 1)
        b.inputs["Roughness"].default_value = max(0.75, b.inputs["Roughness"].default_value)
        if "Specular IOR Level" in b.inputs:
            b.inputs["Specular IOR Level"].default_value = 0.15
        if "Coat Weight" in b.inputs:
            b.inputs["Coat Weight"].default_value = 0.0
        if "Subsurface Weight" in b.inputs:
            b.inputs["Subsurface Weight"].default_value = 0.06
        if "Metallic" in b.inputs:
            b.inputs["Metallic"].default_value = 0.0


def lowpoly(faces_alvo=90, poupar=("olho", "pupila", "iris", "boca", "dente", "lingua", "sobrancelha", "cilio")):
    """Dizima cada malha para ~faces_alvo faces, sombreia chapado e deixa os materiais foscos e mais saturados.
    Peças do rosto ficam como estão: dizimadas, a expressão some."""
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.data.polygons:
            continue
        for mod in list(o.modifiers):
            if "smooth" in mod.name.lower() or mod.type == "SUBSURF":
                o.modifiers.remove(mod)
        for p in o.data.polygons:
            p.use_smooth = False
        if any(k in o.name.lower() for k in poupar):
            continue
        n = len(o.data.polygons)
        if n > faces_alvo * 1.5:
            d = o.modifiers.new("lowpoly", "DECIMATE")
            d.decimate_type = "COLLAPSE"
            d.ratio = max(0.04, faces_alvo / n)
            d.use_collapse_triangulate = True
    for m, b in _bsdfs():
        c = tuple(b.inputs["Base Color"].default_value)[:3]
        media = sum(c) / 3
        b.inputs["Base Color"].default_value = (*(max(0.0, min(1.0, media + (x - media) * 1.25)) for x in c), 1)
        b.inputs["Roughness"].default_value = 0.95
        if "Specular IOR Level" in b.inputs:
            b.inputs["Specular IOR Level"].default_value = 0.05
        if "Coat Weight" in b.inputs:
            b.inputs["Coat Weight"].default_value = 0.0
