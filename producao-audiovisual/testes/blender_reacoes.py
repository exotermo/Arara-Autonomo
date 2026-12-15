"""Cada reação da biblioteca, sozinha, sem mão ou braço atravessando o corpo (rodado por test_blender.py).
O modelo de cena usa susto, sei_la, facepalm e comemorar como ponto de partida: se uma delas atravessa a cabeça,
todo episódio novo começa reprovado com INTERPENETRACAO.

  BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh) blender -b --factory-startup \\
    --python producao-audiovisual/testes/blender_reacoes.py -- saida.json
"""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "blender"))

from estudio import base, telemetria  # noqa: E402
from estudio.animacao import reacoes as R  # noqa: E402
from estudio.animacao.poses import parado  # noqa: E402
from estudio.protagonista import Protagonista  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402

saida = sys.argv[sys.argv.index("--") + 1]
res = {}
for nome in ("susto", "sei_la", "facepalm", "comemorar", "raiva", "cochilar", "desmaiar"):
    base.limpar()
    T = Tempo.fixo(4.0)
    p = Protagonista(Protagonista.paleta("moletom"), T, figurino="moletom")
    parado(p, 0)
    getattr(R, nome)(p, 1.2)
    res[nome] = len(telemetria.interpenetracao([p], T.total, 2))
Path(saida).write_text(json.dumps(res))
print("RESULTADO", json.dumps(res))
