"""Checagens no Blender do corpo como obstáculo e do produto preso na mão (rodado por test_blender.py).

  BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh) blender -b --factory-startup \\
    --python producao-audiovisual/testes/blender_corpo.py -- saida.json
"""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "blender"))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from estudio import base, telemetria  # noqa: E402
from estudio.animacao import maos as H  # noqa: E402
from estudio.animacao.poses import parado  # noqa: E402
from estudio.materiais import principled  # noqa: E402
from estudio.protagonista import Protagonista  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402

saida = sys.argv[sys.argv.index("--") + 1]
res = {}

base.limpar()
T = Tempo.fixo(4.0)
M = Protagonista.paleta("camiseta_bermuda")
p = Protagonista(M, T, figurino="camiseta_bermuda")
mesa_produto = base.prim("cube", "produto", principled("produto", (0.1, 0.5, 0.9), 0.4), (0.32, -0.28, 0.9),
                         (0.05, 0.03, 0.08))
longe = base.prim("cube", "longe", principled("longe", (0.9, 0.2, 0.2), 0.4), (2.0, 1.5, 0.05), (0.05, 0.05, 0.05))
for o in (mesa_produto, longe):
    o.keyframe_insert("location", frame=1)
    o.keyframe_insert("rotation_euler", frame=1)
CAM = Vector((0.0, -3.2, 1.2))
parado(p, 0)

# 1) alvo pedido dentro do peito vai para a superfície
p.alvo("e", 0.5, 0.0, 0.0, 1.0)
alvo = p.alvos["e"]
bpy.context.scene.frame_set(T.F(0.5))
res["alvo_peito_y"] = round(alvo.location.y, 3)
res["ajustes_mao"] = getattr(p, "ajustes_mao", 0)

# 2) produto preso na mão: pega, apresenta e balança só pelo alvo da mão
H.mostrar_produto(p, mesa_produto, 1.5, CAM)
for k, t in enumerate((1.8, 2.1, 2.4, 2.7)):
    bpy.context.scene.frame_set(T.F(t))
    a = p.alvos["d"].location.copy()
    p.alvo("d", t, a.x + (0.03 if k % 2 else -0.03), a.y, a.z + (0.02 if k % 2 else -0.02))
distancias = []
for fr in range(T.F(1.5), T.F(2.9)):
    bpy.context.scene.frame_set(fr)
    bpy.context.view_layer.update()
    mao = p.rig.matrix_world @ p.rig.pose.bones["mao_d"].head
    distancias.append((mesa_produto.matrix_world.translation - mao).length)
res["dist_mao_produto_var_mm"] = round((max(distancias) - min(distancias)) * 1000, 2)
bpy.context.scene.frame_set(T.F(1.5))
bpy.context.view_layer.update()
frente = (mesa_produto.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()
para_cam = (CAM - mesa_produto.matrix_world.translation).normalized()
res["produto_virado_para_camera"] = round(frente.dot(para_cam), 3)

# 2b) lateral leva o produto para o lado da mão que segura (antes cruzava o corpo)
lat = base.prim("cube", "lateral", principled("lateral", (0.9, 0.8, 0.1), 0.4), (-0.32, -0.28, 0.9), (0.05, 0.03, 0.08))
lat.keyframe_insert("location", frame=1)
lat.keyframe_insert("rotation_euler", frame=1)
H.mostrar_produto(p, lat, 3.0, CAM, lado="e", altura=1.3, lateral=0.2)
bpy.context.scene.frame_set(T.F(3.0))
bpy.context.view_layer.update()
ombro_e = p.rig.matrix_world @ p.rig.pose.bones["braco_e"].head
res["lateral_lado_da_mao"] = (lat.matrix_world.translation.x - p.raiz.matrix_world.translation.x) * (
    1 if ombro_e.x > p.raiz.matrix_world.translation.x else -1)

# 2c) cotovelos espelhados: mãos à frente do peito, cada uma do seu lado; nenhum cotovelo para dentro
for lado, s_ in (("e", -1), ("d", 1)):
    p.alvo(lado, 3.8, 0.22 * s_, -0.30, 1.0)
res["cotovelos_frente"] = len([x for x in telemetria.cotovelos([p], T.total, 2) if x["quadro"] >= T.F(3.8)])

# 3) produto fora de alcance: erro claro, em vez de voar até a mão
try:
    H.mostrar_produto(p, longe, 3.5, CAM, lado="e")
    res["longe_erro"] = None
except ValueError as e:
    res["longe_erro"] = str(e)[:120]

# 4) a cena inteira (alvo pedido no peito, produto apresentado e balançado) sem braço dentro do corpo
# (a partir de 0,5 s: a mão vai do descanso ao peito em 0,5 s e, no meio da transição, o polo ainda está
# interpolando; a esteira pega esses quadros em cena real, aqui o teste é da pose estabilizada)
res["interpenetracao_corrigida"] = len([x for x in telemetria.interpenetracao([p], T.total, 4) if x["quadro"] >= T.F(0.5)])

# 5) a checagem pega o erro quando o alvo é forçado para dentro do peito
p.alvo("e", 3.6, 0.0, 0.0, 1.0, livre=True)
res["interpenetracao_forcada"] = len([x for x in telemetria.interpenetracao([p], T.total, 4)
                                      if x["quadro"] >= T.F(3.5)])

Path(saida).write_text(json.dumps(res, ensure_ascii=False, indent=1))
print("RESULTADO", json.dumps(res, ensure_ascii=False))
