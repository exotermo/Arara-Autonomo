"""Argumentos comuns, configuração EEVEE/AgX e execução do render (v3/cena.py, linhas 26–41 e 1480–1540)."""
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
