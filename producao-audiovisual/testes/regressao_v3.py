"""Regressão visual: sala + personagem montados pela biblioteca `estudio` no quadro 12 da v3.

Reproduz a pose inicial da v3 (cantarolando, mãos apoiadas, câmera do início) para
comparar com experimentos/animacao-01/v3/saida/frames/0012.png.

  BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh) \
  blender -b --factory-startup --python producao-audiovisual/testes/regressao_v3.py -- --out <dir> --frames 12
"""
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(AQUI.parent / "blender"))

from mathutils import Vector  # noqa: E402

from estudio import base, camera, cenario_sala, luzes, materiais, personagem, render  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402

args = render.argumentos("regressão v3", lambda ap: ap.add_argument("--rig", default="classico",
                                                                     choices=["classico", "completo"]))
base.limpar()
t = Tempo(RAIZ / "experimentos/animacao-01/v3/palavras.json")
M = materiais.paleta()
cenario_sala.sala(M)
p = personagem.Personagem(M, t, raiz=(0.02, 0.66, 0.0), rig=args.rig)
p.expressao(0, "malicia", (0.0, 4), p.SONOLENTO, peso=0.4)
p.olhar(0, -12, -5)
p.raiz_em(0, pos=p.RAIZ0)
p.pose_corpo(0, (6, 0, 0))
for i, s in enumerate((0.0, 0.45, 0.9)):
    p.pose_corpo(s, (7, 2.5 * (-1 if i % 2 else 1), 0), (4, 6 * (1 if i % 2 else -1), 0))
Y_BORDA = cenario_sala.MESA_Y - p.RAIZ0.y
for lado, x in (("e", -0.24), ("d", 0.24)):
    p.alvo(lado, 0, x, Y_BORDA - 0.07, cenario_sala.MESA_Z + 0.04)
    s = -1 if lado == "e" else 1
    p.polo(lado, 0, 0.32 * s, 0.7, 0.25)
    p.dedos_pose(lado, 0, personagem.RELAX, 10)
cam = camera.Camera(t)
cab = p.RAIZ0 + p.CAB
cam.pose(0, (0.2, -2.75, 1.65), (0.08, 0.25, 1.0), cab)
luzes.tres_pontos_dia()
render.configurar(args, t.total)
render.executar(args, t.total)
