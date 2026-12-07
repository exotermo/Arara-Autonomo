"""Teste 01 v3 — o copo e a mesa (EEVEE, personagem com rig de braços e água procedural).

Cena 100% procedural (sem assets externos), pensada para Blender 5.2 em modo headless.
Os tempos da ação vêm de palavras.json (gerado por alinhar_narracao.py), então a
animação acompanha a narração palavra por palavra.

Uso (render.sh chama assim):
  blender -b --factory-startup --python cena.py -- --out saida/frames [--res 720]
          [--frames 1,60,120] [--start 1 --end 258] [--samples 48] [--blend saida/cena-v3.blend]
"""

import argparse
import json
import math
import os
import sys
from pathlib import Path

import warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)

import bmesh
import bpy
from mathutils import Matrix, Vector

AQUI = Path(__file__).resolve().parent
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=str(AQUI / "saida/frames"))
ap.add_argument("--res", type=int, default=720, help="largura; altura = 16/9 da largura")
ap.add_argument("--start", type=int, default=0)
ap.add_argument("--end", type=int, default=0)
ap.add_argument("--frames", default="", help="quadros avulsos, ex.: 1,60,120")
ap.add_argument("--samples", type=int, default=48, help="amostras TAA do EEVEE")
ap.add_argument("--blend", default="")
ap.add_argument("--view", default="AgX")
ap.add_argument("--look", default="AgX - Punchy")
ap.add_argument("--exposure", type=float, default=0.0)
ap.add_argument("--no-render", action="store_true")
ap.add_argument("--rosto", action="store_true", help="câmera fixa em close no rosto (teste de expressões)")
args = ap.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# =================================================================== tempo
FPS = 24
ATRASO_AUDIO = 0.35          # a narração começa 0,35 s depois do primeiro quadro
CAUDA = 0.75                 # respiro final depois da última palavra
NARRACAO = json.loads((AQUI / "palavras.json").read_text())
PALAVRAS = NARRACAO["palavras"]
TOTAL = round((ATRASO_AUDIO + NARRACAO["duracao"] + CAUDA) * FPS)


def W(palavra, n=0, borda="inicio"):
    """Instante (s, no vídeo) da n-ésima ocorrência de uma palavra da narração."""
    achadas = [p for p in PALAVRAS if p["palavra"].strip(".,!?…").lower() == palavra.lower()]
    return achadas[n][borda] + ATRASO_AUDIO


def F(seg):
    """Segundos do vídeo -> quadro (o quadro 1 começa em 0 s)."""
    return 1 + round(seg * FPS)


# =================================================================== utilidades
def key(obj, path, frame, value=None, index=-1):
    if value is not None:
        setattr(obj, path, value)
    obj.keyframe_insert(path, frame=frame, index=index)


def rot(obj, frame, x=0.0, y=0.0, z=0.0):
    key(obj, "rotation_euler", frame, Vector((math.radians(x), math.radians(y), math.radians(z))))


def loc(obj, frame, *v):
    key(obj, "location", frame, Vector(v))


def scl(obj, frame, *v):
    if len(v) == 1:
        v = (v[0],) * 3
    key(obj, "scale", frame, Vector(v))


def empty(name, location=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    scene.collection.objects.link(e)
    e.parent = parent
    e.location = location
    e.empty_display_size = 0.05
    return e


def link_new(name, data, parent=None):
    o = bpy.data.objects.new(name, data)
    scene.collection.objects.link(o)
    o.parent = parent
    return o


def smooth(obj):
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def prim(kind, name, mat, location=(0, 0, 0), scale=(1, 1, 1), rotation=(0, 0, 0), parent=None,
         shade=True, pre=None, aplicar=True, **kw):
    """Primitiva com escala aplicada (coordenadas de textura em metros).

    pre(obj) deforma a malha unitária antes da escala; aplicar=False mantém a
    escala no objeto (para animar escala a partir de 1)."""
    ops = {"cube": bpy.ops.mesh.primitive_cube_add,
           "sphere": bpy.ops.mesh.primitive_uv_sphere_add,
           "ico": bpy.ops.mesh.primitive_ico_sphere_add,
           "cyl": bpy.ops.mesh.primitive_cylinder_add,
           "cone": bpy.ops.mesh.primitive_cone_add,
           "torus": bpy.ops.mesh.primitive_torus_add,
           "plane": bpy.ops.mesh.primitive_plane_add,
           "grid": bpy.ops.mesh.primitive_grid_add}
    if kind == "sphere":
        kw.setdefault("segments", 40)
        kw.setdefault("ring_count", 20)
    if kind in ("cyl", "cone"):
        kw.setdefault("vertices", 40)
    ops[kind](location=(0, 0, 0), rotation=[math.radians(a) for a in rotation], **kw)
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


# =================================================================== materiais
def principled(name, cor, rough=0.5, **extra):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*cor[:3], 1)
    b.inputs["Roughness"].default_value = rough
    nomes = {"metal": "Metallic", "spec": "Specular IOR Level", "coat": "Coat Weight",
             "sss": "Subsurface Weight", "trans": "Transmission Weight", "ior": "IOR",
             "sheen": "Sheen Weight", "emit": "Emission Strength", "alpha": "Alpha"}
    for k, v in extra.items():
        if k == "emit_cor":
            b.inputs["Emission Color"].default_value = (*v[:3], 1)
        elif k == "sss_raio":
            b.inputs["Subsurface Radius"].default_value = v
        else:
            b.inputs[nomes[k]].default_value = v
    m.diffuse_color = (*cor[:3], 1)
    return m


def nos(m):
    return m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]


def bump_ruido(m, escala=60.0, forca=0.15, detalhe=4.0):
    """Relevo fino (tecido, reboco): ruído -> Bump -> Normal."""
    n, l, b = nos(m)
    tc = n.new("ShaderNodeTexCoord")
    rz = n.new("ShaderNodeTexNoise")
    rz.inputs["Scale"].default_value = escala
    rz.inputs["Detail"].default_value = detalhe
    l.new(tc.outputs["Object"], rz.inputs["Vector"])
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = forca
    l.new(rz.outputs["Fac"], bp.inputs["Height"])
    l.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def mat_madeira(name, claro, escuro, rough=0.35, escala=2.5, coat=0.3):
    m = principled(name, claro, rough, coat=coat)
    n, l, b = nos(m)
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.25, 1.0, 1.0)
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    wv = n.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = "Y"
    wv.inputs["Scale"].default_value = escala
    wv.inputs["Distortion"].default_value = 4.0
    wv.inputs["Detail"].default_value = 4.0
    wv.inputs["Detail Scale"].default_value = 2.0
    l.new(mp.outputs["Vector"], wv.inputs["Vector"])
    cr = n.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].color = (*escuro[:3], 1)
    cr.color_ramp.elements[1].color = (*claro[:3], 1)
    l.new(wv.outputs["Fac"], cr.inputs["Fac"])
    l.new(cr.outputs["Color"], b.inputs["Base Color"])
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.05
    l.new(wv.outputs["Fac"], bp.inputs["Height"])
    l.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def mat_assoalho():
    m = principled("assoalho", (0.85, 0.55, 0.28), 0.32, coat=0.25)
    n, l, b = nos(m)
    tc = n.new("ShaderNodeTexCoord")
    br = n.new("ShaderNodeTexBrick")
    br.offset = 0.5
    br.squash = 1.0
    br.inputs["Color1"].default_value = (0.8, 0.42, 0.15, 1)
    br.inputs["Color2"].default_value = (0.64, 0.3, 0.1, 1)
    br.inputs["Mortar"].default_value = (0.25, 0.13, 0.06, 1)
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.006
    br.inputs["Brick Width"].default_value = 1.1
    br.inputs["Row Height"].default_value = 0.16
    br.inputs["Bias"].default_value = 0.0
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(90))
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    l.new(mp.outputs["Vector"], br.inputs["Vector"])
    # veios suaves por cima da cor das tábuas
    wv = n.new("ShaderNodeTexWave")
    wv.inputs["Scale"].default_value = 3.0
    wv.inputs["Distortion"].default_value = 8.0
    l.new(mp.outputs["Vector"], wv.inputs["Vector"])
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.18
    l.new(br.outputs["Color"], mix.inputs["A"])
    l.new(wv.outputs["Color"], mix.inputs["B"])
    l.new(mix.outputs["Result"], b.inputs["Base Color"])
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.25
    bp.invert = True
    l.new(br.outputs["Fac"], bp.inputs["Height"])
    l.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def mat_pano():
    """Microfibra rosa com textura de waffle e debrum; object.color[0] = umidade (0..1)."""
    m = principled("pano", (0.95, 0.22, 0.5), 0.85, sheen=0.6)
    n, l, b = nos(m)
    tc = n.new("ShaderNodeTexCoord")
    ck = n.new("ShaderNodeTexChecker")
    ck.inputs["Scale"].default_value = 70.0
    l.new(tc.outputs["UV"], ck.inputs["Vector"])
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.35
    l.new(ck.outputs["Fac"], bp.inputs["Height"])
    l.new(bp.outputs["Normal"], b.inputs["Normal"])
    # debrum: borda da UV mais escura
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["UV"], sep.inputs[0])
    def borda(sock):
        a = n.new("ShaderNodeMath"); a.operation = "PINGPONG"; a.inputs[1].default_value = 0.5
        l.new(sock, a.inputs[0])
        c = n.new("ShaderNodeMath"); c.operation = "LESS_THAN"; c.inputs[1].default_value = 0.035
        l.new(a.outputs[0], c.inputs[0])
        return c.outputs[0]
    mx = n.new("ShaderNodeMath"); mx.operation = "MAXIMUM"
    l.new(borda(sep.outputs["X"]), mx.inputs[0])
    l.new(borda(sep.outputs["Y"]), mx.inputs[1])
    cor = n.new("ShaderNodeMix"); cor.data_type = "RGBA"
    cor.inputs["A"].default_value = (0.95, 0.22, 0.5, 1)
    cor.inputs["B"].default_value = (0.55, 0.08, 0.3, 1)
    l.new(mx.outputs[0], cor.inputs["Factor"])
    # umidade escurece e deixa mais brilhante
    oi = n.new("ShaderNodeObjectInfo")
    sp = n.new("ShaderNodeSeparateColor")
    l.new(oi.outputs["Color"], sp.inputs[0])
    molh = n.new("ShaderNodeMix"); molh.data_type = "RGBA"; molh.blend_type = "MULTIPLY"
    molh.inputs["B"].default_value = (0.5, 0.42, 0.6, 1)
    l.new(sp.outputs["Red"], molh.inputs["Factor"])
    l.new(cor.outputs["Result"], molh.inputs["A"])
    l.new(molh.outputs["Result"], b.inputs["Base Color"])
    rg = n.new("ShaderNodeMapRange")
    rg.inputs["To Min"].default_value = 0.85
    rg.inputs["To Max"].default_value = 0.45
    l.new(sp.outputs["Red"], rg.inputs["Value"])
    l.new(rg.outputs["Result"], b.inputs["Roughness"])
    return m


