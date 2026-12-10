"""Vitrine dos cenários: monta cada preset (acervo/cenarios/*.json) com o protagonista no figurino
sugerido, numa pose típica do cômodo, e renderiza os planos pedidos. Junta tudo em folhas.
Serve de conferência de escala (o boneco mede 1,69 m) e de objetos atravessando.

  BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh) blender -b --factory-startup \\
      --python experimentos/vitrine/cenarios.py -- --res 540 --samples 16 [--cenarios cozinha,parque] [--planos geral,medio]
"""
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1] / "producao-audiovisual/blender"))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from acervo import ancora, preset  # noqa: E402
from estudio import base, render  # noqa: E402
from estudio.animacao import locomocao as L  # noqa: E402
from estudio.animacao import maos as H  # noqa: E402
from estudio.animacao import reacoes as R  # noqa: E402
from estudio.animacao.logica import rumo_de  # noqa: E402
from estudio.animacao.poses import parado  # noqa: E402
from estudio.camera import Camera  # noqa: E402
from estudio.folha import folha  # noqa: E402
from estudio.protagonista import Protagonista  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402


def extra(ap):
    ap.add_argument("--cenarios", default="")
    ap.add_argument("--planos", default="geral,medio")
    ap.add_argument("--saida", default=str(AQUI / "saida/cenarios"))


args = render.argumentos("vitrine de cenários", extra)
SEG = 1.2                                   # instante do quadro renderizado
saida = Path(args.saida)
saida.mkdir(parents=True, exist_ok=True)


def pose(nome, p, objs, spec, cam):
    """Pose típica de cada cômodo (tudo resolvido antes de SEG)."""
    p.expressao(0.5, "sorriso", (0.015, 4), p.ABERTO, 1.0, peso=0.6)
    if nome == "escritorio":
        L.sentar(p, 0.9, ancora(objs["cadeira"], "assento"), (0, -1))
        p.alvo("d", 1.0, 0.16, -0.36, 0.98)
        p.alvo("e", 1.0, -0.16, -0.36, 0.98)
    elif nome == "sala":
        L.sentar(p, 0.9, ancora(objs["sofa"], "assento_d"), (0, -1))
    elif nome == "cozinha":
        H.mostrar_produto(p, objs["chaleira"], 1.0, cam.planos["medio"]["posicao"])
        p.expressao(1.0, "sorriso", (0.015, 4), p.ABERTO, 1.0, peso=0.6)
    elif nome == "banheiro":
        R.olhar_camera(p, 0.4, cam.planos["medio"]["posicao"], duracao=1.2, expressao="sorriso", volta=False)
    elif nome == "garagem":
        H.apontar_para(p, "d", 1.0, ancora(objs["carro"], "capo"))
        p.expressao(1.0, "sorriso", (0.015, 4), p.ABERTO, 1.0, peso=0.6)


nomes = [n for n in (args.cenarios.split(",") if args.cenarios else preset.listar()) if n]
planos = [x for x in args.planos.split(",") if x]
feitos = []
for nome in nomes:
    base.limpar()
    spec = preset.carregar(nome)
    fig, av = spec["figurino"], spec.get("avental", False)
    M = Protagonista.paleta(fig, av)
    objs, spec = preset.montar(nome, M)
    T = Tempo.fixo(2.0)
    marca = spec["marcas"]["protagonista"]
    p = Protagonista(M, T, figurino=fig, avental=av, raiz=(*marca["pos"], 0.0))
    p.raiz.rotation_mode = "XYZ"
    p.raiz.rotation_euler.z = rumo_de(*marca.get("rumo", (0, -1)))
    p.raiz.keyframe_insert("rotation_euler", frame=1)
    p.raiz.keyframe_insert("location", frame=1)
    parado(p, 0)
    cam = Camera(T, planos=spec["planos"], fstop=5.6)
    pose(nome, p, objs, spec, cam)
    render.configurar(args, T.total)
    sc = bpy.context.scene
    for pl in planos:
        if pl not in spec["planos"]:
            continue
        cam.plano(0, pl, corte=False)
        sc.frame_set(T.F(SEG))
        destino = saida / f"{nome}_{pl}.png"
        sc.render.filepath = str(destino)
        bpy.ops.render.render(write_still=True)
        feitos.append((destino, f"{nome} · {pl} · {fig}{' + avental' if av else ''}"))
        print("QUADRO", destino)

for pl in planos:
    sel = [(d, r) for d, r in feitos if d.stem.endswith("_" + pl)]
    if sel:
        print("FOLHA", folha([d for d, _ in sel], [r for _, r in sel], saida.parent / f"cenarios_{pl}.png", colunas=4))
