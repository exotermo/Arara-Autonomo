"""Miniaturas do Acervo do painel (#/presets/acervo): objetos 3D, cenários 3D e 2D, protagonista por figurino e boneco 2D.

Gera quadros PNG quadrados com EEVEE e converte para .webp em `web/public/acervo/<grupo>/<slug>.webp`. Os nomes batem
com `thumb` do acervo.json da API (ferramentas/exportar_acervo.py).

  BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh) blender -b --factory-startup \\
    --python producao-audiovisual/ferramentas/miniaturas_acervo.py -- [--so objetos,cenarios,bonecos,2d] [--lado 384]
"""
import argparse
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
BL = RAIZ / "producao-audiovisual" / "blender"
sys.path.insert(0, str(BL))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from acervo import REGISTRO, construir, preset  # noqa: E402
from estudio import base, render  # noqa: E402
from estudio.luzes import luz, mundo  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--so", default="objetos,cenarios,bonecos,2d")
ap.add_argument("--lado", type=int, default=384)
ap.add_argument("--saida", default=str(RAIZ / "web" / "public" / "acervo"))
args = ap.parse_args(argv)
GRUPOS = set(args.so.split(","))
SAIDA = Path(args.saida)
TMP = Path(tempfile.mkdtemp(prefix="miniaturas_acervo_"))
FF = shutil.which("ffmpeg")


def preparar2d(fundo="#e9e0cc"):
    from estudio2d import papel
    base.limpar()
    papel._MATS.clear()
    papel.configurar(argparse.Namespace(res=args.lado, formato="PNG", samples=8, view="Standard", look="None", exposure=0.0), 1, fundo)
    sc = bpy.context.scene
    sc.render.resolution_x = sc.render.resolution_y = args.lado
    return sc


def preparar(samples=16):
    base.limpar()
    render.configurar(argparse.Namespace(res=args.lado, formato="PNG", samples=samples, view="AgX", look="AgX - Punchy",
                                         exposure=0.0), 1)
    sc = bpy.context.scene
    sc.render.resolution_x = sc.render.resolution_y = args.lado
    return sc


def camera(pos, alvo, lente=50, orto=None):
    sc = bpy.context.scene
    d = bpy.data.cameras.new("cam_min")
    cam = bpy.data.objects.new("cam_min", d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    if orto:
        d.type, d.ortho_scale = "ORTHO", orto
    else:
        d.lens = lente
    cam.location = Vector(pos)
    cam.rotation_euler = (Vector(alvo) - cam.location).to_track_quat("-Z", "Y").to_euler()
    d.clip_start, d.clip_end = 0.01, 400
    return cam


def gravar(grupo, slug):
    png = TMP / f"{grupo}_{slug}.png"
    bpy.context.scene.render.filepath = str(png)
    bpy.ops.render.render(write_still=True)
    destino = SAIDA / grupo / f"{slug}.webp"
    destino.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([FF, "-v", "error", "-y", "-i", str(png), "-c:v", "libwebp", "-quality", "82", str(destino)], check=True)
    print(f"MINIATURA {grupo}/{slug}.webp {destino.stat().st_size // 1024} KB")


def caixa(objs):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in objs:
        if o.type in ("MESH", "CURVE"):
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            pts += [o.matrix_world @ v.co for v in me.vertices]
            ev.to_mesh_clear()
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def enquadrar(lo, hi, direcao=(0.55, -1.0, 0.45), folga=1.12, chao=True):
    centro = (lo + hi) / 2
    raio = max((hi - lo).length / 2, 0.03)
    dist = raio / math.tan(math.atan(18 / 50)) * folga
    cam = camera(centro + Vector(direcao).normalized() * dist, centro)
    cam.data.clip_start = dist / 100
    if chao:
        base.prim("plane", "chao_min", None, (centro.x, centro.y, lo.z - 0.0005), (raio * 10, raio * 10, 1))
    mundo((0.86, 0.88, 0.92), 0.9)
    luz("chave_min", "SUN", 3.2, (1, 0.95, 0.9), (2, -3, 4), (0, 0, 0), 3)


# ------------------------------------------------------------------ objetos 3D (tudo menos os cômodos)
if "objetos" in GRUPOS:
    for nome, a in sorted(REGISTRO.items()):
        if a.categoria == "comodo":
            continue
        preparar()
        raiz = construir(nome, {})
        enquadrar(*caixa(raiz.children_recursive))
        gravar("objetos", nome)

# ------------------------------------------------------------------ cenários 3D (plano geral de cada preset)
if "cenarios" in GRUPOS:
    from estudio.protagonista import Protagonista
    for nome in preset.listar():
        preparar(24)
        spec = preset.carregar(nome)
        M = Protagonista.paleta(spec.get("figurino"), spec.get("avental", False))
        objs, spec = preset.montar(nome, M)
        pl = spec["planos"]["geral"]
        cam = camera(pl["posicao"], pl["alvo"], lente=min(pl.get("lente", 24), 24))
        gravar("cenarios", nome)

# ------------------------------------------------------------------ protagonista 3D, um por figurino (+avental)
if "bonecos" in GRUPOS:
    from estudio import figurinos
    from estudio.animacao.poses import parado
    from estudio.protagonista import Protagonista
    for fig, avental in [*((f, False) for f in figurinos.FIGURINOS), ("moletom", True)]:
        preparar(24)
        T = Tempo.fixo(1)
        M = Protagonista.paleta(fig, avental)
        p = Protagonista(M, T, figurino=fig, avental=avental)
        parado(p, 0)
        p.expressao(0, "sorriso", (0.015, 4), p.ABERTO, 1.0, peso=0.5)
        bpy.context.scene.frame_set(1)
        camera((0.8, -3.0, 1.05), (0, 0, 0.76), lente=50)
        base.prim("plane", "chao_min", None, (0, 0, -0.0005), (20, 20, 1))
        mundo((0.86, 0.88, 0.92), 0.9)
        luz("chave_min", "SUN", 3.2, (1, 0.95, 0.9), (2, -3, 4), (0, 0, 0), 3)
        slug = "protagonista_avental" if avental else f"protagonista_{fig}"
        gravar("bonecos", slug)
        if fig == "moletom" and not avental:
            shutil.copy(SAIDA / "bonecos" / f"{slug}.webp", SAIDA / "bonecos" / "protagonista.webp")

# ------------------------------------------------------------------ 2D: cenários de papel e o boneco
if "2d" in GRUPOS:
    from estudio2d import cenarios as C2
    from estudio2d.boneco import Boneco
    from estudio2d import papel
    from estudio2d.nomes import CENARIOS
    for nome in CENARIOS:
        preparar2d()
        cen = C2.montar(nome)
        camera((0.5, -20, 1.35), (0.5, 0, 1.35), orto=4.8)
        gravar("cenarios", f"2d_{nome}")
    preparar2d()
    cen = C2.montar("quarto")
    b = Boneco(Tempo.fixo(1), cen["marca_x"])
    camera((cen["marca_x"], -20, 0.85), (cen["marca_x"], 0, 0.85), orto=2.3)
    gravar("bonecos", "boneco_papel")

shutil.rmtree(TMP, ignore_errors=True)
print("PRONTO", SAIDA)