def mat_ceu():
    """Paisagem simples vista pela janela: gradiente de céu emissivo."""
    m = bpy.data.materials.new("ceu")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.remove(n["Principled BSDF"])
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Generated"], sep.inputs[0])
    cr = n.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].color = (0.95, 0.9, 0.75, 1)
    cr.color_ramp.elements[1].color = (0.35, 0.62, 1.0, 1)
    l.new(sep.outputs["Z"], cr.inputs["Fac"])
    em = n.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.6
    l.new(cr.outputs["Color"], em.inputs["Color"])
    l.new(em.outputs[0], n["Material Output"].inputs["Surface"])
    return m


def emissivo(name, cor, forca):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.remove(n["Principled BSDF"])
    em = n.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*cor, 1)
    em.inputs["Strength"].default_value = forca
    l.new(em.outputs[0], n["Material Output"].inputs["Surface"])
    return m


M = {
    "parede": bump_ruido(principled("parede", (1.0, 0.72, 0.35), 0.9), 18, 0.08),
    "lambri": principled("lambri", (0.0, 0.38, 0.42), 0.55, coat=0.15),
    "branco_tinta": principled("branco_tinta", (0.95, 0.93, 0.88), 0.45),
    "assoalho": mat_assoalho(),
    "mesa": mat_madeira("mesa", (0.55, 0.2, 0.07), (0.3, 0.09, 0.03), 0.25, 9, coat=0.6),
    "mesa_perna": mat_madeira("mesa_perna", (0.45, 0.16, 0.05), (0.26, 0.08, 0.025), 0.4, 14, 0.2),
    "vidro": principled("vidro", (0.8, 0.95, 1.0), 0.04, coat=1.0, alpha=0.22, emit=0.05,
                        emit_cor=(0.8, 0.95, 1.0)),
    "agua": principled("agua", (0.05, 0.42, 1.0), 0.02, trans=0.3, ior=1.33, coat=1.0),
    "pele": principled("pele", (0.85, 0.44, 0.25), 0.5, sss=0.08, sss_raio=(0.5, 0.2, 0.1)),
    "bochecha": principled("bochecha", (1.0, 0.45, 0.42), 0.6),
    "cabelo": principled("cabelo", (0.13, 0.06, 0.035), 0.42, coat=0.2),
    "moletom": bump_ruido(principled("moletom", (1.0, 0.3, 0.02), 0.8, sheen=0.3), 140, 0.12),
    "moletom_escuro": bump_ruido(principled("moletom_escuro", (0.62, 0.14, 0.01), 0.8, sheen=0.3), 140, 0.12),
    "cordao": principled("cordao", (0.97, 0.96, 0.92), 0.6),
    "calca": bump_ruido(principled("calca", (0.12, 0.2, 0.42), 0.75), 220, 0.2),
    "tenis": principled("tenis", (0.97, 0.97, 0.97), 0.45),
    "tenis_cor": principled("tenis_cor", (0.0, 0.75, 0.72), 0.4),
    "sola": principled("sola", (0.0, 0.5, 0.5), 0.6),
    "olho": principled("olho", (1.0, 1.0, 1.0), 0.25, coat=0.6, emit=0.25, emit_cor=(1, 1, 1)),
    "iris": principled("iris", (0.25, 0.55, 0.12), 0.2, coat=0.6),
    "pupila": principled("pupila", (0.01, 0.01, 0.015), 0.1, coat=0.6),
    "brilho": emissivo("brilho", (1, 1, 1), 6.0),
    "boca": principled("boca", (0.07, 0.005, 0.012), 0.7),
    "dentes": principled("dentes", (0.98, 0.97, 0.92), 0.3),
    "lingua": principled("lingua", (0.8, 0.2, 0.25), 0.5),
    "pano": mat_pano(),
    "ceu": mat_ceu(),
    "morro": principled("morro", (0.25, 0.7, 0.22), 0.9),
    "vaso": principled("vaso", (0.88, 0.4, 0.25), 0.5),
    "planta": principled("planta", (0.12, 0.58, 0.25), 0.55),
    "livro_a": principled("livro_a", (0.85, 0.15, 0.25), 0.6),
    "livro_b": principled("livro_b", (0.15, 0.35, 0.85), 0.6),
    "livro_c": principled("livro_c", (0.98, 0.75, 0.1), 0.6),
    "quadro": principled("quadro", (0.2, 0.75, 0.75), 0.6),
    "sol_quadro": principled("sol_quadro", (1.0, 0.6, 0.1), 0.6),
    "metal": principled("metal", (0.85, 0.85, 0.88), 0.25, metal=1.0),
}
M["vidro"].surface_render_method = "BLENDED"
M["vidro"].use_transparency_overlap = True
M["agua"].use_raytrace_refraction = True

# =================================================================== cenário
MESA_Z = 0.76
MESA_X, MESA_Y = 0.66, 0.38   # meia largura / meia profundidade do tampo

piso = prim("cube", "assoalho", M["assoalho"], (0, 0.5, -0.05), (5, 5, 0.05))
# parede do fundo com vão de janela
PAREDE_Y = 1.6
JAN_X0, JAN_X1, JAN_Z0, JAN_Z1 = -1.25, -0.45, 1.05, 2.05
def bloco(nome, x0, x1, z0, z1, mat=M["parede"], y=PAREDE_Y, esp=0.1):
    return prim("cube", nome, mat, ((x0 + x1) / 2, y + esp / 2, (z0 + z1) / 2),
                ((x1 - x0) / 2, esp / 2, (z1 - z0) / 2))
bloco("parede_esq", -4, JAN_X0, 0, 4)
bloco("parede_dir", JAN_X1, 4, 0, 4)
bloco("parede_baixo", JAN_X0, JAN_X1, 0, JAN_Z0)
bloco("parede_cima", JAN_X0, JAN_X1, JAN_Z1, 4)
# lambri (meia parede) com réguas verticais, roda-meio e rodapé
prim("cube", "lambri", M["lambri"], (0, PAREDE_Y - 0.012, 0.47), (4, 0.012, 0.47))
for i in range(-20, 21):
    prim("cube", f"regua_{i}", M["lambri"], (i * 0.16, PAREDE_Y - 0.026, 0.47), (0.006, 0.004, 0.45))
bevel(prim("cube", "roda_meio", M["branco_tinta"], (0, PAREDE_Y - 0.03, 0.95), (4, 0.03, 0.02)), 0.008)
bevel(prim("cube", "rodape", M["branco_tinta"], (0, PAREDE_Y - 0.025, 0.06), (4, 0.025, 0.06)), 0.008)
# janela: moldura, peitoril, cruzeta e céu lá fora
JX, JZ = (JAN_X0 + JAN_X1) / 2, (JAN_Z0 + JAN_Z1) / 2
for nome, lx, lz, sx, sz in (("mold_e", JAN_X0, JZ, 0.04, 0.54), ("mold_d", JAN_X1, JZ, 0.04, 0.54),
                             ("mold_c", JX, JAN_Z1, 0.44, 0.04), ("mold_b", JX, JAN_Z0, 0.44, 0.04),
                             ("cruz_v", JX, JZ, 0.015, 0.5), ("cruz_h", JX, JZ + 0.1, 0.4, 0.015)):
    bevel(prim("cube", nome, M["branco_tinta"], (lx, PAREDE_Y + 0.02, lz), (sx, 0.06, sz)), 0.008)
bevel(prim("cube", "peitoril", M["branco_tinta"], (JX, PAREDE_Y - 0.03, JAN_Z0 - 0.03), (0.5, 0.07, 0.025)), 0.01)
ceu = prim("plane", "ceu", M["ceu"], (JX, PAREDE_Y + 1.5, 1.6), (3, 1, 2), rotation=(90, 0, 0))
ceu.visible_shadow = False
for i, (x, z, r) in enumerate(((-1.4, 0.6, 1.0), (-0.3, 0.5, 0.9), (0.6, 0.55, 1.2))):
    mr = prim("sphere", f"morro_{i}", M["morro"], (x + JX, PAREDE_Y + 1.3, z), (r, 0.1, r * 0.55))
    mr.visible_shadow = False
# cortina amarrada à direita da janela
for i in range(5):
    c = prim("cyl", f"cortina_{i}", M["livro_c"], (JAN_X1 + 0.05 + i * 0.025, PAREDE_Y - 0.06, 1.5),
             (0.03, 0.03, 0.62), vertices=16)
# quadro abstrato (sem texto)
bevel(prim("cube", "moldura_quadro", M["branco_tinta"], (0.75, PAREDE_Y - 0.02, 1.62), (0.3, 0.02, 0.22)), 0.01)
prim("cube", "tela_quadro", M["quadro"], (0.75, PAREDE_Y - 0.042, 1.62), (0.26, 0.004, 0.18))
prim("cyl", "sol_do_quadro", M["sol_quadro"], (0.85, PAREDE_Y - 0.05, 1.68), (0.06, 0.06, 0.004),
     rotation=(90, 0, 0))
prim("sphere", "morro_do_quadro", M["morro"], (0.68, PAREDE_Y - 0.048, 1.46), (0.2, 0.006, 0.09))
# prateleira com livros e planta
bevel(prim("cube", "prateleira", M["mesa_perna"], (0.95, PAREDE_Y - 0.12, 1.2), (0.38, 0.12, 0.018)), 0.006)
for i, (dx, h, mat) in enumerate(((0.0, 0.11, "livro_a"), (0.045, 0.13, "livro_b"), (0.09, 0.1, "livro_c"),
                                   (0.13, 0.12, "livro_a"))):
    bevel(prim("cube", f"livro_{i}", M[mat], (0.62 + dx, PAREDE_Y - 0.13, 1.22 + h),
               (0.02, 0.08, h)), 0.004)
vaso = prim("cone", "vaso", M["vaso"], (1.12, PAREDE_Y - 0.12, 1.28), (1, 1, 1),
            radius1=0.05, radius2=0.07, depth=0.12)
for i in range(7):
    a = i / 7 * math.tau
    f = prim("sphere", f"folha_{i}", M["planta"], (1.12 + 0.05 * math.cos(a), PAREDE_Y - 0.12 + 0.04 * math.sin(a),
                                                   1.4 + 0.03 * (i % 2)), (0.025, 0.025, 0.08),
             rotation=(30 * math.sin(a), 30 * math.cos(a), 0), segments=16, ring_count=8)
