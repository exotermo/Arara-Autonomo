"""Teste visual do rig completo: mesma cena da regressão v3, com poses que o rig
clássico não fazia (coluna, joelhos, punho, gestos, braço de borracha).

  blender -b --factory-startup --python producao-audiovisual/testes/demo_rig.py -- --out <dir> --frames 1,25,49,73,97
Quadro 1: descanso (deve igualar o clássico). 25: coluna + joelho + punho. 49: gestos.
73: braço de borracha + espalhada. 97: agachado com coluna lateral.
"""
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(AQUI.parent / "blender"))

from estudio import base, camera, cenario_sala, luzes, materiais, personagem, render  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402

args = render.argumentos("teste do rig")
base.limpar()
t = Tempo(RAIZ / "experimentos/animacao-01/v3/palavras.json")
M = materiais.paleta()
cenario_sala.sala(M, mesa=False)
p = personagem.Personagem(M, t, raiz=(0.02, 0.4, 0.0))
S = t.S
p.expressao(0, "sorriso", (0.01, 4), p.ABERTO)
for lado, s in (("e", -1), ("d", 1)):
    p.alvo(lado, S(1), 0.3 * s, -0.05, 0.75)
    p.polo(lado, S(1), 0.6 * s, 0.35, 0.45)
    p.gesto(lado, S(1), "relaxada")
    p.punho(lado, S(1))
    p.borracha(lado, S(1), 0.0)
    p.perna(lado, S(1), (0.095 * s, 0, 0.11), (0.095 * s, -0.6, 0.42))
p.coluna(S(1))
p.raiz_em(S(1), pos=p.RAIZ0)
# 25: dobra para a frente, joelho esquerdo erguido, punho direito flexionado, aponta
p.coluna(S(25), 35, 10, 15)
p.perna("e", S(25), (-0.12, -0.25, 0.4), (-0.1, -0.8, 0.6))
p.alvo("d", S(25), 0.35, -0.45, 1.0)
p.punho("d", S(25), 50, 20)
p.gesto("d", S(25), "apontar")
p.gesto("e", S(25), "punho")
# 49: joia e garra, coluna para trás
p.coluna(S(49), -20, -10, -20)
p.perna("e", S(49), (-0.095, 0, 0.11))
p.alvo("d", S(49), 0.3, -0.35, 1.25)
p.alvo("e", S(49), -0.3, -0.35, 1.25)
p.punho("d", S(49), -30, 0)
p.gesto("d", S(49), "joia")
p.gesto("e", S(49), "garra")
# 73: borracha + espalhada
p.coluna(S(73), 0, 0, 0)
for lado, s in (("e", -1), ("d", 1)):
    p.alvo(lado, S(73), 0.45 * s, -0.2, 1.0)
    p.borracha(lado, S(73), 0.12)
    p.gesto(lado, S(73), "espalhada")
# 97: agachado
p.raiz_em(S(97), pos=p.RAIZ0 + base.Vector((0, 0, -0.18)))
for lado, s in (("e", -1), ("d", 1)):
    p.perna(lado, S(97), (0.12 * s, 0, 0.29), (0.25 * s, -0.8, 0.6))
    p.borracha(lado, S(97), 0.0)
    p.gesto(lado, S(97), "agarrar")
    p.alvo(lado, S(97), 0.22 * s, -0.3, 0.7)
p.coluna(S(97), 25, 15, 0)
cam = camera.Camera(t)
cam.pose(0, (0.15, -2.6, 1.2), (0.02, 0.4, 0.85), p.RAIZ0 + p.CAB)
luzes.tres_pontos_dia()
render.configurar(args, 100)
render.executar(args, 100)
