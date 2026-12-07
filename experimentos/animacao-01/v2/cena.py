"""Teste 01 — o copo e a mesa.

Cena 3D procedural (sem assets externos) para Blender 5.x em modo headless.
Tudo é construído com primitivas; cores ficam em object.color para que o
motor Workbench (rápido, cores chapadas) e o Cycles usem a mesma paleta.

Uso:
  blender -b --factory-startup --python cena.py -- \
      --out saida/frames --engine workbench --res 540 [--start 1 --end 192] [--blend saida/cena.blend]
"""

import argparse
import math
import os
import sys

import bpy

# ---------------------------------------------------------------- argumentos
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", default="saida/frames")
ap.add_argument("--engine", choices=["workbench", "cycles"], default="workbench")
ap.add_argument("--res", type=int, default=540, help="largura; altura = 16/9")
ap.add_argument("--fps", type=int, default=24)
ap.add_argument("--start", type=int, default=1)
ap.add_argument("--end", type=int, default=192)
ap.add_argument("--frames", default="", help="lista de quadros avulsos, ex.: 1,40,90")
ap.add_argument("--samples", type=int, default=24, help="só para cycles")
ap.add_argument("--light", default="paint.sl", help="workbench: arquivo de luz de estúdio ou 'flat'")
ap.add_argument("--outline", action="store_true", help="workbench: contorno escuro nos objetos")
ap.add_argument("--sat", type=float, default=1.35,
                help="realce de saturação da paleta (compensa a falta de OCIO no Blender do Fedora)")
ap.add_argument("--blend", default="", help="salva o .blend gerado")
ap.add_argument("--no-render", action="store_true")
args = ap.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
FPS = args.fps
TOTAL = 192  # 8 s a 24 fps


def f(seconds):
    """Converte segundos em quadro (as marcações do roteiro estão em segundos)."""
    return 1 + round(seconds * FPS)


# ---------------------------------------------------------------- paleta
COR = {
    "piso": (0.95, 0.86, 0.70, 1),
    "parede": (0.62, 0.84, 0.80, 1),
    "rodape": (0.40, 0.66, 0.64, 1),
    "mesa": (0.82, 0.50, 0.24, 1),
    "copo": (0.80, 0.93, 1.00, 1),
    "agua": (0.22, 0.56, 0.96, 1),
    "pele": (1.00, 0.78, 0.60, 1),
    "cabelo": (0.28, 0.17, 0.12, 1),
    "camisa": (0.96, 0.36, 0.30, 1),
    "calca": (0.22, 0.27, 0.45, 1),
    "branco": (1.0, 1.0, 1.0, 1),
    "preto": (0.05, 0.05, 0.07, 1),
    "boca": (0.55, 0.12, 0.15, 1),
    "pano": (1.00, 0.82, 0.18, 1),
    "pano_molhado": (0.78, 0.68, 0.40, 1),
    "suor": (0.55, 0.85, 1.00, 1),
}

def _realca(c, k):
    g = sum(c[:3]) / 3
    return tuple(min(1.0, max(0.0, g + (v - g) * k)) for v in c[:3]) + (1,)


COR = {k: _realca(v, args.sat) for k, v in COR.items()}

# Material único: Object Info > Color, para o Cycles respeitar object.color.
mat = bpy.data.materials.new("cor_do_objeto")
mat.use_nodes = True
nt = mat.node_tree
bsdf = nt.nodes.get("Principled BSDF")
info = nt.nodes.new("ShaderNodeObjectInfo")
nt.links.new(info.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.65


def finish(obj, cor, parent=None, smooth=True):
    obj.color = COR[cor] if isinstance(cor, str) else cor
    if obj.type == "MESH":
        obj.data.materials.append(mat)
        if smooth:
            for p in obj.data.polygons:
                p.use_smooth = True
    if parent is not None:
        obj.parent = parent
    return obj


def add(kind, name, cor, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), parent=None,
        smooth=True, **kw):
    ops = {
        "cube": bpy.ops.mesh.primitive_cube_add,
        "sphere": bpy.ops.mesh.primitive_uv_sphere_add,
        "cyl": bpy.ops.mesh.primitive_cylinder_add,
    }
    if kind == "sphere":
        kw.setdefault("segments", 32)
        kw.setdefault("ring_count", 16)
    if kind == "cyl":
        kw.setdefault("vertices", 40)
    ops[kind](location=loc, rotation=[math.radians(a) for a in rot], **kw)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    return finish(obj, cor, parent, smooth and kind != "cube")


