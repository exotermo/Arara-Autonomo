"""Modelo de cena para episódios vindos do agente de roteiro (ponto de partida do Claude).

Roda como está: monta o cenário do preset (cenario.json ao lado), põe o protagonista na marca,
corta entre os planos do preset e encaixa uma reação em cada beat do roteiro (pacote.json ao lado),
com o produto em destaque e o olhar para a câmera no fim. O Claude adapta as ações ao texto.

  blender -b --factory-startup --python cena.py -- --palavras <saida>/palavras.json --out <saida>/frames
"""
import json
import math
import sys
from pathlib import Path

import bpy

AQUI = Path(__file__).resolve().parent
RAIZ_REPO = next(p for p in AQUI.parents if (p / "producao-audiovisual").is_dir())
sys.path.insert(0, str(RAIZ_REPO / "producao-audiovisual/blender"))

from mathutils import Vector  # noqa: E402

from acervo import montar_cenario  # noqa: E402
from estudio import base, render, telemetria  # noqa: E402
from estudio.animacao import base as vida  # noqa: E402
from estudio.animacao import maos as H  # noqa: E402
from estudio.animacao import reacoes as R  # noqa: E402
from estudio.animacao.logica import rumo_de  # noqa: E402
from estudio.animacao.poses import parado  # noqa: E402
from estudio.camera import Camera  # noqa: E402
from estudio.luzes import luz  # noqa: E402
from estudio.materiais import principled  # noqa: E402
from estudio.protagonista import Protagonista  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402

args = render.argumentos("episódio do agente de roteiro",
                         lambda ap: (ap.add_argument("--palavras", required=True),
                                     ap.add_argument("--atraso", type=float, default=0.35),
                                     ap.add_argument("--cauda", type=float, default=0.9)))
base.limpar()
sc = bpy.context.scene
T = Tempo(args.palavras, atraso=args.atraso, cauda=args.cauda)
sc.frame_start, sc.frame_end = 1, T.total
PACOTE = json.loads((AQUI / "pacote.json").read_text(encoding="utf-8"))
SPEC = json.loads((AQUI / "cenario.json").read_text(encoding="utf-8"))


def instante(palavra, padrao):
    """Instante da palavra na narração; se o Kokoro dividir a palavra de outro jeito, usa o padrão."""
    try:
        return T.W(palavra)
    except (KeyError, IndexError):
        return padrao


# =================================================================== cenário e protagonista
fig, avental = SPEC.get("figurino", "moletom"), SPEC.get("avental", False)
M = Protagonista.paleta(fig, avental)
objs = montar_cenario(SPEC, M)
if SPEC.get("luz"):
    from estudio import luzes
    luzes.PRESETS[SPEC["luz"]["preset"]](**SPEC["luz"].get("params", {}))
marca = SPEC["marcas"]["protagonista"]
p = Protagonista(M, T, figurino=fig, avental=avental, raiz=(*marca["pos"], 0.0))
p.raiz.rotation_mode = "XYZ"
p.raiz.rotation_euler.z = rumo_de(*marca.get("rumo", (0, -1)))
p.raiz.keyframe_insert("rotation_euler", frame=1)
p.raiz.keyframe_insert("location", frame=1)
parado(p, 0)
p.expressao(0, "sorriso", (0.015, 4), p.ABERTO, 1.0, peso=0.5)

# Produto genérico (caixa com a cor do episódio), escondido ao lado do protagonista até o destaque.
r = marca.get("rumo", (0, -1))
frente = Vector((r[0], r[1], 0)).normalized()
lado = Vector((-frente.y, frente.x, 0))
PRODUTO0 = Vector((*marca["pos"], 0.0)) + lado * 0.45 + frente * 0.1 + Vector((0, 0, 0.9))
produto = base.prim("cube", "produto", principled("produto", (0.1, 0.55, 0.9), 0.35), tuple(PRODUTO0),
                    (0.07, 0.035, 0.1))

