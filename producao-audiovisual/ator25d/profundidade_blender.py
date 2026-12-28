"""Monta o ator 2.5D no Blender e renderiza a prévia (roda dentro do Blender):

  BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh) blender -b --factory-startup --python profundidade_blender.py -- \\
      --pasta <pasta com png/ e ator25d.json> --out <pasta dos quadros> [--res 540] [--frames 96]

Cada camada vira um plano numa profundidade fixa pelo papel; cabeça e rosto giram juntos no pescoço, os braços balançam no ombro,
o corpo respira, os olhos piscam e a boca fala trocando de camada. A câmera faz um arco curto para mostrar a paralaxe.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ESCALA = 2.0   # a tela de 1024 px vira 2 unidades de lado
FPS = 24


def args():
    argv = sys.argv[sys.argv.index("--") + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--pasta", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--res", type=int, default=540)
    ap.add_argument("--frames", type=int, default=96)
    ap.add_argument("--so", default="", help="quadros avulsos, ex.: 1,41,58,90 (grava quadro-NNN.png)")
    ap.add_argument("--amostras", type=int, default=16)
    return ap.parse_args(argv)


def mundo_xz(px, py, tela):
    return (px / tela - 0.5) * ESCALA, (0.5 - py / tela) * ESCALA


def material(nome, caminho):
    m = bpy.data.materials.new(nome)
    m.use_nodes = True
    m.surface_render_method = "BLENDED"
    m.use_backface_culling = False
    nt = m.node_tree
    nt.nodes.clear()
    img = bpy.data.images.load(str(caminho))
    img.alpha_mode = "STRAIGHT"
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image, tex.interpolation = img, "Linear"
    emis = nt.nodes.new("ShaderNodeEmission")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    saida = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(tex.outputs["Color"], emis.inputs["Color"])
    nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(emis.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], saida.inputs["Surface"])
    return m


def plano(nome, caminho, y):
    bpy.ops.mesh.primitive_plane_add(size=ESCALA)
    o = bpy.context.active_object
    o.name = nome
    o.rotation_euler = (math.radians(90), 0, 0)
    o.location = (0, y, 0)
    o.data.materials.append(material("m-" + nome, caminho))
    return o


def chave(obj, quadro, **valores):
    for k, v in valores.items():
        setattr(obj, k, v)
        obj.keyframe_insert(data_path=k, frame=quadro)


def main():
    a = args()
    bpy.ops.wm.read_factory_settings(use_empty=True)   # sem o cubo, a luz e a câmera padrão
    spec = json.loads((Path(a.pasta) / "ator25d.json").read_text(encoding="utf-8"))
    tela = spec["tela"]
    total = a.frames
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end, sc.render.fps = 1, total, FPS
    sc.render.resolution_x = sc.render.resolution_y = a.res
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = a.amostras
    sc.render.film_transparent = False
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGB"
    try:
        sc.view_settings.view_transform, sc.view_settings.look = "Standard", "None"
    except TypeError:
        print("AVISO: OCIO indisponível; cores podem sair lavadas (use blender/ocio.sh via BLENDER_OCIO)")
    fundo = bpy.data.worlds.new("fundo")
    fundo.use_nodes = True
    fundo.node_tree.nodes["Background"].inputs["Color"].default_value = (0.90, 0.92, 0.95, 1)
    sc.world = fundo

    # planos + pivôs: cada camada fica filha de um vazio posto no pivô, para girar em torno dele
    vazios, planos = {}, {}
    for c in spec["camadas"]:
        papel = c["papel"]
        px, pz = mundo_xz(c["pivo"][0], c["pivo"][1], tela)
        v = bpy.data.objects.new("pivo-" + papel, None)
        sc.collection.objects.link(v)
        v.location = (px, -c["z"], pz)
        p = plano(papel, Path(a.pasta) / c["arquivo"], 0)
        p.parent = v
        p.location = (-px, 0, -pz)   # o plano continua cobrindo a tela inteira, só que preso ao pivô
        vazios[papel], planos[papel] = v, p
    cab = vazios["cabeca"]
    for papel in ("olhos", "olhos_fechados", "boca", "boca_aberta", "acessorio"):
        if papel in vazios:   # o rosto acompanha a cabeça: o vazio do rosto passa a ser filho do vazio da cabeça, mantendo a posição
            w = vazios[papel].matrix_world.copy()
            vazios[papel].parent = cab
            vazios[papel].matrix_world = w

    # movimento por papel (senoides; períodos que fecham no total de quadros para o laço voltar ao começo)
    def ciclo(n):
        return [2 * math.pi * (f - 1) / total * n for f in range(1, total + 1)]
    fases = ciclo(1)
    base_cab = cab.location.copy()
    for f, ph in enumerate(fases, 1):
        chave(vazios["corpo"], f, scale=(1, 1, 1 + 0.014 * math.sin(ph)))
        chave(cab, f, rotation_euler=(0, math.radians(2.6) * math.sin(ph + 0.6), 0), location=(base_cab.x, base_cab.y, base_cab.z + 0.012 * math.sin(2 * ph)))
        if "braco_tras" in vazios:
            chave(vazios["braco_tras"], f, rotation_euler=(0, math.radians(5) * math.sin(ph + math.pi), 0))
        if "braco_frente" in vazios:
            chave(vazios["braco_frente"], f, rotation_euler=(0, math.radians(5) * math.sin(ph), 0))
    # piscar e falar: troca de camada (a que sai some do render; a que entra aparece)
    pisca = set(range(int(total * 0.40), int(total * 0.40) + 3))
    fala = {f for f in range(int(total * 0.57), int(total * 0.93)) if ((f - int(total * 0.57)) // 3) % 2 == 0}
    for f in range(1, total + 1):
        for papel, escondido in (("olhos", f in pisca), ("olhos_fechados", f not in pisca), ("boca", f in fala), ("boca_aberta", f not in fala)):
            if papel in planos:
                planos[papel].hide_render = planos[papel].hide_viewport = escondido
                planos[papel].keyframe_insert(data_path="hide_render", frame=f)
    # câmera em arco: ±8° em volta do personagem
    cam_d = bpy.data.cameras.new("cam")
    cam_d.lens = 70
    cam = bpy.data.objects.new("cam", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    dist = 4.0
    alvo = bpy.data.objects.new("alvo", None)
    sc.collection.objects.link(alvo)
    alvo.location = (0, 0, 0)
    tr = cam.constraints.new("TRACK_TO")
    tr.target, tr.track_axis, tr.up_axis = alvo, "TRACK_NEGATIVE_Z", "UP_Y"
    for f, ph in enumerate(fases, 1):
        ang = math.radians(8) * math.sin(ph - math.pi / 2)
        chave(cam, f, location=(dist * math.sin(ang), -dist * math.cos(ang), 0.05))

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    quadros = [int(v) for v in a.so.split(",") if v] if a.so else list(range(1, total + 1))
    for f in quadros:
        sc.frame_set(f)
        sc.render.filepath = str(out / f"quadro-{f:03d}.png")
        bpy.ops.render.render(write_still=True)
    print("PROFUNDIDADE_OK", len(quadros))


main()