# planta grande no chão, à esquerda (profundidade)
vaso_chao = bevel(prim("cyl", "vaso_chao", M["vaso"], (-1.15, 1.2, 0.18), (0.16, 0.16, 0.18)), 0.02)
for i in range(11):
    a = i / 11 * math.tau
    prim("sphere", f"folhagem_{i}", M["planta"], (-1.15 + 0.12 * math.cos(a), 1.2 + 0.1 * math.sin(a),
                                                   0.62 + 0.18 * ((i * 7) % 3) / 2),
         (0.07, 0.07, 0.24), rotation=(25 * math.sin(a), 25 * math.cos(a), 0), segments=16, ring_count=10)

# mesa: tampo arredondado, saia, pernas torneadas
tampo = bevel(prim("cube", "tampo", M["mesa"], (0, 0, MESA_Z - 0.025), (MESA_X, MESA_Y, 0.025)), 0.012, 4)
bevel(prim("cube", "saia_f", M["mesa_perna"], (0, -MESA_Y + 0.05, MESA_Z - 0.085), (MESA_X - 0.06, 0.012, 0.035)), 0.005)
bevel(prim("cube", "saia_t", M["mesa_perna"], (0, MESA_Y - 0.05, MESA_Z - 0.085), (MESA_X - 0.06, 0.012, 0.035)), 0.005)
for i, (x, y) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
    px, py = x * (MESA_X - 0.07), y * (MESA_Y - 0.07)
    prim("cone", f"perna_mesa_{i}", M["mesa_perna"], (px, py, (MESA_Z - 0.05) / 2), (1, 1, 1),
         radius1=0.022, radius2=0.034, depth=MESA_Z - 0.05)
    prim("sphere", f"no_perna_{i}", M["mesa_perna"], (px, py, MESA_Z - 0.16), (0.04, 0.04, 0.03))
# vasinho de suculenta no canto da mesa
prim("cyl", "vasinho", M["branco_tinta"], (-0.52, 0.27, MESA_Z + 0.045), (0.045, 0.045, 0.045))
for i in range(6):
    a = i / 6 * math.tau
    prim("sphere", f"suculenta_{i}", M["planta"], (-0.52 + 0.022 * math.cos(a), 0.27 + 0.022 * math.sin(a), MESA_Z + 0.1),
         (0.018, 0.018, 0.035), rotation=(35 * math.sin(a), -35 * math.cos(a), 0), segments=12, ring_count=8)

# =================================================================== copo
COPO = Vector((-0.2, 0.25, MESA_Z))
R_BASE, R_BOCA, H_COPO = 0.05, 0.062, 0.15
pivo_copo = empty("pivo_copo", COPO + Vector((R_BASE, 0, 0)))
copo = prim("cone", "copo", M["vidro"], (-R_BASE, 0, H_COPO / 2), (1, 1, 1), parent=pivo_copo,
            radius1=R_BASE, radius2=R_BOCA, depth=H_COPO, end_fill_type="NOTHING", vertices=48)
sol = copo.modifiers.new("espessura", "SOLIDIFY")
sol.thickness = 0.005
sol.offset = -1
subsurf(copo, 1)
prim("cyl", "fundo_copo", M["vidro"], (-R_BASE, 0, 0.008), (R_BASE * 0.97, R_BASE * 0.97, 0.008), parent=pivo_copo)
agua_copo = prim("cone", "agua_no_copo", M["agua"], (-R_BASE, 0, 0.016), (1, 1, 1), parent=pivo_copo,
                 radius1=R_BASE - 0.006, radius2=R_BOCA - 0.013, depth=0.1)
# origem da água na base, para "esvaziar" escalando em Z
agua_copo.data.transform(Matrix.Translation((0, 0, 0.05)))

# =================================================================== água derramada (Geometry Nodes)
def poca(nome, origem, tam, passo, blobs, altura, ruido=0.07):
    """Campo de alturas: soma de gaussianas (uma por empty) define a mancha.

    Onde o campo passa do limiar a malha sobe até `altura`; fora dele afunda
    sob a superfície (mesa/chão). A borda visível é a interseção suave com a
    superfície, e manchas próximas se fundem como metaballs.
    Cada empty: location = centro, scale.x/y = raios, scale.z = peso (0..1).
    """
    ng = bpy.data.node_groups.new(nome, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links.new
    saida = N.new("NodeGroupOutput")
    N.new("NodeGroupInput")

    def mt(op, a, b=None):
        nd = N.new("ShaderNodeMath")
        nd.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                nd.inputs[i].default_value = v
            else:
                L(v, nd.inputs[i])
        return nd.outputs[0]

    grade = N.new("GeometryNodeMeshGrid")
    grade.inputs["Size X"].default_value = tam[0]
    grade.inputs["Size Y"].default_value = tam[1]
    grade.inputs["Vertices X"].default_value = int(tam[0] / passo) + 1
    grade.inputs["Vertices Y"].default_value = int(tam[1] / passo) + 1
    pos = N.new("GeometryNodeInputPosition")
    sp = N.new("ShaderNodeSeparateXYZ")
    L(pos.outputs[0], sp.inputs[0])
    soma = None
    for b in blobs:
        oi = N.new("GeometryNodeObjectInfo")
        oi.inputs["Object"].default_value = b
        oi.transform_space = "RELATIVE"
        lo = N.new("ShaderNodeSeparateXYZ")
        L(oi.outputs["Location"], lo.inputs[0])
        sc = N.new("ShaderNodeSeparateXYZ")
        L(oi.outputs["Scale"], sc.inputs[0])
        dx = mt("DIVIDE", mt("SUBTRACT", sp.outputs["X"], lo.outputs["X"]), mt("MAXIMUM", sc.outputs["X"], 1e-3))
        dy = mt("DIVIDE", mt("SUBTRACT", sp.outputs["Y"], lo.outputs["Y"]), mt("MAXIMUM", sc.outputs["Y"], 1e-3))
        d2 = mt("ADD", mt("MULTIPLY", dx, dx), mt("MULTIPLY", dy, dy))
        g = mt("MULTIPLY", mt("EXPONENT", mt("MULTIPLY", d2, -1.0)), sc.outputs["Z"])
        soma = g if soma is None else mt("ADD", soma, g)
    rz = N.new("ShaderNodeTexNoise")
    rz.inputs["Scale"].default_value = 9.0
    rz.inputs["Detail"].default_value = 2.0
    L(pos.outputs[0], rz.inputs["Vector"])
    campo = mt("ADD", soma, mt("MULTIPLY", mt("SUBTRACT", rz.outputs["Fac"], 0.5), ruido * 2))
    z = mt("MULTIPLY", mt("TANH", mt("DIVIDE", mt("SUBTRACT", campo, 0.5), 0.09)), altura)
    cz = N.new("ShaderNodeCombineXYZ")
    L(z, cz.inputs["Z"])
    setp = N.new("GeometryNodeSetPosition")
    L(grade.outputs["Mesh"], setp.inputs["Geometry"])
    L(cz.outputs[0], setp.inputs["Offset"])
    lisa = N.new("GeometryNodeSetShadeSmooth")
    L(setp.outputs[0], lisa.inputs["Geometry"])
    setm = N.new("GeometryNodeSetMaterial")
    setm.inputs["Material"].default_value = M["agua"]
    L(lisa.outputs[0], setm.inputs["Geometry"])
    L(setm.outputs[0], saida.inputs[0])

    obj = link_new(nome, bpy.data.meshes.new(nome))
    obj.location = origem
    obj.modifiers.new("poca", "NODES").node_group = ng
    for b in blobs:
        b.parent = obj
    return obj


def blob(nome, x, y):
    e = empty(nome, (x, y, 0))
    e.scale = (0.001, 0.001, 0.0)
    return e


# --- poça da mesa: manchas que avançam da boca do copo até a borda direita
BOCA = COPO + Vector((R_BASE + H_COPO, 0, 0))   # onde fica a boca do copo deitado
B_MESA = [  # (x, y) na mesa, raios finais, atraso relativo (s), duração (s)
    (0.0, 0.24, 0.10, 0.08, 0.00, 0.35),
    (0.10, 0.17, 0.12, 0.10, 0.08, 0.40),
    (0.24, 0.17, 0.11, 0.10, 0.18, 0.45),
    (0.36, 0.12, 0.12, 0.09, 0.28, 0.50),
    (0.48, 0.16, 0.11, 0.10, 0.40, 0.50),
    (0.60, 0.13, 0.07, 0.09, 0.52, 0.40),
    (0.18, 0.04, 0.10, 0.08, 0.35, 0.60),
    (0.34, 0.28, 0.08, 0.06, 0.45, 0.55),
    (0.05, 0.27, 0.07, 0.05, 0.30, 0.50),
]
blobs_mesa = [blob(f"bm_{i}", x, y) for i, (x, y, *_r) in enumerate(B_MESA)]
CX_MESA = 0.12
poca_mesa = poca("poca_mesa", (CX_MESA, 0.06, MESA_Z + 0.0005), (2 * (MESA_X - 0.012 - CX_MESA), 0.66),
                 0.003, blobs_mesa, 0.0055)
for b in blobs_mesa:
    b.location.x -= CX_MESA
    b.location.y -= 0.06

# --- poça do chão
CHAO_C = Vector((0.82, 0.05, 0.0006))
B_CHAO = [(x * 1.25, y * 1.25, rx * 1.3, ry * 1.3) for x, y, rx, ry in (
    (0.0, 0.0, 0.16, 0.14), (0.14, -0.1, 0.12, 0.1), (-0.12, -0.13, 0.11, 0.09),
    (0.05, -0.27, 0.09, 0.08), (0.24, 0.06, 0.08, 0.07), (-0.05, 0.16, 0.08, 0.06),
)]
blobs_chao = [blob(f"bc_{i}", x, y) for i, (x, y, *_r) in enumerate(B_CHAO)]
poca_chao = poca("poca_chao", CHAO_C, (1.1, 1.1), 0.004, blobs_chao, 0.006)

# --- jorros (curvas com bevel crescendo ao longo do caminho)
def jorro(nome, pontos, raio):
    cu = bpy.data.curves.new(nome, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = raio
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(pontos) - 1)
    for p, (x, y, z, r) in zip(sp.points, pontos):
        p.co = (x, y, z, 1)
        p.radius = r
    sp.use_smooth = True
    o = link_new(nome, cu)
    o.data.materials.append(M["agua"])
    cu.bevel_factor_start = 0
    cu.bevel_factor_end = 0
    return o


def fator(o, frame, ini, fim):
    o.data.bevel_factor_start = ini
    o.data.bevel_factor_end = fim
    o.data.keyframe_insert("bevel_factor_start", frame=frame)
    o.data.keyframe_insert("bevel_factor_end", frame=frame)


BX = MESA_X + 0.005
pts_borda = [(BX - 0.02, 0.13, MESA_Z + 0.004, 1.0), (BX + 0.012, 0.13, MESA_Z - 0.005, 0.9),
             (BX + 0.03, 0.13, MESA_Z - 0.06, 0.7)]
for k in range(1, 9):
    z = MESA_Z - 0.06 - (MESA_Z - 0.06) * k / 8
    pts_borda.append((BX + 0.035 + 0.005 * k, 0.12 - 0.006 * k, max(z, 0.002), 0.6 - 0.02 * k))
fio_borda = jorro("fio_borda", pts_borda, 0.014)

# =================================================================== personagem
RAIZ0 = Vector((0.02, 0.66, 0.0))
raiz = empty("personagem", RAIZ0)

def caixa_redonda(e_xy=0.55, e_z=0.7, afunila=0.12):
    """Deforma uma esfera unitária numa caixa arredondada (superelipsoide), mais larga em cima."""
    def f(o):
        for v in o.data.vertices:
            x, y, z = v.co
            v.co.x = math.copysign(abs(x) ** e_xy, x) * (1 - afunila + afunila * (z + 1) / 2)
            v.co.y = math.copysign(abs(y) ** e_xy, y)
            v.co.z = math.copysign(abs(z) ** e_z, z)
    return f


# pernas, quadril e tênis
for s in (-1, 1):
    prim("cone", f"perna_{s}", M["calca"], (0.095 * s, 0, 0.42), (1, 1, 1), parent=raiz,
         radius1=0.07, radius2=0.09, depth=0.62)
    prim("torus", f"barra_{s}", M["calca"], (0.095 * s, 0, 0.13), (1, 1, 0.8), parent=raiz,
         major_radius=0.07, minor_radius=0.012)
    t = bevel(prim("sphere", f"tenis_{s}", M["tenis"], (0.1 * s, -0.05, 0.065), (0.075, 0.14, 0.06),
                   parent=raiz), 0.01)
    prim("sphere", f"sola_{s}", M["sola"], (0.1 * s, -0.05, 0.018), (0.08, 0.148, 0.02), parent=raiz,
         pre=caixa_redonda(0.4, 1.0, 0.0))
    prim("sphere", f"faixa_tenis_{s}", M["tenis_cor"], (0.1 * s + 0.07 * s, -0.04, 0.07),
         (0.008, 0.08, 0.025), parent=raiz)
prim("sphere", "quadril_calca", M["calca"], (0, 0, 0.7), (0.175, 0.13, 0.1), parent=raiz)

QUADRIL_Z = 0.74
quadril = empty("quadril", (0, 0, QUADRIL_Z), parent=raiz)   # pivô: inclinação e squash

# tronco do moletom: elipsoide afunilado
tronco = prim("sphere", "moletom", M["moletom"], (0, 0, 0.25), (0.205, 0.145, 0.29), parent=quadril,
              pre=caixa_redonda())
prim("sphere", "barra_moletom", M["moletom_escuro"], (0, 0, -0.02), (0.188, 0.135, 0.035), parent=quadril,
     pre=caixa_redonda(0.5, 0.9, 0.0))
bolso = bevel(prim("cube", "bolso", M["moletom_escuro"], (0, -0.142, 0.09), (0.11, 0.012, 0.06), parent=quadril), 0.012)
capuz = prim("torus", "capuz", M["moletom_escuro"], (0, 0.03, 0.5), (1.0, 0.9, 1.5), parent=quadril,
             major_radius=0.105, minor_radius=0.045)
capuz.rotation_euler.x = math.radians(-15)
prim("sphere", "capuz_costas", M["moletom"], (0, 0.13, 0.46), (0.13, 0.06, 0.1), parent=quadril)
for s in (-1, 1):
    prim("cyl", f"cordao_{s}", M["cordao"], (0.04 * s, -0.16, 0.38), (0.006, 0.006, 0.07), parent=quadril,
         rotation=(-12, 0, 0), vertices=10)
    prim("cyl", f"ponteira_{s}", M["metal"], (0.04 * s, -0.172, 0.31), (0.008, 0.008, 0.014), parent=quadril,
         vertices=10)
prim("cyl", "pescoco", M["pele"], (0, 0, 0.52), (0.058, 0.058, 0.06), parent=quadril)

# --------------------------------------------------------------- cabeça
pescoco = empty("pescoco_pivo", (0, 0, 0.53), parent=quadril)
cabeca = empty("cabeca", (0, 0, 0.2), parent=pescoco)        # centro da cabeça
RX, RY, RZ = 0.2, 0.185, 0.205
prim("sphere", "cranio", M["pele"], (0, 0, 0), (RX, RY, RZ), parent=cabeca, segments=48, ring_count=24)
# queixo levemente projetado
for s in (-1, 1):
    prim("sphere", f"orelha_{s}", M["pele"], (0.195 * s, 0.01, -0.005), (0.03, 0.04, 0.055), parent=cabeca)
    prim("sphere", f"bochecha_{s}", M["bochecha"], (0.12 * s, -0.135, -0.07), (0.04, 0.01, 0.025),
         parent=cabeca, rotation=(0, 0, 35 * s))


def superficie_y(x, z, folga=0.0025):
    """y (negativo, frente) na superfície do crânio elipsoidal."""
    t = 1 - (x / RX) ** 2 - (z / RZ) ** 2
    return -RY * math.sqrt(max(t, 0.0)) - folga


prim("sphere", "nariz", M["pele"], (0, superficie_y(0, -0.035) + 0.005, -0.035), (0.03, 0.032, 0.027),
     parent=cabeca)

# cabelo: calota + topete em mechas
def apaga(cond):
    def f(o):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if cond(v.co)], context="VERTS")
        bm.to_mesh(o.data)
        bm.free()
    return f