cam = Camera(T, planos=SPEC["planos"], fstop=5.6)
cam_pos = Vector(SPEC["planos"]["medio"]["posicao"])

# =================================================================== ações nos beats
beats = PACOTE.get("roteiro", {}).get("beats", [])
fim_fala = T.fim - args.cauda
n = max(1, len(beats))
reacoes = [R.susto, R.sei_la, R.facepalm, R.comemorar]
livre = 0.15                                   # instante a partir do qual o boneco está livre
planos = ["geral", "medio"]                     # o "close" dos presets fica colado no rosto: só para gag
cam.plano(0, "geral", corte=False)
# Contrato 0.3: a fala com mostra_produto é onde o produto aparece (só a primeira; depois ele fica na mão).
# Pacotes antigos (sem o campo) mostram no penúltimo beat.
i_produto = next((i for i, b in enumerate(beats) if b.get("mostra_produto")), max(0, len(beats) - 2))
mostrado = False
for i, beat in enumerate(beats):
    t = max(livre, instante(beat.get("ancora", ""), fim_fala * i / n))
    if i > 0 or i == i_produto:
        # o produto é mostrado no "medio" (no "geral" ele fica minúsculo: PRODUTO_ILEGIVEL) e o plano segue
        # "medio" até o fim, para o produto não sair de quadro
        # Só a abertura fica no "geral": as gags e o produto vão no "medio" (no celular o geral fica minúsculo)
        nome_plano = "medio"
        if nome_plano in SPEC["planos"]:
            cam.plano(max(0.05, t - 0.1), nome_plano)
    if i == i_produto and not mostrado:        # produto em destaque, preso na mão e com luz própria
        # pega o produto 0,5 s antes; ao lado do rosto (fora da legenda e longe da boca); devolve a posição
        H.mostrar_produto(p, produto, t, cam_pos, altura=1.3, lateral=0.2)
        mostrado = True
        livre = t + 1.2
        # depois de ~2,8 s erguido, desce o produto para o lado do peito (ainda na mão): o braço não fica
        # parado no ar o vídeo todo e o rosto fica livre
        t_baixa = min(t + 2.8, max(t + 1.6, fim_fala - 0.6))
        H.baixar_produto(p, t_baixa)
        spot = luz("luz_produto", "SPOT", 0, (1.0, 0.95, 0.85), PRODUTO0 + Vector((0.3, -0.5, 0.7)), PRODUTO0, 0.05)
        spot.data.spot_size = math.radians(35)
        for s, e in ((0, 0), (t - 0.04, 0), (t, 80), (livre, 80), (livre + 0.04, 0)):
            spot.data.energy = e
            spot.data.keyframe_insert("energy", frame=T.F(max(0, s)))
        base.interpolacao(spot.data, "CONSTANT")
    elif i == len(beats) - 1:                  # fim: quebra da quarta parede (o produto continua na mão)
        livre = R.olhar_camera(p, t, cam_pos) + 0.1
    elif mostrado:                             # depois de mostrado, só reações de cabeça (o produto segue na mão)
        livre = R.olhar_camera(p, t, cam_pos, expressao="sorriso") + 0.1
    else:
        livre = reacoes[i % len(reacoes)](p, t) + 0.1
    if i == 0:                                  # tremor no primeiro susto (tom caótico)
        cam.tremor(t, t + 0.5, intensidade=0.012, velocidade=3.0, rotacao=0.03, semente=1)

vida.vida(p)                                    # fala, piscadas, respiração: sempre por último

# =================================================================== render
sc.frame_set(1)
render.configurar(args, T.total)
if args.telemetria:
    # rosto e produto (legenda e PRODUTO_ILEGIVEL) + braço dentro do corpo (INTERPENETRACAO)
    telemetria.exportar_com_corpo(args.telemetria, {"rosto": p.objetos_rosto(), "produto": [produto]}, T.total, [p])
render.executar(args, T.total)
