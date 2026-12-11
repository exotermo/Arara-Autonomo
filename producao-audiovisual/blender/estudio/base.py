"""Utilidades de modelagem e animação (extraídas de v3/cena.py, linhas 67–160 e 635–709)."""
import math

import bmesh
import bpy
from mathutils import Vector


def cena():
    return bpy.context.scene


def limpar():
    """Cena vazia de fábrica (o script de episódio chama primeiro)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


# ------------------------------------------------------------------ keyframes
def key(obj, path, frame, value=None, index=-1):
    if value is not None:
        setattr(obj, path, value)
    obj.keyframe_insert(path, frame=frame, index=index)


def rot(obj, frame, x=0.0, y=0.0, z=0.0):
    key(obj, "rotation_euler", frame, Vector((math.radians(x), math.radians(y), math.radians(z))))


def loc(obj, frame, *v):
    if len(v) == 1:
        v = tuple(v[0])
    key(obj, "location", frame, Vector(v))


def scl(obj, frame, *v):
    if len(v) == 1:
        v = (v[0],) * 3
    key(obj, "scale", frame, Vector(v))


def interpolacao(obj, tipo="CONSTANT", caminho=None):
    """Troca a interpolação das curvas de um objeto (ex.: cortes secos de câmera)."""
    ad = obj.animation_data
    if not ad or not ad.action:
        return
    for fc in _fcurves(ad.action):
        if caminho is None or fc.data_path == caminho:
            for kp in fc.keyframe_points:
                kp.interpolation = tipo


def _fcurves(action):
    """Blender 4.4+ guarda curvas em camadas/slots; versões antigas em action.fcurves."""
    if hasattr(action, "fcurves") and len(action.fcurves):
        return list(action.fcurves)
    out = []
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for bag in strip.channelbags:
                out.extend(bag.fcurves)
    return out


fcurves = _fcurves


# ------------------------------------------------------------------ objetos
def empty(name, location=(0, 0, 0), parent=None, tamanho=0.05):
    e = bpy.data.objects.new(name, None)
    cena().collection.objects.link(e)
    e.parent = parent
    e.location = location
    e.empty_display_size = tamanho
    return e


def link_new(name, data, parent=None):
    o = bpy.data.objects.new(name, data)
    cena().collection.objects.link(o)
    o.parent = parent
    return o


def smooth(obj):
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


_OPS = {"cube": "primitive_cube_add", "sphere": "primitive_uv_sphere_add", "ico": "primitive_ico_sphere_add",
        "cyl": "primitive_cylinder_add", "cone": "primitive_cone_add", "torus": "primitive_torus_add",
        "plane": "primitive_plane_add", "grid": "primitive_grid_add"}


def prim(kind, name, mat, location=(0, 0, 0), scale=(1, 1, 1), rotation=(0, 0, 0), parent=None,
         shade=True, pre=None, aplicar=True, **kw):
    """Primitiva com escala aplicada (coordenadas de textura em metros).

    pre(obj) deforma a malha unitária antes da escala; aplicar=False mantém a
    escala no objeto (para animar escala a partir de 1)."""
    if kind == "sphere":
        kw.setdefault("segments", 40)
        kw.setdefault("ring_count", 20)
    if kind in ("cyl", "cone"):
        kw.setdefault("vertices", 40)
    getattr(bpy.ops.mesh, _OPS[kind])(location=(0, 0, 0), rotation=[math.radians(a) for a in rotation], **kw)
    o = bpy.context.active_object
    o.name = name
    if kind not in ("plane", "grid"):
        bpy.ops.object.transform_apply(rotation=True)
    if pre:
        pre(o)
    o.scale = scale
    if aplicar:
        bpy.ops.object.transform_apply(scale=True)
    o.parent = parent
    o.location = location
    if mat is not None:
        o.data.materials.append(mat)
    if shade and kind not in ("cube", "plane", "grid"):
        smooth(o)
    return o



def peca(kind, name, mat, location=(0, 0, 0), scale=(1, 1, 1), rotation=(0, 0, 0), parent=None, **kw):
    """Como prim, mas a escala vale nos eixos da PRÓPRIA peça (raio, raio, meia-altura de um cilindro)
    e a rotação fica no objeto. Use quando há rotação com escala não uniforme (rodas, botões, hastes)."""
    o = prim(kind, name, mat, location, scale, parent=parent, **kw)
    o.rotation_euler = [math.radians(a) for a in rotation]
    return o

def bevel(o, width=0.01, segments=3):
    m = o.modifiers.new("chanfro", "BEVEL")
    m.width = width
    m.segments = segments
    m.limit_method = "ANGLE"
    return o


def subsurf(o, levels=2):
    m = o.modifiers.new("subdiv", "SUBSURF")
    m.levels = levels
    m.render_levels = levels
    return o


def solidificar(o, espessura, offset=-1.0):
    m = o.modifiers.new("espessura", "SOLIDIFY")
    m.thickness = espessura
    m.offset = offset
    return o


# ------------------------------------------------------------------ deformadores para prim(pre=...)
def caixa_redonda(e_xy=0.55, e_z=0.7, afunila=0.12):
    """Deforma uma esfera unitária numa caixa arredondada (superelipsoide), mais larga em cima."""
    def f(o):
        for v in o.data.vertices:
            x, y, z = v.co
            v.co.x = math.copysign(abs(x) ** e_xy, x) * (1 - afunila + afunila * (z + 1) / 2)
            v.co.y = math.copysign(abs(y) ** e_xy, y)
            v.co.z = math.copysign(abs(z) ** e_z, z)
    return f


def apaga(cond):
    """Remove os vértices da malha unitária que satisfazem cond(co)."""
    def f(o):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if cond(v.co)], context="VERTS")
        bm.to_mesh(o.data)
        bm.free()
    return f


def lagrima(o):
    """Esfera -> gota (ponta para cima)."""
    for v in o.data.vertices:
        if v.co.z > 0:
            v.co.z *= 1 + 1.4 * v.co.z
            v.co.x *= 1 - 0.8 * v.co.z
            v.co.y *= 1 - 0.8 * v.co.z


def caixa(nome, mat, x0, x1, y0, y1, z0, z1, parent=None, chanfro=0.0):
    """Cubo dado pelos limites (mais legível para cenário)."""
    o = prim("cube", nome, mat, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
             ((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2), parent=parent)
    if chanfro:
        bevel(o, chanfro)
    return o