# remove frente-baixo (rosto) e parte de baixo
cal = prim("sphere", "cabelo_calota", M["cabelo"], (0, 0.015, 0.035), (RX * 1.06, RY * 1.08, RZ * 1.02),
           parent=cabeca, segments=48, ring_count=24,
           pre=apaga(lambda c: c.z < 0.05 + 0.6 * max(0.0, -c.y) or c.z < -0.25))
sol = cal.modifiers.new("espessura", "SOLIDIFY")
sol.thickness = 0.015
subsurf(cal, 1)
for i, (x, ang, comp) in enumerate(((-0.08, -20, 0.13), (-0.02, -5, 0.16), (0.05, 12, 0.15), (0.11, 28, 0.11))):
    mecha = prim("cone", f"mecha_{i}", M["cabelo"], (x, -0.08, 0.205), (1, 1, 1), parent=cabeca,
                 radius1=0.055, radius2=0.004, depth=comp, vertices=24)
    mecha.rotation_euler = (math.radians(-75), math.radians(ang), 0)
    mecha.scale = (1.0, 0.6, 1.0)
for s in (-1, 1):
    prim("sphere", f"costeleta_{s}", M["cabelo"], (0.185 * s, -0.03, 0.03), (0.025, 0.04, 0.06), parent=cabeca)

# olhos: esclera, íris/pupila num pivô que gira (olhar), pálpebra superior
olhos, olhares, palpebras, sobrancelhas = [], [], [], []
OLHO_X, OLHO_Z, OLHO_R = 0.072, 0.035, 0.047
for s in (-1, 1):
    cy = superficie_y(OLHO_X, OLHO_Z) + OLHO_R * 0.55
    centro = empty(f"olho_c_{s}", (OLHO_X * s, cy, OLHO_Z), parent=cabeca)
    olho = prim("sphere", f"esclera_{s}", M["olho"], (0, 0, 0), (OLHO_R, OLHO_R * 0.95, OLHO_R * 1.07),
                parent=centro)
    olhar = empty(f"olhar_{s}", (0, 0, 0), parent=centro)
    prim("sphere", f"iris_{s}", M["iris"], (0, -OLHO_R * 0.86, 0), (0.024, 0.012, 0.027), parent=olhar)
    prim("sphere", f"pupila_{s}", M["pupila"], (0, -OLHO_R * 0.99, 0), (0.014, 0.0065, 0.016), parent=olhar)
    prim("sphere", f"brilho_{s}", M["brilho"], (0.009, -OLHO_R * 1.13, 0.012), (0.006, 0.003, 0.006),
         parent=centro, segments=12, ring_count=6)
    # pálpebra: meia casca (metade de cima); rotação X controla abertura
    pal = prim("sphere", f"palpebra_{s}", M["pele"], (0, 0, 0), (OLHO_R * 1.05, OLHO_R * 1.13, OLHO_R * 1.13),
               parent=centro, segments=32, ring_count=16, pre=apaga(lambda c: c.z < -0.02))
    pal.modifiers.new("espessura", "SOLIDIFY").thickness = 0.004
    sob = prim("sphere", f"sobrancelha_{s}", M["cabelo"], (OLHO_X * s, superficie_y(OLHO_X, 0.11) + 0.002, 0.11),
               (0.045, 0.014, 0.013), parent=cabeca)
    olhos.append(centro)
    olhares.append(olhar)
    palpebras.append(pal)
    sobrancelhas.append(sob)

# boca: tiras (interior, dentes, língua) com shape keys de expressão
BOCA_Z = -0.1
BOCA_ESC = 1.35
FORMAS_BASE = {
    # u em [-1, 1] -> (x, topo, base) em metros, relativos ao centro da boca
    "neutra":  lambda u: (0.042 * u, 0.006 * u * u + 0.0018, 0.006 * u * u - 0.0018),
    "sorriso": lambda u: (0.06 * u, 0.016 * u * u - 0.004, 0.016 * u * u - 0.004 - 0.03 * (1 - u * u) ** 0.8),
    "O":       lambda u: (0.026 * u, 0.02 * (1 - u * u) ** 0.5, -0.032 * (1 - u * u) ** 0.5),
    "grito":   lambda u: (0.055 * u, 0.018 * (1 - u ** 4) ** 0.5, -0.06 * (1 - u ** 4) ** 0.5),
    "malicia": lambda u: (0.045 * u, 0.012 * (u + 1) ** 2 / 4 + 0.004 * u * u + 0.0015,
                          0.012 * (u + 1) ** 2 / 4 + 0.004 * u * u - 0.004 * (1 - u * u) - 0.0015),
    "ops":     lambda u: (0.05 * u, -0.004 * u * u + 0.003 * math.sin(3 * math.pi * u) + 0.008,
                          -0.004 * u * u + 0.003 * math.sin(3 * math.pi * u) - 0.008),
}


