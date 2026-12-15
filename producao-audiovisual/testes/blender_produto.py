"""Checagens no Blender do produto em uso (rodado por test_blender.py): rolo e tira de fita de velcro,
usar_produto + close_produto (rosto e produto no terço de cima, fora da legenda), baixar_produto com o cotovelo
dobrado e segurar_vivo (sem BRACO_DURO).

  BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh) blender -b --factory-startup \\
    --python producao-audiovisual/testes/blender_produto.py -- saida.json
"""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "blender"))
sys.path.insert(0, str(AQUI.parent / "esteira"))

import bpy  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Vector  # noqa: E402

import verificar  # noqa: E402
from estudio import base, objetos, telemetria  # noqa: E402
from estudio.animacao import maos as H  # noqa: E402
from estudio.animacao.poses import parado  # noqa: E402
from estudio.camera import Camera  # noqa: E402
from estudio.protagonista import Protagonista  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402

saida = sys.argv[sys.argv.index("--") + 1]
res = {}

base.limpar()
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y = 720, 1280
T = Tempo.fixo(9.0)
M = Protagonista.paleta("moletom")
p = Protagonista(M, T, figurino="moletom")
parado(p, 0)

# 1) rolo e tira de fita: malha com materiais de velcro, rolo bem mais largo (diâmetro) que a fita
rolo = objetos.rolo_fita()
rolo.location = (0.3, -0.3, 0.9)
rolo.keyframe_insert("location", frame=1)
rolo.keyframe_insert("rotation_euler", frame=1)
res["rolo_mats"] = sorted(m.name for m in rolo.data.materials)
reto = objetos.rolo_fita(inclinacao=0.0, ponta_solta=False, nome="rolo_reto")
res["rolo_razao_diametro_largura"] = round(reto.dimensions.x / max(1e-6, reto.dimensions.y), 2)
reto.hide_render = True
tira = objetos.tira_fita()
res["tira_vertices"] = len(tira.data.vertices)
res["tira_mats"] = sorted(m.name for m in tira.data.materials)

# 2) usar_produto + close_produto: rosto e produto no terço de cima do quadro (acima da legenda, 58%)
CAM = Vector((0.0, -3.0, 1.3))
cam = Camera(T, planos={"medio": {"posicao": tuple(CAM), "alvo": (0, 0, 1.1), "lente": 30}})
cam.plano(0, "medio", corte=False)
t_uso = 1.5
pos = H.usar_produto(p, rolo, t_uso, CAM)
cabeca = p.rig.matrix_world @ p.rig.pose.bones["cabeca"].head if "cabeca" in p.rig.pose.bones else \
    p.cranio.matrix_world.translation
cam.close_produto(t_uso - 0.1, [cabeca, pos])
sc.frame_set(T.F(t_uso + 0.5))
bpy.context.view_layer.update()
cabeca = p.cranio.matrix_world.translation.copy()
v_rosto = world_to_camera_view(sc, cam.obj, cabeca)
v_prod = world_to_camera_view(sc, cam.obj, rolo.matrix_world.translation)
# world_to_camera_view: y=0 embaixo, 1 em cima; a fração a partir do topo é 1 - y
res["close_rosto_do_topo"] = round(1 - v_rosto.y, 3)
res["close_produto_do_topo"] = round(1 - v_prod.y, 3)
res["close_produto_x"] = round(v_prod.x, 3)

# 3) baixa ~2 s depois com o cotovelo dobrado e segura viva até o fim: sem BRACO_DURO nem braço no corpo
fim_baixa = H.baixar_produto(p, t_uso + 2.0)
H.segurar_vivo(p, "d", fim_baixa + 0.1, T.total / T.fps - 0.2)
cam.plano(fim_baixa, "medio")
bracos = telemetria.bracos([p], T.total, 2)
depois = [b for b in bracos if b["lado"] == "d" and b["quadro"] >= T.F(fim_baixa + 0.2)]
res["angulo_cotovelo_baixado_max"] = max(b["angulo"] for b in depois)
prob, _ = verificar.conferir_bracos({"passo_corpo": 2, "bracos": bracos}, T.fps)
res["braco_duro"] = prob
res["interpenetracao"] = len([x for x in telemetria.interpenetracao([p], T.total, 4) if x["quadro"] >= T.F(0.5)])
res["cotovelos"] = len(telemetria.cotovelos([p], T.total, 4))

# 4) a checagem pega o braço congelado no ar e o esticado no limite
p.alvo("e", 4.0, -0.75, -0.2, 1.3)                 # longe do ombro: estica
p.alvo("e", 6.5, -0.75, -0.2, 1.3)
prob, _ = verificar.conferir_bracos({"passo_corpo": 2, "bracos": telemetria.bracos([p], T.total, 2)}, T.fps)
res["braco_forcado"] = prob

Path(saida).write_text(json.dumps(res, ensure_ascii=False, indent=1))
print("RESULTADO", json.dumps(res, ensure_ascii=False))
