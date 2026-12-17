"""Gera o índice do acervo: catalogo.json (lido para montar cenários sem abrir código) e
catalogo.png (folha de miniaturas). Opcional: acervo.blend com cada ativo marcado como Asset
(Asset Browser do Blender, arrastar e soltar). O .blend e as miniaturas ficam fora do Git.

  BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh) blender -b --factory-startup \\
    --python producao-audiovisual/blender/acervo/catalogo.py -- [--sem-render] [--blend /caminho/acervo.blend]
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from acervo import REGISTRO, construir, preset  # noqa: E402
from estudio import base, render  # noqa: E402
from estudio.luzes import luz, mundo  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--sem-render", action="store_true", help="só o JSON (rápido)")
ap.add_argument("--blend", default="", help="salva um .blend com os ativos marcados como Asset")
ap.add_argument("--saida", default=str(AQUI), help="pasta de catalogo.json/catalogo.png")
ap.add_argument("--lado", type=int, default=240)
args = ap.parse_args(argv)
saida = Path(args.saida)


def medir(raiz):
    bpy.context.view_layer.update()
    pts = []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in raiz.children_recursive:
        if o.type in ("MESH", "CURVE"):
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            pts += [o.matrix_world @ v.co for v in me.vertices]
            ev.to_mesh_clear()
    if not pts:
        return Vector((0, 0, 0)), Vector((0, 0, 0))
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def miniatura(nome, categoria, lo, hi, destino):
    sc = bpy.context.scene
    cam_d = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    if categoria == "comodo":
        cam_d.lens = 18
        cam.location = (0.3, -2.2, 1.3)
        alvo = Vector((-0.6, 1.0, 1.0))
    else:
        centro = (lo + hi) / 2
        raio = max((hi - lo).length / 2, 0.03)
        cam_d.lens = 50
        dist = raio / math.tan(math.atan(18 / 50)) * 1.15
        direcao = Vector((0.55, -1.0, 0.55)).normalized()
        cam.location = centro + direcao * dist
        alvo = centro
        cam_d.clip_start = dist / 100
        base.prim("plane", "chao_cat", None, (centro.x, centro.y, lo.z - 0.0005), (raio * 8, raio * 8, 1))
    cam.rotation_euler = (alvo - cam.location).to_track_quat("-Z", "Y").to_euler()
    mundo((0.8, 0.82, 0.88), 0.8)
    luz("chave_cat", "SUN", 3.5, (1, 0.95, 0.9), (2, -3, 4), (0, 0, 0), 3)
    sc.render.resolution_x = sc.render.resolution_y = args.lado
    sc.render.filepath = str(destino)
    bpy.ops.render.render(write_still=True)


catalogo = []
pasta_min = Path(tempfile.mkdtemp(prefix="acervo_"))
ativos_blend = []
for i, (nome, a) in enumerate(sorted(REGISTRO.items(), key=lambda kv: (kv[1].categoria, kv[0]))):
    base.limpar()
    sc = bpy.context.scene
    render.configurar(argparse.Namespace(res=args.lado, formato="PNG", samples=8, view="AgX", look="AgX - Punchy",
                                         exposure=0.0), 1)
    M = {}
    raiz = construir(nome, M)
    lo, hi = medir(raiz)
    item = a.resumo()
    item["medido"] = [round(v, 3) for v in (hi - lo)]
    item["ancoras"] = {k: [round(c, 3) for c in v] for k, v in raiz["ancoras"].to_dict().items()}
    catalogo.append(item)
    print(f"ATIVO {nome:16s} {a.categoria:12s} medido={item['medido']}")
    if not args.sem_render:
        miniatura(nome, a.categoria, lo, hi, pasta_min / f"{i:03d}_{nome}.png")

saida.mkdir(parents=True, exist_ok=True)
from estudio import figurinos  # noqa: E402
from estudio.animacao import base as _b, locomocao as _l, maos as _m, poses as _p, reacoes as _r, veiculos as _v  # noqa: E402,F401
from estudio.animacao.registro import resumo as acoes_resumo  # noqa: E402

(saida / "catalogo.json").write_text(json.dumps(
    {"versao": 3, "convencao": "origem no centro da base, frente para -Y, metros; âncoras em coordenadas locais",
     "uso": "acervo.construir(nome, M, pos=(x,y,z), rot_z=graus, **params) ou acervo.montar_cenario(spec, M)",
     "protagonista": "estudio.protagonista.Protagonista(M, T, figurino=..., avental=False); "
                     "M = Protagonista.paleta(figurino). Ver producao-audiovisual/elenco/protagonista.md",
     "figurinos": figurinos.resumo(),
     "acoes_uso": "from estudio.animacao import base, reacoes, locomocao, maos, poses, veiculos; tempos em s; "
                  "base.vida(p) por último",
     "acoes": acoes_resumo(),
     "cenarios_uso": "objs, spec = acervo.preset.montar(nome, M); cam = Camera(T, planos=spec['planos']); "
                     "cam.plano(seg, 'geral'|'medio'|'close'|...); marcas = posições do protagonista",
     "cenarios": preset.resumo(),
     "ativos": catalogo}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("catalogo.json:", len(catalogo), "ativos")

if not args.sem_render:
    ff = shutil.which("ffmpeg")
    pngs = sorted(pasta_min.glob("*.png"))
    if ff and pngs:
        cols = 6
        filtros, entradas = [], []
        for k, p in enumerate(pngs):
            entradas += ["-i", str(p)]
            rotulo = p.stem.split("_", 1)[1]
            filtros.append(f"[{k}:v]drawtext=text='{rotulo}':x=6:y=h-26:fontsize=18:fontcolor=white:"
                           f"box=1:boxcolor=black@0.55[v{k}]")
        n = len(pngs)
        linhas = math.ceil(n / cols)
        layout = "|".join(f"{(k % cols) * args.lado}_{(k // cols) * args.lado}" for k in range(n))
        grafo = ";".join(filtros) + ";" + "".join(f"[v{k}]" for k in range(n)) + \
            f"xstack=inputs={n}:layout={layout}:fill=black"
        subprocess.run([ff, "-v", "error", "-y", *entradas, "-filter_complex", grafo, "-frames:v", "1",
                        str(saida / "catalogo.png")], check=True)
        print("catalogo.png:", n, "miniaturas,", linhas, "linhas")
    shutil.rmtree(pasta_min, ignore_errors=True)

if args.blend:
    base.limpar()
    M = {}
    x = 0.0
    for nome in sorted(REGISTRO):
        if REGISTRO[nome].categoria == "comodo":
            continue
        raiz = construir(nome, M, pos=(x, 0, 0))
        col = bpy.data.collections.new(nome)
        bpy.context.scene.collection.children.link(col)
        for o in [raiz, *raiz.children_recursive]:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col.objects.link(o)
        col.asset_mark()
        col.asset_data.description = REGISTRO[nome].descricao
        col.asset_data.tags.new(REGISTRO[nome].categoria)
        x += max(REGISTRO[nome].dims[0], 0.2) + 0.3
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(args.blend).resolve()))
    print("blend:", args.blend)