def tira_boca(nome, mat, recorte, avanco):
    FORMAS = {k: (lambda f: (lambda u: tuple(c * BOCA_ESC for c in f(u))))(f) for k, f in FORMAS_BASE.items()}
    """Malha em tira entre duas curvas; recorte(topo, base) -> (t, b) para dentes/língua."""
    K = 32
    us = [-1 + 2 * i / (K - 1) for i in range(K)]

    def pontos(forma):
        pts = []
        for u in us:
            x, t, b = FORMAS[forma](u)
            t, b = recorte(t, b)
            for z in (t, b):
                zz = BOCA_Z + z
                pts.append(Vector((x, superficie_y(x, zz) - avanco, zz)))
        return pts

    me = bpy.data.meshes.new(nome)
    base = pontos("neutra")
    faces = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(K - 1)]
    me.from_pydata([tuple(p) for p in base], [], faces)
    o = link_new(nome, me, cabeca)
    o.data.materials.append(mat)
    smooth(o)
    o.shape_key_add(name="Basis")
    for forma in FORMAS_BASE:
        if forma == "neutra":
            continue
        sk = o.shape_key_add(name=forma)
        for i, p in enumerate(pontos(forma)):
            sk.data[i].co = p
    return o


boca_partes = [
    tira_boca("boca_interior", M["boca"], lambda t, b: (t, b), 0.0),
    tira_boca("boca_dentes", M["dentes"], lambda t, b: (t, t - min(0.32 * (t - b), 0.011)), 0.0008),
    tira_boca("boca_lingua", M["lingua"], lambda t, b: (b + min(0.3 * (t - b), 0.013), b), 0.0008),
]

# gotas de suor (lágrima)
gotas = []
for i, s in enumerate((-1, 1, -1)):
    def lagrima(o):
        for v in o.data.vertices:
            if v.co.z > 0:
                v.co.z *= 1 + 1.4 * v.co.z
                v.co.x *= 1 - 0.8 * v.co.z
                v.co.y *= 1 - 0.8 * v.co.z
    g = prim("sphere", f"suor_{i}", M["agua"], (0.17 * s, -0.08, 0.12), (0.001,) * 3, parent=cabeca,
             segments=16, ring_count=10, pre=lagrima, aplicar=False)
    gotas.append((g, s))

# --------------------------------------------------------------- braços (armature + IK)
OMBRO = 0.45            # altura do ombro no espaço do quadril
L_BRACO, L_ANTE, L_MAO = 0.25, 0.24, 0.075
arm_data = bpy.data.armatures.new("rig_bracos")
rig = link_new("rig_bracos", arm_data, quadril)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for lado, s in (("e", -1), ("d", 1)):
    x0 = 0.19 * s
    pts = [x0, x0 + L_BRACO * s, x0 + (L_BRACO + L_ANTE) * s, x0 + (L_BRACO + L_ANTE + L_MAO) * s]
    pai = None
    for nome, a, b in (("braco", pts[0], pts[1]), ("ante", pts[1], pts[2]), ("mao", pts[2], pts[3])):
        eb = arm_data.edit_bones.new(f"{nome}_{lado}")
        eb.head = (a, 0, OMBRO)
        eb.tail = (b, 0, OMBRO)
        eb.roll = 0
        if pai:
            eb.parent = pai
            eb.use_connect = True
        pai = eb
bpy.ops.object.mode_set(mode="OBJECT")
bpy.context.view_layer.update()


def no_osso(obj, osso):
    obj.parent = rig
    obj.parent_type = "BONE"
    obj.parent_bone = osso
    return obj


def peca_osso(kind, nome, mat, osso, local, escala, rotacao=(0, 0, 0), **kw):
    """Cria uma peça já no espaço do osso (origem = cauda do osso; Y ao longo do osso)."""
    o = prim(kind, nome, mat, (0, 0, 0), escala, rotacao, **kw)
    no_osso(o, osso)
    o.location = local
    return o


def manga(lado, s):
    """Manga única (tubo) com pesos suaves no cotovelo: dobra sem emendas."""
    x0, xc = 0.17, 0.19 + L_BRACO          # do ombro (dentro do tronco) ao cotovelo
    x1 = 0.19 + L_BRACO + L_ANTE - 0.012   # até o punho
    aneis, lados = 36, 24
    verts, faces, pesos = [], [], []
    for i in range(aneis):
        x = x0 + (x1 - x0) * i / (aneis - 1)
        if x < xc:
            r = 0.064 - 0.008 * (x - x0) / (xc - x0)
        else:
            r = 0.056 - 0.01 * (x - xc) / (x1 - xc)
        r *= 1 + 0.05 * math.exp(-((x - xc) / 0.03) ** 2)       # volume no cotovelo
        w = min(1.0, max(0.0, (x - (xc - 0.045)) / 0.09))        # 0 = braço, 1 = antebraço
        for j in range(lados):
            a = j / lados * math.tau
            verts.append((x * s, r * math.cos(a), OMBRO + r * math.sin(a)))
            pesos.append(w)
    for i in range(aneis - 1):
        for j in range(lados):
            a, b = i * lados + j, i * lados + (j + 1) % lados
            faces.append((a, b, b + lados, a + lados) if s > 0 else (a + lados, b + lados, b, a))
    me = bpy.data.meshes.new(f"manga_{lado}")
    me.from_pydata(verts, [], faces)
    o = link_new(f"manga_{lado}", me, quadril)
    o.data.materials.append(M["moletom"])
    smooth(o)
    gb, ga = o.vertex_groups.new(name=f"braco_{lado}"), o.vertex_groups.new(name=f"ante_{lado}")
    for k, w in enumerate(pesos):
        if w < 1:
            gb.add([k], 1 - w, "REPLACE")
        if w > 0:
            ga.add([k], w, "REPLACE")
    o.modifiers.new("rig", "ARMATURE").object = rig
    subsurf(o, 1)
    return o


alvos, polos, dedos, miras = {}, {}, {}, {}
for lado, s in (("e", -1), ("d", 1)):
    manga(lado, s)
    peca_osso("torus", f"punho_{lado}", M["moletom_escuro"], f"ante_{lado}", (0, -0.018, 0), (1, 1, 1.6),
              (90, 0, 0), major_radius=0.043, minor_radius=0.009)
    prim("sphere", f"ombro_{lado}", M["moletom"], (0.19 * s, 0, OMBRO), (0.07, 0.07, 0.07), parent=quadril)
    # mão: palma achatada (normal = -Z do osso), 4 dedos de 2 falanges e polegar
    peca_osso("sphere", f"palma_{lado}", M["pele"], f"mao_{lado}", (0, -0.035, 0), (0.042, 0.048, 0.02))
    frente = -1 if s < 0 else 1   # lado do polegar no eixo X do osso (frente do corpo)
    dedos[lado] = []
    for k, dx in enumerate((0.027, 0.009, -0.009, -0.027)):
        comp = (0.032, 0.036, 0.034, 0.026)[k]
        p1 = empty(f"dedo_{lado}_{k}", (0, 0, 0))
        no_osso(p1, f"mao_{lado}")
        p1.location = (dx * frente, -0.005, 0)
        p1.rotation_mode = "XYZ"
        prim("cyl", f"falange1_{lado}_{k}", M["pele"], (0, comp / 2, 0), (0.0115, 0.0115, comp / 2 + 0.004),
             rotation=(-90, 0, 0), parent=p1, vertices=14)
        prim("sphere", f"junta_{lado}_{k}", M["pele"], (0, comp, 0), (0.0115,) * 3, parent=p1,
             segments=14, ring_count=8)
        p2 = empty(f"dedo2_{lado}_{k}", (0, comp, 0), parent=p1)
        p2.rotation_mode = "XYZ"
        prim("cyl", f"falange2_{lado}_{k}", M["pele"], (0, comp * 0.4, 0), (0.011, 0.011, comp * 0.42),
             rotation=(-90, 0, 0), parent=p2, vertices=14)
        prim("sphere", f"ponta_{lado}_{k}", M["pele"], (0, comp * 0.82, 0), (0.011,) * 3, parent=p2,
             segments=14, ring_count=8)
        dedos[lado].append((p1, p2))
    pol = empty(f"polegar_{lado}", (0, 0, 0))
    no_osso(pol, f"mao_{lado}")
    pol.location = (0.036 * frente, -0.05, -0.006)
    pol.rotation_mode = "XYZ"
    pol.rotation_euler = (0, 0, math.radians(-35 * frente))
    prim("cyl", f"polegar_m_{lado}", M["pele"], (0, 0.02, 0), (0.013, 0.013, 0.024), rotation=(-90, 0, 0),
         parent=pol, vertices=14)
    prim("sphere", f"polegar_p_{lado}", M["pele"], (0, 0.043, 0), (0.013,) * 3, parent=pol)
    dedos[lado].append((pol, None))

    alvo = empty(f"alvo_mao_{lado}", (0.3 * s, -0.05, 0.75), parent=raiz)
    polo = empty(f"polo_cotovelo_{lado}", (0.6 * s, 0.35, 0.45), parent=quadril)
    pb = rig.pose.bones[f"ante_{lado}"]
    ik = pb.constraints.new("IK")
    ik.target = alvo
    ik.pole_target = polo
    ik.pole_angle = math.radians(-90 if s > 0 else -90)
    ik.chain_count = 2
    alvos[lado], polos[lado] = alvo, polo
    rig.pose.bones[f"mao_{lado}"].rotation_mode = "XYZ"
    # mira: quando ativa, a mão aponta (eixo Y do osso) para este empty
    mira_e = empty(f"mira_mao_{lado}", (0.5 * s, -0.4, 0.8), parent=raiz)
    dt = rig.pose.bones[f"mao_{lado}"].constraints.new("DAMPED_TRACK")
    dt.target = mira_e
    dt.track_axis = "TRACK_Y"
    dt.influence = 0.0
    miras[lado] = (mira_e, dt)

# =================================================================== pano
pano_pivo = empty("pano_pivo", (0, 0, 3.5))
bpy.ops.mesh.primitive_grid_add(x_subdivisions=34, y_subdivisions=26, size=1)
pano = bpy.context.active_object
pano.name = "pano"
pano.scale = (0.34, 0.26, 1)
bpy.ops.object.transform_apply(scale=True)
pano.parent = pano_pivo
pano.data.materials.append(M["pano"])
smooth(pano)
tx = bpy.data.textures.new("rugas", "CLOUDS")
tx.noise_scale = 0.08
dsp = pano.modifiers.new("rugas", "DISPLACE")
dsp.texture = tx
dsp.strength = 0.012
dsp.texture_coords = "GLOBAL"
dob = pano.modifiers.new("dobra", "SIMPLE_DEFORM")
dob.deform_method = "BEND"
dob.deform_axis = "Y"
dob.angle = 0
pano.modifiers.new("espessura", "SOLIDIFY").thickness = 0.006
subsurf(pano, 1)
pano.color = (0, 0, 0, 1)   # R = umidade

