"""Argumentos comuns, configuração EEVEE/AgX (ou Workbench no estilo 2D) e execução do render (v3/cena.py, linhas 26–41 e 1480–1540)."""
import argparse
import os
import sys

import bpy


def argumentos(descricao="", extra=None):
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=descricao)
    ap.add_argument("--out", default="saida/frames")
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
    ap.add_argument("--telemetria", default="", help="grava caixas 2D de objetos por quadro (JSON)")
    ap.add_argument("--formato", default="PNG", choices=["PNG", "JPEG"])
    ap.add_argument("--estilo", default="", choices=["", "3d", "2d"],
                    help="visual do render; vazio = o do preset.json ao lado da cena (padrão 3d)")
    if extra:
        extra(ap)
    return ap.parse_args(argv)


def configurar(args, total, fps=24):
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, total
    sc.render.fps = fps
    sc.render.resolution_x = args.res
    sc.render.resolution_y = round(args.res * 16 / 9 / 2) * 2
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = args.formato
    sc.render.image_settings.color_mode = "RGB"
    if args.formato == "JPEG":
        sc.render.image_settings.quality = 95
    if estilo(args) == "2d":
        return configurar_2d(sc)
    sc.render.engine = "BLENDER_EEVEE"
    ee = sc.eevee
    ee.taa_render_samples = args.samples
    ee.use_shadows = True
    ee.use_raytracing = True
    ee.ray_tracing_options.resolution_scale = "2"
    ee.use_fast_gi = True
    ee.fast_gi_distance = 0.6
    sc.render.film_transparent = False
    vs = sc.view_settings
    try:
        vs.view_transform = args.view
        vs.look = args.look if args.view == "AgX" else "None"
    except TypeError:
        print("AVISO: OCIO indisponível; render sem AgX (use blender/ocio.sh via BLENDER_OCIO)")
    vs.exposure = args.exposure
    return sc


def estilo(args):
    """3d ou 2d: o argumento --estilo, senão o campo "estilo" do preset.json ao lado do script da cena."""
    if getattr(args, "estilo", ""):
        return args.estilo
    script = next((sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == "--python"), "")
    preset = os.path.join(os.path.dirname(os.path.abspath(script)), "preset.json") if script else ""
    if preset and os.path.exists(preset):
        import json
        try:
            return json.load(open(preset, encoding="utf-8")).get("estilo", "3d")
        except ValueError:
            pass
    return "3d"


# Paleta do estilo 2D: fundo liso e contorno escuro (BIBLIA.md: cores saturadas, contorno que lê no celular)
FUNDO_2D = (0.98, 0.86, 0.55)
CONTORNO_2D = (0.07, 0.06, 0.09)


def _cor_base(mat):
    """Cor de superfície do material para o Workbench, que não lê os nós: Base Color do Principled ou cor de Emission."""
    if not mat.use_nodes or not mat.node_tree:
        return None
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            entrada = n.inputs["Base Color"]
            return None if entrada.is_linked else tuple(entrada.default_value)
        if n.type == "EMISSION":
            return tuple(n.inputs["Color"].default_value)
    return None


ESPESSURA_2D = 0.009      # m: ~2 px a 720 de largura no plano médio


def contornar(sc, espessura=ESPESSURA_2D):
    """Contorno de desenho animado ("casca invertida"): uma cópia inchada e virada de cada malha, preta, que só aparece
    pela borda porque a face da frente dela é descartada. Funciona no Workbench, onde o contorno de objeto não renderiza."""
    preto = bpy.data.materials.get("contorno_2d") or bpy.data.materials.new("contorno_2d")
    preto.diffuse_color = (*CONTORNO_2D, 1.0)
    preto.use_backface_culling = True
    for ob in list(sc.objects):
        if ob.type != "MESH" or ob.hide_render or ob.name.startswith("contorno") or max(ob.dimensions) < 0.02:
            continue
        if len(ob.data.vertices) < 8:          # planos (paredes, piso): a casca viraria uma faixa preta
            continue
        mats = ob.data.materials
        if preto.name not in [m.name for m in mats if m]:
            mats.append(preto)
        idx = [i for i, m in enumerate(mats) if m and m.name == preto.name][0]
        if not mats[0]:
            continue
        mod = ob.modifiers.new("contorno_2d", "SOLIDIFY")
        mod.thickness = -espessura
        mod.offset = 1.0
        mod.use_flip_normals = True
        mod.use_rim = False
        mod.material_offset = idx
        mod.use_even_offset = False     # "uniforme" estica a casca em pontas finas (dedos) e vira espeto
        mod.use_quality_normals = True


def configurar_2d(sc):
    """Estilo 2D "recorte": a mesma cena, sem luz nem sombra, cor chapada por material e contorno escuro em cada objeto.
    Motor Workbench (rasteriza direto, sem amostras de luz): bem mais rápido que o EEVEE na RX 580."""
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "FLAT"
    sh.color_type = "MATERIAL"
    sh.show_object_outline = True
    sh.object_outline_color = CONTORNO_2D
    sh.show_cavity = True
    sh.cavity_type = "WORLD"
    sh.cavity_ridge_factor, sh.cavity_valley_factor = 0.0, 1.6
    sh.show_shadows = False
    sh.show_backface_culling = True       # o Workbench só descarta face de trás globalmente; é o que deixa a casca virar contorno
    sh.show_specular_highlight = False
    sh.use_dof = False
    sc.display.render_aa = "8"
    for mat in bpy.data.materials:
        cor = _cor_base(mat)
        if cor is not None:
            mat.diffuse_color = cor
    contornar(sc)
    if sc.world is None:
        sc.world = bpy.data.worlds.new("mundo_2d")
    sc.world.color = FUNDO_2D
    sc.render.film_transparent = False
    vs = sc.view_settings
    try:
        vs.view_transform, vs.look = "Standard", "None"
    except TypeError:
        pass
    vs.exposure = 0.0
    return sc


def narracao_no_blend(wav, quadro_inicio):
    """Coloca a narração no editor de vídeo do .blend (só para conferir sincronia no Blender)."""
    if not wav or not os.path.exists(wav):
        return
    se = bpy.context.scene.sequence_editor_create()
    colecao = se.strips if hasattr(se, "strips") else se.sequences
    colecao.new_sound("narracao", str(wav), channel=1, frame_start=quadro_inicio)


def executar(args, total):
    sc = bpy.context.scene
    if args.blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.blend)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))
    if args.no_render:
        print(f"TOTAL_QUADROS={total}")
        return
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    ext = "png" if args.formato == "PNG" else "jpg"
    if args.frames:
        for n in [int(x) for x in args.frames.split(",")]:
            sc.frame_set(n)
            sc.render.filepath = os.path.join(out, f"{n:04d}.{ext}")
            bpy.ops.render.render(write_still=True)
    else:
        sc.frame_start = args.start or 1
        sc.frame_end = args.end or total
        sc.render.filepath = os.path.join(out, "")
        bpy.ops.render.render(animation=True)
    print(f"TOTAL_QUADROS={total}")
