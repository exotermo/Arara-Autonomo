"""Vitrine da biblioteca de animação: o protagonista entra andando na sala, vira para a câmera,
acena, pega o copo da mesa, mostra, dá de ombros e termina com um facepalm — falando uma frase
de teste (Kokoro pm_santa) com lábios sincronizados, piscadas, respiração e microsacadas.

  # narração de teste (texto neutro, sem produto real):
  .venv-kokoro/bin/python -I producao-audiovisual/esteira/narracao.py \\
      --texto "Oi! Olha só esse copo. Bonito, né? Sei lá!" \\
      --pausas '[{"apos": "Oi", "segundos": 0.6}, {"apos": "copo", "segundos": 0.7}, {"apos": "né", "segundos": 0.8}]' \\
      --wav experimentos/vitrine/saida/narracao.wav --palavras experimentos/vitrine/saida/palavras.json
  # quadros:
  BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh) blender -b --factory-startup \\
      --python experimentos/vitrine/vitrine.py -- --out experimentos/vitrine/saida/frames --res 540 --samples 16
"""
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1] / "producao-audiovisual/blender"))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from acervo import montar_cenario  # noqa: E402
from estudio import base, luzes, render  # noqa: E402
from estudio.animacao import base as vida  # noqa: E402
from estudio.animacao import locomocao as L  # noqa: E402
from estudio.animacao import maos as H  # noqa: E402
from estudio.animacao import reacoes as R  # noqa: E402
from estudio.animacao.poses import maos, parado  # noqa: E402
from estudio.camera import Camera  # noqa: E402
from estudio.protagonista import Protagonista  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402

args = render.argumentos("vitrine", lambda ap: ap.add_argument("--palavras", default=str(AQUI / "saida/palavras.json")))
base.limpar()
T = Tempo(args.palavras, atraso=3.4, cauda=1.6)
W = T.W
sc = bpy.context.scene

M = Protagonista.paleta("moletom")
objs = montar_cenario({"comodo": {"ativo": "sala_dia"},
                       "objetos": [{"ativo": "mesa", "pos": [-0.75, 0.75, 0]},
                                   {"ativo": "copo", "nome": "copo", "sobre": "mesa.tampo", "deslocar": [0.5, -0.22, 0]},
                                   {"ativo": "suculenta", "sobre": "mesa.tampo", "deslocar": [-0.3, 0.1, 0]}]}, M)
copo = bpy.data.objects["ativo_copo"]
luzes.tres_pontos_dia(foco=(0, 0.3, 1.0))

p = Protagonista(M, T, figurino="moletom", raiz=(1.7, -0.05, 0))
INICIO, CHEGA = (1.7, -0.05), (0.1, 0.32)
p.raiz.rotation_mode = "XYZ"
parado(p, 0)
p.expressao(0, "sorriso", (0.015, 4), p.ABERTO, 1.0, peso=0.5)

# 1) entra andando e vira para a câmera
chegou = L.andar(p, 0.3, [INICIO, (0.7, 0.05), CHEGA])
virou = L.virar(p, chegou + 0.05, (0, -1), 0.45)
cam_pos = Vector((0.05, -2.45, 1.38))

# 2) "Oi!": acena com a direita olhando a câmera
t_oi = W("Oi")
maos(p, "d", t_oi - 0.2, 0.3, -0.15, 1.45, polo=(0.6, 0.1, -0.1))
p.mira("d", t_oi - 0.2, 1.0, (0.38, -0.2, 2.2))
p.gesto("d", t_oi - 0.2, "aberta")
for k, dx in enumerate((0.0, 0.05, -0.03, 0.05, -0.02)):
    p.mira("d", t_oi + 0.12 * k, 1.0, (0.38 + dx * 3, -0.2, 2.2))
R.olhar_camera(p, t_oi, cam_pos, duracao=0.5, expressao="sorriso", volta=False)
parado(p, W("Olha") - 0.15, pernas=False, corpo=False)

# 3) "Olha só esse copo": pega o copo com a esquerda e mostra
pc = copo.matrix_world.translation.copy()
pega = W("Olha") + 0.15
alc = H.mundo_para_raiz(p, pega, pc + Vector((0.055, -0.02, 0.05)))
p.alvo("e", pega - 0.25, *(alc + Vector((0.05, -0.08, 0.1))))
p.alvo("e", pega, *alc)
p.mira("e", pega, 1.0, alc + Vector((-0.3, 0.0, 0.05)))
p.gesto("e", pega - 0.25, "aberta")
p.gesto("e", pega, "agarrar")
vida.olhar_para(p, pega - 0.2, pc)
H.pegar(p, copo, "e", pega + 0.04)
mostra = W("copo")
p.alvo("e", mostra, -0.2, -0.42, 1.22)
p.polo("e", mostra, -0.6, 0.1, -0.3)
p.mira("e", mostra, 1.0, (-0.15, -0.5, 1.9))          # dedos para cima: o copo aparece de lado
p.coluna(mostra, 4, 0, -10)
vida.olhar_para(p, mostra + 0.1, (-0.1, -0.15, 1.25))
p.expressao(mostra, "malicia", (0.02, 8), -50.0, 1.0, peso=0.7)

# 4) "Bonito, né?": olha para a câmera
R.olhar_camera(p, W("Bonito"), cam_pos, duracao=0.9, expressao="sorriso")

# 5) "Sei lá!": dá de ombros (o copo vai junto) e termina com facepalm
fim_sl = R.sei_la(p, W("Sei"), partida=False)
p.mira("e", fim_sl, 0.0)
R.facepalm(p, fim_sl + 0.15, lado="d", partida=False, segurar=10)

# vida automática por último (lê as curvas)
print("VIDA", vida.vida(p))

# câmera: acompanha a entrada e fecha no plano médio
cam = Camera(T, lente=30, fstop=4.0)
cam.pose(0, (0.6, -2.7, 1.45), (0.9, 0.2, 0.95), Vector((1.4, 0, 1.2)))
cam.pose(chegou, cam_pos, (0.0, 0.3, 1.05), Vector((0.1, 0.3, 1.3)))
cam.lente(0, 30)
cam.lente(chegou, 35)
cam.pose(W("Bonito"), cam_pos + Vector((0.0, 0.35, 0.02)), (0.02, 0.3, 1.1), Vector((0.1, 0.3, 1.3)))

sc.frame_set(1)
render.configurar(args, T.total)
render.narracao_no_blend(str(AQUI / "saida/narracao.wav"), T.F(T.atraso))
render.executar(args, T.total)