# =================================================================== ANIMAÇÃO
# Tempos (s) amarrados às palavras da narração.
t_tranq = W("tudo")
t_ate = W("até")
t_arromb = W("arrombado")
t_decidiu = W("decidiu")
t_derrubar = W("derrubar")
t_porra = W("porra")
t_copo = W("copo")
t_calma = W("calma")
t_ninguem = W("ninguém")
t_panico = W("pânico")
t_pano = W("pano")
t_cena = W("cena")
t_salva = W("salva")
t_roteiro = W("roteiro")
t_ja = W("já")
t_chao = W("chão")
t_outra = W("outra")
t_historia = W("história")
t_fim = TOTAL / FPS
t_contato = t_derrubar + 0.12        # o dedo encosta no copo durante "derrubar"

# --------------------------------------------------------------- expressões
def expressao(seg, boca=None, sob=(0.0, 0.0), palp=-62.0, olho=1.0, peso=1.0):
    """boca: nome da shape key (None = neutra); sob = (altura, inclinação°); palp = rotação da pálpebra."""
    fr = F(seg)
    for parte in boca_partes:
        for kb in parte.data.shape_keys.key_blocks[1:]:
            kb.value = peso if kb.name == boca else 0.0
            kb.keyframe_insert("value", frame=fr)
    for so, s in zip(sobrancelhas, (-1, 1)):
        so.location.z = 0.11 + sob[0]
        so.location.y = superficie_y(OLHO_X, 0.11 + sob[0]) + 0.002
        so.rotation_euler = (0, math.radians(-sob[1] * s), 0)
        so.keyframe_insert("location", frame=fr)
        so.keyframe_insert("rotation_euler", frame=fr)
    for p in palpebras:
        rot(p, fr, palp)
    for o in olhos:
        scl(o, fr, olho)


def olhar(seg, x=0.0, z=0.0):
    """Gira as íris: x>0 olha para a direita da tela, z>0 para cima (graus)."""
    for o in olhares:
        rot(o, F(seg), z, 0, -x)


def piscar(seg, aberta):
    for p in palpebras:
        fr = F(seg)
        rot(p, fr - 2, aberta)
        rot(p, fr, 12)
        rot(p, fr + 3, aberta)


ABERTO, SONOLENTO, ARREGALADO = -62.0, -25.0, -88.0
expressao(0, "malicia", (0.0, 4), SONOLENTO, peso=0.4)
olhar(0, -12, -5)
expressao(t_ate, "malicia", (0.01, 8), SONOLENTO, peso=0.5)
olhar(t_ate - 0.2, -12, -5)
olhar(t_ate + 0.1, 20, -4)                # olha de lado para a câmera...
expressao(t_arromb, "malicia", (-0.006, 14), -30, peso=1.0)   # ...com cara de arte
olhar(t_decidiu - 0.1, 20, -4)
olhar(t_decidiu + 0.15, -35, -22)         # mira o copo
expressao(t_derrubar - 0.1, "malicia", (-0.008, 16), -30, peso=1.0)
expressao(t_contato + 0.15, "O", (0.02, -6), ABERTO, peso=0.6)
olhar(t_contato + 0.1, -35, -22)
olhar(t_contato + 0.35, 10, -28)          # acompanha a água escorrendo
expressao(t_porra, "O", (0.035, -10), ARREGALADO, 1.2, peso=1.0)
expressao(t_copo, "grito", (0.04, -14), ARREGALADO, 1.25)
expressao(t_panico + 0.3, "grito", (0.04, -14), ARREGALADO, 1.25)
olhar(t_calma, 0, 0)
olhar(t_panico + 0.2, 0, 0)
olhar(t_pano - 0.05, 8, 25)               # olha o pano chegando
expressao(t_pano + 0.1, "O", (0.04, -4), ARREGALADO, 1.15, peso=0.7)
olhar(t_pano + 0.45, 18, -25)             # pano pousou
expressao(t_cena - 0.05, "sorriso", (0.02, 6), ABERTO, 1.0, peso=0.6)
olhar(t_salva, 15, -28)
expressao(t_salva + 0.2, "sorriso", (0.015, 6), ABERTO, 1.0, peso=1.0)
olhar(t_roteiro, 15, -28)
olhar(t_roteiro + 0.35, -8, 2)            # orgulhoso para a câmera
expressao(t_roteiro + 0.5, "sorriso", (0.03, 4), ABERTO, 1.0, peso=1.0)
expressao(t_ja + 0.05, "sorriso", (0.03, 4), ABERTO, 1.0, peso=1.0)
olhar(t_ja, -8, 2)
olhar(t_chao - 0.15, 30, -30)             # olha a poça no chão
expressao(t_chao + 0.05, "O", (0.03, -6), ABERTO, 1.1, peso=0.5)
expressao(t_outra, "ops", (0.01, -14), -40, 1.0)
olhar(t_historia, 30, -30)
olhar(t_historia + 0.3, -6, -4)           # volta para a câmera, sem graça
expressao(t_historia + 0.35, "ops", (0.015, -18), -36, 1.0)
piscar(0.35, SONOLENTO)
piscar(t_ja - 0.2, ABERTO)

# --------------------------------------------------------------- corpo / cabeça
loc(raiz, 1, *RAIZ0)
rot(quadril, 1, 6, 0, 0)
rot(pescoco, 1, 0, 0, 0)
# balanço tranquilo (cantarolando)
for i, t in enumerate((0.0, 0.45, 0.9, 1.35, 1.8)):
    rot(pescoco, F(t), 4, 6 * (1 if i % 2 else -1), 0)
    rot(quadril, F(t), 7, 2.5 * (-1 if i % 2 else 1), 0)
rot(pescoco, F(t_decidiu), -4, 10, 0)              # inclina a cabeça para a câmera
rot(quadril, F(t_decidiu), 8, 0, 0)
rot(quadril, F(t_derrubar), 18, 0, -8)             # inclina para alcançar o copo
rot(pescoco, F(t_derrubar), 10, 0, 6)
rot(quadril, F(t_contato + 0.1), 18, 0, -8)
# susto: tronco estica
scl(quadril, F(t_contato + 0.2), 1.0)
scl(quadril, F(t_porra), 0.95, 0.95, 1.08)
rot(quadril, F(t_porra), 2, 0, 0)
rot(pescoco, F(t_porra), -6, 0, 0)
scl(quadril, F(t_copo), 1.0)

# pânico: mãos na cabeça + pulinhos + cabeça tremendo
PULOS = [t_calma + 0.05, t_ninguem + 0.25, t_panico - 0.05]
loc(raiz, F(PULOS[0]) - 3, *RAIZ0)
for t0 in PULOS:
    f0 = F(t0)
    scl(quadril, f0, 1.08, 1.08, 0.9)
    scl(quadril, f0 + 3, 0.94, 0.94, 1.1)
    loc(raiz, f0 + 1, *RAIZ0)
    loc(raiz, f0 + 5, *(RAIZ0 + Vector((0, 0, 0.13))))
    loc(raiz, f0 + 9, *RAIZ0)
    scl(quadril, f0 + 9, 1.06, 1.06, 0.93)
scl(quadril, F(PULOS[-1]) + 12, 1.0)
fr = F(t_calma)
i = 0
while fr <= F(t_panico + 0.45):
    rot(pescoco, fr, -6, 8 * (1 if i % 2 else -1), 14 * (1 if i % 2 else -1))
    rot(quadril, fr, 2, 0, 4 * (-1 if i % 2 else 1))
    fr += 3
    i += 1
for k, (g, s) in enumerate(gotas):
    for j, t in enumerate((t_calma + 0.1, t_ninguem + 0.3, t_panico)):
        a = F(t) + 2 * k
        scl(g, a - 1, 0.001)
        loc(g, a - 1, 0.17 * s, -0.08, 0.12)
        scl(g, a, 0.014, 0.014, 0.018)
        loc(g, a + 8, 0.34 * s, -0.12, 0.3)
        scl(g, a + 9, 0.001)

# congela olhando o pano; depois inclina para esfregar
rot(pescoco, F(t_pano), -16, 0, 4)
rot(quadril, F(t_pano), 0, 0, 0)
rot(pescoco, F(t_pano + 0.45), 14, 0, -4)
rot(quadril, F(t_cena), 14, 0, 4)
for i, t in enumerate((t_salva, t_salva + 0.3, t_salva + 0.6, t_roteiro + 0.25)):
    rot(quadril, F(t), 15, 0, 6 if i % 2 else -2)
rot(quadril, F(t_roteiro + 0.55), 3, 0, 0)       # endireita orgulhoso
rot(pescoco, F(t_roteiro + 0.55), -6, 0, 0)
rot(pescoco, F(t_ja + 0.05), -6, 0, 0)
rot(quadril, F(t_ja + 0.05), 3, 0, 0)
rot(quadril, F(t_chao), 22, 0, -14)              # debruça para ver o chão
rot(pescoco, F(t_chao), 22, 0, -16)
rot(quadril, F(t_historia + 0.3), 18, 0, -10)
rot(pescoco, F(t_historia + 0.3), 6, -6, -8)
rot(quadril, F(t_fim), 18, 0, -10)

# --------------------------------------------------------------- mãos (alvos IK, em coordenadas da raiz)
def alvo(lado, seg, x, y, z):
    loc(alvos[lado], F(seg), x, y, z)


def polo(lado, seg, x, y, z):
    loc(polos[lado], F(seg), x, y, z)


def mao(lado, seg, rx=0.0, ry=0.0, rz=0.0):
    pb = rig.pose.bones[f"mao_{lado}"]
    pb.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
    pb.keyframe_insert("rotation_euler", frame=F(seg))


def dedos_pose(lado, seg, curvas, polegar=0.0):
    """curvas: 4 ângulos (indicador..mínimo), em graus, positivos fecham a mão."""
    fr = F(seg)
    for (p1, p2), c in zip(dedos[lado][:4], curvas):
        rot(p1, fr, -c * 0.8)
        rot(p2, fr, -c * 1.0)
    pol, _ = dedos[lado][4]
    frente = -1 if lado == "e" else 1
    rot(pol, fr, -polegar, 0, -35 * frente)


def rel(p):
    """Mundo -> espaço da raiz (a raiz não gira; só translada)."""
    return Vector(p) - RAIZ0


Y_BORDA = MESA_Y - RAIZ0.y      # borda de trás da mesa, no espaço da raiz
APOIO_E = (-0.24, Y_BORDA - 0.07, MESA_Z + 0.04)
APOIO_D = (0.24, Y_BORDA - 0.07, MESA_Z + 0.04)
RELAX = (35, 35, 40, 45)
# mãos apoiadas na mesa; dedos tamborilando
for lado, pos_ in (("e", APOIO_E), ("d", APOIO_D)):
    alvo(lado, 0, *pos_)
    s = -1 if lado == "e" else 1
    polo(lado, 0, 0.32 * s, 0.7, 0.25)
    mao(lado, 0, 0, 0, 0)