def empty(name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    scene.collection.objects.link(e)
    e.location = loc
    e.parent = parent
    return e


def bevel(obj, width=0.02, segments=3):
    m = obj.modifiers.new("bevel", "BEVEL")
    m.width = width
    m.segments = segments
    return obj


def key(obj, path, frame, value):
    setattr(obj, path, value)
    obj.keyframe_insert(path, frame=frame)


def rot(obj, frame, x=0.0, y=0.0, z=0.0):
    key(obj, "rotation_euler", frame, [math.radians(x), math.radians(y), math.radians(z)])


_discos = [0]


def disc(name, cor, loc, radius, parent=None):
    """Disco fino (poça) com escala animável a partir de zero.

    Sem sombreamento suave (bordas do cilindro distorcem a normal do topo) e cada
    disco um pouco mais alto que o anterior para evitar z-fighting entre poças.
    """
    _discos[0] += 1
    x, y, z = loc
    return add("cyl", name, cor, loc=(x, y, z + 0.0006 * _discos[0]), scale=(radius, radius, 1),
               radius=1, depth=0.006, parent=parent, smooth=False)


# ---------------------------------------------------------------- cenário
add("cube", "piso", "piso", loc=(0, 0, -0.05), scale=(6, 6, 0.05))
add("cube", "parede", "parede", loc=(0, 2.2, 2), scale=(6, 0.05, 2))
add("cube", "rodape", "rodape", loc=(0, 2.13, 0.06), scale=(6, 0.03, 0.06))

MESA_Z = 0.75
tampo = bevel(add("cube", "tampo", "mesa", loc=(0, 0, MESA_Z - 0.03), scale=(0.62, 0.36, 0.03)), 0.015)
for i, (x, y) in enumerate([(-0.55, -0.29), (0.55, -0.29), (-0.55, 0.29), (0.55, 0.29)]):
    add("cyl", f"perna_mesa_{i}", "mesa", loc=(x, y, (MESA_Z - 0.06) / 2),
        radius=0.035, depth=MESA_Z - 0.06)

# Pequenos detalhes arredondados aumentam a leitura de profundidade.
for x in (-0.55, 0.55):
    for y in (-0.29, 0.29):
        bevel(add("cube", "sapata", "cabelo", loc=(x, y, 0.035), scale=(0.052, 0.052, 0.035)), 0.02)

# ---------------------------------------------------------------- copo
COPO_X, COPO_Y, COPO_R, COPO_H = -0.30, 0.16, 0.07, 0.19
# Pivô na borda inferior direita: girar +Y derruba o copo para +X.
pivo_copo = empty("pivo_copo", loc=(COPO_X + COPO_R, COPO_Y, MESA_Z))
copo = add("cyl", "copo", "copo", loc=(-COPO_R, 0, COPO_H / 2), radius=COPO_R, depth=COPO_H,
           parent=pivo_copo)
agua = add("cyl", "agua_no_copo", "agua", loc=(-COPO_R, 0, 0.065), radius=COPO_R * 0.86,
           depth=0.12, parent=pivo_copo)
# Agua do copo "transborda" para a frente da parede do copo, visível de fora.
agua.location.y = -0.012

# ---------------------------------------------------------------- personagem
raiz = empty("personagem", loc=(-0.05, 0.62, 0))
add("cyl", "perna_e", "calca", loc=(-0.11, 0, 0.27), radius=0.075, depth=0.54, parent=raiz)
add("cyl", "perna_d", "calca", loc=(0.11, 0, 0.27), radius=0.075, depth=0.54, parent=raiz)
tronco = empty("tronco", loc=(0, 0, 0.5), parent=raiz)  # pivô de squash
add("sphere", "corpo", "camisa", loc=(0, 0, 0.4), scale=(0.27, 0.21, 0.44), parent=tronco)

pescoco = empty("pescoco", loc=(0, 0, 0.82), parent=tronco)
add("sphere", "cabeca", "pele", loc=(0, 0, 0.24), scale=(0.25, 0.23, 0.24), parent=pescoco)
add("sphere", "cabelo", "cabelo", loc=(0, 0.02, 0.36), scale=(0.235, 0.21, 0.14), parent=pescoco)
add("sphere", "nariz", "pele", loc=(0, -0.235, 0.21), scale=(0.035, 0.03, 0.03), parent=pescoco)

olhos, pupilas, sobrancelhas = [], [], []
for lado, sx in (("e", -1), ("d", 1)):
    olho = add("sphere", f"olho_{lado}", "branco", loc=(0.085 * sx, -0.19, 0.29),
               scale=(0.062, 0.04, 0.072), parent=pescoco)
    pup = add("sphere", f"pupila_{lado}", "preto", loc=(0.085 * sx, -0.225, 0.285),
              scale=(0.03, 0.015, 0.034), parent=pescoco)
    sob = add("cube", f"sobrancelha_{lado}", "cabelo", loc=(0.085 * sx, -0.2, 0.39),
              scale=(0.05, 0.012, 0.012), parent=pescoco)
    olhos.append(olho)
    pupilas.append(pup)
    sobrancelhas.append(sob)
boca = add("sphere", "boca", "boca", loc=(0, -0.215, 0.12), scale=(0.06, 0.02, 0.018), parent=pescoco)

gotas = []
for i, sx in enumerate((-1, 1)):
    g = add("sphere", f"gota_suor_{i}", "suor", loc=(0.2 * sx, -0.05, 0.4), scale=(0, 0, 0),
            parent=pescoco)
    gotas.append((g, sx))

ombros = {}
for lado, sx in (("e", -1), ("d", 1)):
    ombro = empty(f"ombro_{lado}", loc=(0.27 * sx, 0, 0.7), parent=tronco)
    ombro.rotation_mode = "XYZ"
    add("cyl", f"braco_{lado}", "camisa", loc=(0, 0, -0.2), radius=0.05, depth=0.4, parent=ombro)
    add("sphere", f"mao_{lado}", "pele", loc=(0, 0, -0.44), scale=(0.065, 0.065, 0.065), parent=ombro)
    ombros[lado] = ombro

# ---------------------------------------------------------------- água derramada
POCA_MESA = [  # (x, y, raio, quadro inicial, quadro cheio)
    (-0.12, 0.12, 0.15, f(1.85), f(2.6)),
    (0.12, 0.06, 0.17, f(2.1), f(2.9)),
    (0.42, 0.10, 0.19, f(2.4), f(3.2)),
    (0.08, -0.08, 0.12, f(2.5), f(3.3)),
]
pocas_mesa = [disc(f"poca_mesa_{i}", "agua", (x, y, MESA_Z + 0.003), r)
              for i, (x, y, r, *_rest) in enumerate(POCA_MESA)]

fio = empty("fio_pivo", loc=(0.64, 0.08, MESA_Z))
fio_agua = add("cyl", "fio_agua", "agua", loc=(0, 0, -MESA_Z / 2), radius=0.025, depth=MESA_Z, parent=fio)

POCA_CHAO = [(0.68, 0.0, 0.26, f(3.4), f(5.0)), (0.48, -0.22, 0.16, f(3.9), f(5.4)),
             (0.88, -0.18, 0.14, f(4.2), f(5.6))]
pocas_chao = [disc(f"poca_chao_{i}", "agua", (x, y, 0.003), r) for i, (x, y, r, *_r) in enumerate(POCA_CHAO)]

# ---------------------------------------------------------------- pano (sem marca)
pano = bevel(add("cube", "pano", "pano", loc=(0, 0, 0), scale=(0.17, 0.13, 0.012)), 0.01, 2)
pano.modifiers.new("subdiv", "SUBSURF").levels = 2
pano_pivo = empty("pano_pivo", loc=(0, 0, 0))
pano.parent = pano_pivo

# ================================================================ ANIMAÇÃO
# 0,0–1,5 s  apresentação: personagem balança, pisca, olha o copo
# 1,5–2,1 s  braço varre a mesa e derruba o copo
# 1,8–3,3 s  poça cresce na mesa; 3,0–4,2 s escorre; poça no chão até 5,6 s
# 2,2–4,9 s  pânico: pulos, braços agitados, cabeça tremendo, suor
# 4,9–5,5 s  pano cai do alto, quica sobre a poça
# 5,5–7,0 s  pano esfrega; poça da mesa some sob o pano, que escurece
# 7,0–8,0 s  alívio parcial: a poça do chão continua (limitação honesta)

# Balanço ocioso
for fr, z in ((1, 0), (f(0.4), 0.015), (f(0.8), 0), (f(1.2), 0.015), (f(1.5), 0)):
    key(raiz, "location", fr, (-0.05, 0.62, z))

# Piscada
for olho in olhos:
    for fr, sz in ((f(0.5), 0.072), (f(0.56), 0.01), (f(0.62), 0.072)):
        key(olho, "scale", fr, (0.062, 0.04, sz))

# Olhar: frente -> copo -> frente (susto) -> chão (final)
def olhar(fr, dx, dz):
    for p, sx in zip(pupilas, (-1, 1)):
        key(p, "location", fr, (0.085 * sx + dx, -0.225, 0.285 + dz))

olhar(1, 0, 0)
olhar(f(0.7), 0, 0)
olhar(f(0.9), -0.02, -0.025)  # olha o copo
olhar(f(2.1), -0.02, -0.025)
olhar(f(2.25), 0.02, -0.02)   # vê a água indo para a direita
olhar(f(4.8), 0.02, -0.02)
olhar(f(5.0), 0, 0.025)       # olha o pano caindo
olhar(f(5.4), 0.01, -0.03)
olhar(f(7.1), 0.01, -0.03)
olhar(f(7.4), 0.025, -0.035)  # repara na poça do chão

# Braço esquerdo (lado da câmera à esquerda) varre e derruba o copo
oe, od = ombros["e"], ombros["d"]
rot(oe, 1, 0, 8, 0)
rot(od, 1, 0, -8, 0)
rot(oe, f(1.0), 0, 8, 0)
rot(oe, f(1.5), -62, 0, -35)
rot(oe, f(1.75), -62, 0, 0)    # contato com o copo
rot(oe, f(2.0), -58, 0, 28)
rot(od, f(2.0), 0, -8, 0)

# Copo tomba com pequeno quique e rola um pouco
key(pivo_copo, "location", 1, pivo_copo.location.copy())
rot(pivo_copo, f(1.7), 0, 0, 0)
rot(pivo_copo, f(1.95), 0, 96, 0)
rot(pivo_copo, f(2.08), 0, 86, 0)
rot(pivo_copo, f(2.2), 0, 90, 0)
for fr, s in ((f(1.8), 1.0), (f(2.3), 0.0)):
    key(agua, "scale", fr, (1, 1, s) if s else (0, 0, 0))

# Poça da mesa: cresce em discos escalonados
for obj, (x, y, r, a, b) in zip(pocas_mesa, POCA_MESA):
    key(obj, "scale", 1, (0, 0, 1))
    key(obj, "scale", a, (0, 0, 1))
    key(obj, "scale", round(a + (b - a) * 0.6), (r * 1.08, r * 1.04, 1))
    key(obj, "scale", b, (r, r, 1))

# Fio escorrendo da borda até o chão
key(fio, "scale", 1, (0, 0, 0))
key(fio, "scale", f(3.0), (0, 0, 0))
key(fio, "scale", f(3.05), (1, 1, 0.02))
key(fio, "scale", f(3.4), (1, 1, 1))
key(fio, "scale", f(4.0), (1, 1, 1))
key(fio, "scale", f(4.3), (0.4, 0.4, 1))
key(fio, "scale", f(4.4), (0, 0, 1))

for obj, (x, y, r, a, b) in zip(pocas_chao, POCA_CHAO):
    key(obj, "scale", 1, (0, 0, 1))
    key(obj, "scale", a, (0, 0, 1))
    key(obj, "scale", b, (r, r, 1))

# Expressões: neutro -> susto -> pânico -> alívio -> "ops"
def expressao(fr, boca_s, sob_z, sob_rot):
    key(boca, "scale", fr, boca_s)
    for s, sx in zip(sobrancelhas, (-1, 1)):
        key(s, "location", fr, (0.085 * sx, -0.2, sob_z))
        rot(s, fr, 0, sob_rot * sx, 0)

NEUTRO = ((0.06, 0.02, 0.018), 0.39, 0)
SUSTO = ((0.05, 0.02, 0.07), 0.44, 0)
PANICO = ((0.07, 0.02, 0.085), 0.43, -18)
ALIVIO = ((0.1, 0.02, 0.03), 0.4, 0)
OPS = ((0.05, 0.02, 0.012), 0.41, 14)
expressao(1, *NEUTRO)
expressao(f(1.9), *NEUTRO)
expressao(f(2.15), *SUSTO)
expressao(f(2.6), *PANICO)
expressao(f(5.0), *PANICO)
expressao(f(5.2), *SUSTO)
expressao(f(6.6), *SUSTO)
expressao(f(6.9), *ALIVIO)
expressao(f(7.3), *ALIVIO)
expressao(f(7.55), *OPS)

# Susto: estica o tronco
for fr, s in ((f(2.0), (1, 1, 1)), (f(2.15), (0.92, 0.92, 1.12)), (f(2.35), (1, 1, 1))):
    key(tronco, "scale", fr, s)

# Pânico: pulos com squash & stretch, braços alternados, cabeça tremendo
PULOS = [f(2.4), f(3.0), f(3.6), f(4.2)]
key(raiz, "location", f(2.35), (-0.05, 0.62, 0))
for t0 in PULOS:
    meio, fim = t0 + 7, t0 + 14
    key(tronco, "scale", t0, (1.12, 1.12, 0.84))         # agacha
    key(tronco, "scale", t0 + 3, (0.9, 0.9, 1.15))       # estica
    key(tronco, "scale", fim, (1.1, 1.1, 0.88))          # aterrissa
    key(raiz, "location", t0 + 1, (-0.05, 0.62, 0))
    key(raiz, "location", meio, (-0.05, 0.62, 0.22))
    key(raiz, "location", fim, (-0.05, 0.62, 0))
key(tronco, "scale", f(4.9), (1, 1, 1))

fr = f(2.3)
i = 0
while fr <= f(4.9):
    a = 150 if i % 2 == 0 else 105
    b = 105 if i % 2 == 0 else 150
    rot(oe, fr, -10, a, 0)
    rot(od, fr, -10, -b, 0)
    rot(pescoco, fr, 0, 9 if i % 2 else -9, 14 if i % 2 else -14)
    fr += 4
    i += 1

# Gotas de suor voando
for g, sx in gotas:
    for k, t in enumerate((2.5, 3.4, 4.3)):
        a = f(t) + (2 if sx > 0 else 0)
        key(g, "scale", a - 1, (0, 0, 0))
        key(g, "location", a - 1, (0.2 * sx, -0.05, 0.42))
        key(g, "scale", a, (0.03, 0.03, 0.045))
        key(g, "location", a + 8, (0.42 * sx, -0.08, 0.62))
        key(g, "scale", a + 9, (0, 0, 0))

# Pano cai: congela o pânico e olha para cima
rot(oe, f(5.1), -20, 40, 0)
rot(od, f(5.1), -20, -40, 0)
rot(pescoco, f(5.1), 12, 0, 0)
rot(pescoco, f(5.5), -10, 0, 0)

PANO_Y = 0.08
key(pano_pivo, "location", 1, (0.1, PANO_Y, 4.0))
key(pano_pivo, "location", f(4.85), (0.1, PANO_Y, 4.0))
key(pano_pivo, "location", f(4.9), (0.1, PANO_Y, 2.6))
rot(pano_pivo, f(4.9), 0, 0, -25)
key(pano_pivo, "location", f(5.25), (0.1, PANO_Y, MESA_Z + 0.014))
rot(pano_pivo, f(5.25), 0, 0, 0)
key(pano_pivo, "location", f(5.35), (0.1, PANO_Y, MESA_Z + 0.06))
key(pano_pivo, "location", f(5.45), (0.1, PANO_Y, MESA_Z + 0.014))
key(pano, "scale", f(5.25), (0.17, 0.13, 0.012))
key(pano, "scale", f(5.29), (0.2, 0.15, 0.006))
key(pano, "scale", f(5.4), (0.16, 0.12, 0.016))
key(pano, "scale", f(5.5), (0.17, 0.13, 0.012))

# Esfrega: vai e volta sobre a poça; poça da mesa encolhe sob o pano
ESFREGA = [(5.5, 0.1), (5.8, -0.12), (6.1, 0.38), (6.4, 0.0), (6.7, 0.3), (7.0, 0.2)]
for t, x in ESFREGA:
    key(pano_pivo, "location", f(t), (x, PANO_Y + (0.03 if x > 0.15 else -0.02), MESA_Z + 0.014))
rot(pano_pivo, f(5.8), 0, 0, 8)
rot(pano_pivo, f(6.4), 0, 0, -6)
rot(pano_pivo, f(7.0), 0, 0, 0)
key(pano, "color", f(5.5), COR["pano"])
key(pano, "color", f(7.0), COR["pano_molhado"])

for k, obj in enumerate(pocas_mesa):
    r = POCA_MESA[k][2]
    a = f(5.6 + 0.25 * k)
    key(obj, "scale", a, (r, r, 1))
    key(obj, "scale", a + 14, (0, 0, 1))

# Braço direito aponta o pano / alívio / ombros caídos no "ops"
rot(od, f(5.6), -50, -20, 0)
rot(od, f(6.6), -50, -20, 0)
rot(oe, f(6.6), -20, 40, 0)
rot(oe, f(6.95), 0, 10, 0)
rot(od, f(6.95), 0, -10, 0)
for fr, s in ((f(6.8), (1, 1, 1)), (f(7.0), (1.05, 1.05, 0.94)), (f(7.25), (1, 1, 1))):
    key(tronco, "scale", fr, s)
rot(pescoco, f(6.9), 0, 0, 0)
rot(pescoco, f(7.3), 0, 0, 0)
rot(pescoco, f(7.6), 14, -10, -12)   # olha para a poça no chão
rot(oe, f(7.55), 0, 30, 0)           # dá de ombros
rot(od, f(7.55), 0, -30, 0)
key(raiz, "location", f(7.4), (-0.05, 0.62, 0))
key(raiz, "location", f(7.55), (-0.05, 0.62, 0.03))
key(raiz, "location", f(7.7), (-0.05, 0.62, 0))

# ---------------------------------------------------------------- câmera
alvo = empty("alvo_camera")
cam_data = bpy.data.cameras.new("camera")
cam_data.lens = 36
cam_data.sensor_fit = "AUTO"
cam = bpy.data.objects.new("camera", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
tc = cam.constraints.new("TRACK_TO")
tc.target = alvo
tc.track_axis = "TRACK_NEGATIVE_Z"
tc.up_axis = "UP_Y"

def camera(fr, loc, tgt):
    key(cam, "location", fr, loc)
    key(alvo, "location", fr, tgt)

camera(1, (0.35, -3.6, 1.9), (0.18, 0.2, 0.85))        # plano geral
camera(f(1.4), (0.3, -3.4, 1.85), (0.1, 0.2, 0.9))
camera(f(2.4), (0.2, -2.9, 1.75), (0.05, 0.25, 1.0))   # aproxima no pânico
camera(f(4.8), (0.15, -2.75, 1.7), (0.05, 0.25, 1.05))
camera(f(5.4), (0.25, -3.0, 1.95), (0.15, 0.1, 0.85))  # foco no pano
camera(f(7.0), (0.3, -3.05, 2.0), (0.2, 0.1, 0.8))
camera(f(8.0), (0.45, -3.5, 2.05), (0.3, 0.1, 0.7))    # abre: poça do chão visível

# Interpolação suave em tudo (Bezier é o padrão; garante easing automático)
for ob in bpy.data.objects:
    ad = ob.animation_data
    if ad and ad.action:
        for layer in getattr(ad.action, "layers", []):
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for kp in fc.keyframe_points:
                            kp.interpolation = "BEZIER"

# ---------------------------------------------------------------- render
scene.frame_start, scene.frame_end = 1, TOTAL
scene.render.fps = FPS
scene.render.resolution_x = args.res
scene.render.resolution_y = round(args.res * 16 / 9 / 2) * 2
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
try:
    scene.view_settings.view_transform = "Standard"
except TypeError:
    pass

world = bpy.data.worlds.new("mundo")
world.color = (0.62, 0.84, 0.80)
scene.world = world

if args.engine == "workbench":
    scene.render.engine = "BLENDER_WORKBENCH"
    sh = scene.display.shading
    if args.light == "flat":
        sh.light = "FLAT"
    else:
        sh.light = "STUDIO"
        sh.studio_light = args.light
    sh.color_type = "OBJECT"
    sh.show_shadows = True
    sh.shadow_intensity = 0.48
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.curvature_ridge_factor = 1.1
    sh.curvature_valley_factor = 0.7
    sh.show_object_outline = args.outline
    sh.object_outline_color = (0.12, 0.1, 0.12)
    sh.show_specular_highlight = True
    scene.display.light_direction = (0.35, -0.45, 0.82)
    scene.display.shadow_focus = 0.4
    scene.display.render_aa = "16"
else:
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.62, 0.84, 0.80, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    sun = bpy.data.objects.new("sol", bpy.data.lights.new("sol", "SUN"))
    sun.data.energy = 2.5
    sun.data.angle = math.radians(25)
    sun.rotation_euler = (math.radians(40), math.radians(15), math.radians(25))
    scene.collection.objects.link(sun)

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
        scene.frame_start, scene.frame_end = args.start, args.end
        scene.render.filepath = os.path.join(out, "")
        bpy.ops.render.render(animation=True)