for i, t in enumerate((0.0, 0.18, 0.36, 0.54, 0.72, 0.9, 1.08)):
    dedos_pose("d", t, [RELAX[k] + (25 if (i + k) % 4 == 0 else 0) for k in range(4)], 10)
dedos_pose("e", 0, RELAX, 10)
dedos_pose("d", t_ate, RELAX, 10)

# "decidiu": a mão esquerda sobe e o indicador estica (gesto de gato empurrando o copo)
topo_copo = rel(COPO + Vector((-R_BOCA - 0.01, 0, H_COPO - 0.03)))
alvo("e", t_arromb, *APOIO_E)
dedos_pose("e", t_arromb, RELAX, 10)
def mira(lado, seg, influencia, ponto=None):
    m, dt = miras[lado]
    if ponto is not None:
        loc(m, F(seg), *ponto)
    key(dt, "influence", F(seg), influencia)


# Ponto de contato: lado esquerdo do copo, perto da boca. O indicador estendido
# fica a ~0,14 m do punho, ao longo da direção de aproximação.
CONTATO = rel(COPO + Vector((-R_BOCA + 0.004, -0.01, H_COPO - 0.025)))
DIR = Vector((0.85, 0.2, -0.5)).normalized()
DEDO = 0.125
mira("e", t_arromb, 0.0, CONTATO + DIR * 0.3)
alvo("e", t_decidiu + 0.1, *(CONTATO - DIR * (DEDO + 0.1) + Vector((0, -0.02, 0.06))))
dedos_pose("e", t_decidiu + 0.1, (0, 85, 90, 90), 60)
mira("e", t_decidiu + 0.1, 1.0, CONTATO + DIR * 0.3)
alvo("e", t_derrubar - 0.05, *(CONTATO - DIR * (DEDO + 0.06)))   # hesita...
alvo("e", t_contato, *(CONTATO - DIR * DEDO))                    # encosta
alvo("e", t_contato + 0.14, *(CONTATO - DIR * DEDO + Vector((0.06, 0.0, -0.005))))   # empurra
mira("e", t_contato + 0.14, 1.0, CONTATO + DIR * 0.3 + Vector((0.06, 0, 0)))
dedos_pose("e", t_contato + 0.14, (0, 85, 90, 90), 60)
mira("e", t_porra - 0.05, 0.0)
# susto: recolhe a mão
for lado, s in (("e", -1), ("d", 1)):
    alvo(lado, t_porra, 0.3 * s, -0.22, 1.28)
    dedos_pose(lado, t_porra, (0, -5, -5, -10), 0)
    mao(lado, t_porra, -60, 0, 0)
    polo(lado, t_porra, 0.5 * s, -0.1, -0.4)

# pânico: mãos na cabeça, depois braços sacudindo
CAB = Vector((0, 0, QUADRIL_Z + 0.53 + 0.2))   # centro da cabeça no espaço da raiz (sem inclinação)
alvo("e", t_calma, *(CAB + Vector((-0.2, 0.02, 0.06))))
alvo("d", t_calma, *(CAB + Vector((0.2, 0.02, 0.06))))
polo("e", t_calma, -0.9, -0.1, 0.6)
polo("d", t_calma, 0.9, -0.1, 0.6)
mao("e", t_calma, 0, 70, 0)
mao("d", t_calma, 0, -70, 0)
dedos_pose("e", t_calma, (20, 20, 20, 20), 10)
dedos_pose("d", t_calma, (20, 20, 20, 20), 10)
alvo("e", t_ninguem, *(CAB + Vector((-0.2, 0.02, 0.06))))
alvo("d", t_ninguem, *(CAB + Vector((0.2, 0.02, 0.06))))
fr, i = F(t_ninguem) + 3, 0
while fr < F(t_panico + 0.4):
    up = i % 2 == 0
    alvo_e = Vector((-0.5, -0.1, 1.55 if up else 1.25))
    alvo_d = Vector((0.5, -0.1, 1.25 if up else 1.55))
    loc(alvos["e"], fr, *alvo_e)
    loc(alvos["d"], fr, *alvo_d)
    fr += 3
    i += 1
for lado in ("e", "d"):
    mao(lado, t_panico + 0.4, 0, 0, 0)
    dedos_pose(lado, t_panico + 0.3, (0, 0, 0, 0), 0)
    polo(lado, t_panico + 0.4, 0.5 * (-1 if lado == "e" else 1), 0.5, 0.2)

# pano cai do alto; a mão direita o agarra e esfrega a mesa
PANO_POUSO = Vector((0.34, 0.02, MESA_Z + 0.008))
loc(pano_pivo, 1, 0.4, -0.1, 3.4)
loc(pano_pivo, F(t_pano) - 1, 0.4, -0.1, 3.4)
loc(pano_pivo, F(t_pano), 0.42, -0.05, 2.1)
rot(pano_pivo, F(t_pano), 25, -30, 40)
key(dob, "angle", F(t_pano), math.radians(-150))
loc(pano_pivo, F(t_pano + 0.2), 0.38, 0.0, 1.2)
rot(pano_pivo, F(t_pano + 0.2), -10, 15, 10)
key(dob, "angle", F(t_pano + 0.2), math.radians(120))
loc(pano_pivo, F(t_pano + 0.36), *PANO_POUSO)
rot(pano_pivo, F(t_pano + 0.36), 0, 0, -8)
key(dob, "angle", F(t_pano + 0.36), math.radians(-25))
scl(pano_pivo, F(t_pano + 0.36), 1.0)
scl(pano_pivo, F(t_pano + 0.42), 1.06, 1.06, 0.6)
key(dob, "angle", F(t_pano + 0.45), 0.0)
scl(pano_pivo, F(t_pano + 0.5), 1.0)
loc(pano_pivo, F(t_pano + 0.5), *PANO_POUSO)

# braços baixam enquanto olha o pano
alvo("e", t_pano + 0.3, *APOIO_E)
alvo("d", t_pano + 0.3, 0.33, -0.25, 0.95)
dedos_pose("e", t_pano + 0.3, RELAX, 10)
dedos_pose("d", t_pano + 0.3, (10, 10, 10, 10), 20)
polo("e", t_pano + 0.3, -0.32, 0.7, 0.25)
polo("d", t_pano + 0.3, 0.4, 0.7, 0.25)
# agarra
GRIP = (55, 60, 65, 70)
pega = rel(PANO_POUSO) + Vector((0.0, 0.03, 0.06))
alvo("d", t_cena - 0.1, *pega)
dedos_pose("d", t_cena - 0.1, (10, 10, 10, 10), 20)
dedos_pose("d", t_cena + 0.05, GRIP, 50)
mao("d", t_cena - 0.1, 0, 0, 0)
# esfrega: caminho do pano por cima da poça (ida e volta)
ESF = [(t_cena + 0.05, 0.34, 0.02), (t_cena + 0.3, 0.12, 0.08), (t_salva, 0.5, 0.18),
       (t_salva + 0.3, 0.05, 0.14), (t_salva + 0.55, 0.45, 0.08), (t_roteiro, 0.18, 0.2),
       (t_roteiro + 0.25, 0.52, 0.12)]
OFF_PANO = Vector((0.0, 0.03, 0.06))
for t, x, y in ESF:
    p = Vector((x, y, MESA_Z + 0.008))
    loc(pano_pivo, F(t), *p)
    alvo("d", t, *(rel(p) + OFF_PANO))
    dedos_pose("d", t, GRIP, 50)
    rot(pano_pivo, F(t), 0, 0, -8 + 10 * math.sin(t * 9))
key(pano, "color", F(t_cena), (0, 0, 0, 1))
key(pano, "color", F(t_roteiro + 0.3), (1, 0, 0, 1))
# ergue o pano, orgulhoso (como troféu), e pinga
t_trof = t_roteiro + 0.6
erguido = Vector((0.42, -0.05, 1.32))
loc(pano_pivo, F(t_trof), *erguido)
rot(pano_pivo, F(t_trof), 80, 0, 10)
key(dob, "angle", F(t_trof - 0.15), 0.0)
key(dob, "angle", F(t_trof), math.radians(70))
alvo("d", t_trof, *(rel(erguido) + Vector((-0.02, 0.0, 0.1))))
polo("d", t_trof, 0.8, 0.2, 0.0)
for t in (t_ja + 0.1, t_fim):
    loc(pano_pivo, F(t), *erguido)
    alvo("d", t, *(rel(erguido) + Vector((-0.02, 0.0, 0.1))))
# esquerda: apoio na mesa para debruçar
alvo("e", t_chao - 0.1, -0.15, Y_BORDA - 0.12, MESA_Z + 0.03)
dedos_pose("e", t_chao - 0.1, RELAX, 10)
alvo("e", t_fim, -0.15, Y_BORDA - 0.12, MESA_Z + 0.03)
# ombros "ops"
alvo("d", t_historia + 0.3, *(rel(erguido) + Vector((-0.04, 0.02, 0.04))))

# --------------------------------------------------------------- copo e água
loc(pivo_copo, 1, *pivo_copo.location)
rot(pivo_copo, F(t_contato), 0, 0, 0)
rot(pivo_copo, F(t_contato + 0.2), 0, 60, 0)
rot(pivo_copo, F(t_contato + 0.3), 0, 98, 0)      # bate na mesa
rot(pivo_copo, F(t_contato + 0.38), 0, 88, 0)     # quica
rot(pivo_copo, F(t_contato + 0.48), 0, 95.5, 0)
rot(pivo_copo, F(t_contato + 0.6), 0, 94, 0)
scl(agua_copo, F(t_contato + 0.15), 1.0)
scl(agua_copo, F(t_contato + 0.5), 1.0, 1.0, 0.25)
scl(agua_copo, F(t_contato + 0.9), 1.0, 1.0, 0.05)

# jorro da boca do copo até a mesa (curto)
boca_deitado = COPO + Vector((R_BASE + H_COPO, 0, 0.055))
jb = jorro("jorro_copo", [(boca_deitado.x - 0.02, boca_deitado.y, boca_deitado.z, 1.0),
                          (boca_deitado.x + 0.05, boca_deitado.y - 0.01, boca_deitado.z - 0.02, 0.9),
                          (boca_deitado.x + 0.1, boca_deitado.y - 0.02, MESA_Z + 0.006, 0.7)], 0.02)
fator(jb, F(t_contato + 0.22), 0, 0)
fator(jb, F(t_contato + 0.34), 0, 1)
fator(jb, F(t_contato + 0.6), 0, 1)
fator(jb, F(t_contato + 0.85), 1, 1)

# poça da mesa avança
T0 = t_contato + 0.28
for b, (x, y, rx, ry, atraso, dur) in zip(blobs_mesa, B_MESA):
    a = F(T0 + atraso)
    scl(b, 1, 0.001, 0.001, 0)
    scl(b, a, rx * 0.3, ry * 0.3, 0)
    scl(b, a + 2, rx * 0.5, ry * 0.5, 1.0)
    scl(b, F(T0 + atraso + dur * 0.7), rx * 1.08, ry * 1.06, 1.0)
    scl(b, F(T0 + atraso + dur), rx, ry, 1.0)

# respingos ao bater
for i, (vx, vy, vz) in enumerate(((0.5, -0.4, 1.0), (0.8, 0.3, 0.8), (0.3, -0.7, 1.2), (0.9, -0.2, 0.6))):
    gt = prim("sphere", f"respingo_{i}", M["agua"], (0, 0, 0), (0.001,) * 3, segments=12, ring_count=8,
              aplicar=False)
    p0 = boca_deitado + Vector((0.04, 0, -0.03))
    a = F(t_contato + 0.3)
    for k in range(0, 9):
        t = k / FPS
        p = p0 + Vector((vx, vy, vz)) * t + Vector((0, 0, -4.9 * t * t))
        loc(gt, a + k, *p)
    scl(gt, a - 1, 0.001)
    scl(gt, a, 0.009)
    scl(gt, a + 8, 0.008)
    scl(gt, a + 9, 0.001)

# escorre pela borda até o chão
t_borda = T0 + 0.6
fator(fio_borda, F(t_borda), 0, 0)
fator(fio_borda, F(t_borda + 0.35), 0, 1)
fator(fio_borda, F(t_roteiro - 0.2), 0, 1)
fator(fio_borda, F(t_roteiro + 0.3), 0.95, 1)   # some quando o pano seca a borda
# poça do chão cresce
TC = t_borda + 0.3
for k, (b, (x, y, rx, ry)) in enumerate(zip(blobs_chao, B_CHAO)):
    a = F(TC + 0.15 * k)
    scl(b, 1, 0.001, 0.001, 0)
    scl(b, a, rx * 0.3, ry * 0.3, 0)
    scl(b, a + 2, rx * 0.4, ry * 0.4, 1.0)
    scl(b, F(TC + 0.15 * k + 1.4), rx, ry, 1.0)

# pano absorve: cada mancha some quando o pano passa por cima
def passagem(x):
    """Primeiro instante em que o caminho do pano passa perto de x."""
    for (ta, xa, _), (tb, xb, _) in zip(ESF, ESF[1:]):
        if min(xa, xb) - 0.08 <= x <= max(xa, xb) + 0.08:
            return tb
    return ESF[-1][0]

for b, (x, y, rx, ry, *_r) in zip(blobs_mesa, B_MESA):
    t = passagem(x)
    scl(b, F(t) - 3, rx, ry, 1.0)
    scl(b, F(t) + 4, rx * 0.5, ry * 0.5, 0.0)
    scl(b, F(t) + 5, 0.001, 0.001, 0.0)

# gotas finais pingando da borda na poça do chão (com ondinhas)
for i, t in enumerate((t_chao + 0.1, t_historia + 0.1)):
    gt = prim("sphere", f"pingo_{i}", M["agua"], (BX + 0.04, 0.08, MESA_Z - 0.02), (0.001,) * 3,
              segments=12, ring_count=8, aplicar=False)
    a = F(t)
    scl(gt, a - 6, 0.001)
    scl(gt, a - 5, 0.008, 0.008, 0.011)
    loc(gt, a - 5, BX + 0.04, 0.08, MESA_Z - 0.02)
    queda = round(math.sqrt(2 * MESA_Z / 9.8) * FPS)
    for k in range(queda + 1):
        tt = k / FPS
        loc(gt, a + k, BX + 0.04, 0.08, MESA_Z - 0.02 - 4.9 * tt * tt)
    scl(gt, a + queda, 0.008, 0.008, 0.013)
    scl(gt, a + queda + 1, 0.001)
    ond = prim("torus", f"ondinha_{i}", M["agua"], (BX + 0.04, 0.08, 0.004), (0.001, 0.001, 0.3),
               major_radius=1.0, minor_radius=0.05, aplicar=False)
    scl(ond, a + queda, 0.001, 0.001, 0.3)
    scl(ond, a + queda + 1, 0.02, 0.02, 0.3)
    scl(ond, a + queda + 10, 0.09, 0.09, 0.15)
    scl(ond, a + queda + 11, 0.001, 0.001, 0.1)

# =================================================================== câmera
alvo_cam = empty("alvo_camera")
cam_data = bpy.data.cameras.new("camera")
cam_data.lens = 40
cam_data.dof.use_dof = True
cam_data.dof.aperture_fstop = 4.0
cam = link_new("camera", cam_data)
scene.camera = cam
tc = cam.constraints.new("TRACK_TO")
tc.target = alvo_cam
tc.track_axis = "TRACK_NEGATIVE_Z"
tc.up_axis = "UP_Y"
foco = empty("foco_camera")
cam_data.dof.focus_object = foco


def camera(seg, posicao, alvo_, foco_=None):
    fr = F(seg)
    loc(cam, fr, *posicao)
    loc(alvo_cam, fr, *alvo_)
    loc(foco, fr, *(foco_ or alvo_))


CAB_MUNDO = RAIZ0 + CAB
camera(0, (0.2, -2.75, 1.65), (0.08, 0.25, 1.0), CAB_MUNDO)
camera(t_decidiu, (0.05, -2.45, 1.6), (-0.05, 0.25, 1.0), CAB_MUNDO)
camera(t_contato, (-0.05, -2.1, 1.5), (-0.1, 0.2, 0.95), COPO + Vector((0, 0, 0.1)))
camera(t_contato + 0.35, (0.0, -2.2, 1.55), (0.0, 0.2, 0.95), COPO + Vector((0.15, 0, 0.1)))
camera(t_calma, (0.05, -2.3, 1.62), (0.05, 0.3, 1.1), CAB_MUNDO)
camera(t_panico + 0.3, (0.12, -2.15, 1.62), (0.08, 0.3, 1.12), CAB_MUNDO)
camera(t_pano, (0.25, -2.6, 1.7), (0.2, 0.2, 1.05), PANO_POUSO)
camera(t_salva, (0.25, -2.4, 1.72), (0.22, 0.15, 0.95), PANO_POUSO + Vector((0, 0.2, 0.2)))
camera(t_roteiro + 0.4, (0.25, -2.45, 1.72), (0.22, 0.2, 1.0), CAB_MUNDO)
camera(t_ja + 0.1, (0.35, -2.55, 1.7), (0.3, 0.2, 0.95), CAB_MUNDO)
camera(t_chao + 0.1, (0.5, -2.85, 2.05), (0.55, 0.1, 0.44), CHAO_C)
camera(t_fim, (0.5, -2.95, 2.07), (0.55, 0.1, 0.46), CHAO_C)
for t, lente in ((0, 40), (t_ja + 0.1, 40), (t_chao + 0.1, 35)):
    cam_data.lens = lente
    cam_data.keyframe_insert("lens", frame=F(t))
# tremidinha de câmera quando o copo bate
cam_shake = empty("tremor", parent=None)
cam.parent = cam_shake
for k, d in enumerate((0.0, 0.012, -0.01, 0.007, -0.004, 0.0)):
    loc(cam_shake, F(t_contato + 0.3) + k, 0, 0, d)

# =================================================================== luzes
mundo = bpy.data.worlds.new("mundo")
mundo.use_nodes = True
bg = mundo.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.55, 0.68, 0.85, 1)
bg.inputs["Strength"].default_value = 0.3
scene.world = mundo


def luz(nome, tipo, energia, cor, pos, mira, tamanho=1.0):
    ld = bpy.data.lights.new(nome, tipo)
    ld.energy = energia
    ld.color = cor
    if tipo == "AREA":
        ld.shape = "DISK"
        ld.size = tamanho
    elif tipo == "SUN":
        ld.angle = math.radians(tamanho)
    else:
        ld.shadow_soft_size = tamanho
    o = link_new(nome, ld)
    o.location = pos
    d = Vector(mira) - Vector(pos)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return o


luz("chave", "AREA", 260, (1.0, 0.9, 0.78), (-1.6, -2.2, 2.8), (0, 0.3, 0.9), 1.6)
luz("preenchimento", "AREA", 70, (0.7, 0.82, 1.0), (2.2, -1.6, 1.6), (0, 0.3, 0.9), 2.5)
recorte = luz("contra", "SPOT", 380, (1.0, 0.8, 0.55), (0.5, 1.45, 2.4), (0, 0.66, 1.25), 0.15)
recorte.data.spot_size = math.radians(45)
recorte.data.spot_blend = 0.6

# =================================================================== render
scene.frame_start, scene.frame_end = 1, TOTAL
scene.render.fps = FPS
scene.render.resolution_x = args.res
scene.render.resolution_y = round(args.res * 16 / 9 / 2) * 2
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.engine = "BLENDER_EEVEE"
ee = scene.eevee
ee.taa_render_samples = args.samples
ee.use_shadows = True
ee.use_raytracing = True
ee.ray_tracing_options.resolution_scale = "2"
ee.use_fast_gi = True
ee.fast_gi_distance = 0.6
scene.render.film_transparent = False
vs = scene.view_settings
try:
    vs.view_transform = args.view
    vs.look = args.look if args.view == "AgX" else "None"
except TypeError:
    print("AVISO: OCIO indisponível; render sem AgX (use render.sh, que corrige isso)")
vs.exposure = args.exposure

if args.rosto:
    cam.animation_data_clear()
    cam.parent = None
    cam.constraints.clear()
    cam_data.lens = 85
    cam.constraints.new("TRACK_TO").target = cabeca
    cam.constraints[0].track_axis = "TRACK_NEGATIVE_Z"
    cam.constraints[0].up_axis = "UP_Y"
    cam.location = RAIZ0 + Vector((0.0, -1.6, 1.5))
    cam_data.dof.use_dof = False

# narração no editor de vídeo do .blend (só para conferir a sincronia dentro do Blender;
# o MP4 final é montado pelo FFmpeg em render.sh)
WAV = AQUI.parents[2] / NARRACAO["wav"]
if WAV.exists():
    se = scene.sequence_editor_create()
    colecao = se.strips if hasattr(se, "strips") else se.sequences
    colecao.new_sound("narracao", str(WAV), channel=1, frame_start=F(ATRASO_AUDIO))

if args.blend:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))

if not args.no_render:
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    if args.frames:
        for n in [int(x) for x in args.frames.split(",")]:
            scene.frame_set(n)
            scene.render.filepath = os.path.join(out, f"{n:04d}.png")
            bpy.ops.render.render(write_still=True)
    else:
        scene.frame_start = args.start or 1
        scene.frame_end = args.end or TOTAL
        scene.render.filepath = os.path.join(out, "")
        bpy.ops.render.render(animation=True)
print(f"TOTAL_QUADROS={TOTAL}")
