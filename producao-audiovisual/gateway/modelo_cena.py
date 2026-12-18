"""Modelo de cena para episódios vindos do agente de roteiro (ponto de partida do Claude).

Roda como está: monta o cenário do preset (cenario.json ao lado), põe o protagonista na marca,
corta entre os planos do preset e encaixa uma reação em cada beat do roteiro (pacote.json ao lado),
com o produto em destaque e o olhar para a câmera no fim. O Claude adapta as ações ao texto.

A encenação (reações, tremor, planos, ritmo do produto, fecho) vem do preset de animação em `preset.json` ao lado
(producao-audiovisual/presets/); sem o arquivo vale o preset "padrao".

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
sys.path.insert(0, str(RAIZ_REPO / "producao-audiovisual/presets"))

import presets as presets_animacao  # noqa: E402
from mathutils import Vector  # noqa: E402

from acervo import montar_cenario  # noqa: E402
from estudio import base, objetos, render, telemetria  # noqa: E402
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
PRESET = presets_animacao.completo(json.loads((AQUI / "preset.json").read_text(encoding="utf-8"))
                                  if (AQUI / "preset.json").exists() else {})


def instante(palavra, padrao):
    """Instante da palavra na narração; se o Kokoro dividir a palavra de outro jeito, usa o padrão."""
    try:
        return T.W(palavra)
    except (KeyError, IndexError):
        return padrao


# =================================================================== cenário e protagonista
fig, avental = PRESET["figurino"] or SPEC.get("figurino", "moletom"), SPEC.get("avental", False)
M = Protagonista.paleta(fig, avental)
objs = montar_cenario(SPEC, M)
if SPEC.get("luz"):
    from estudio import luzes
    luzes.PRESETS[SPEC["luz"]["preset"]](**SPEC["luz"].get("params", {}))
marca = SPEC["marcas"]["protagonista"]
# Motores sobre a cena 3D (marco 109): o explicativo troca o cômodo por fundo infinito; o low-poly dizima tudo no fim.
MOTOR = PRESET["motor"]
if MOTOR == "3d_explicativo":
    from estudio import estilos
    estilos.estudio_infinito(marca, PRESET["visual"]["paleta"])
p = Protagonista(M, T, figurino=fig, avental=avental, raiz=(*marca["pos"], 0.0))
p.raiz.rotation_mode = "XYZ"
p.raiz.rotation_euler.z = rumo_de(*marca.get("rumo", (0, -1)))
p.raiz.keyframe_insert("rotation_euler", frame=1)
p.raiz.keyframe_insert("location", frame=1)
parado(p, 0)
p.expressao(0, "sorriso", (0.015, 4), p.ABERTO, 1.0, peso=0.5)

# Produto ao lado do protagonista até o destaque. Fita/velcro usa o rolo pronto; o resto, uma caixa genérica
# (o Claude modela o produto de verdade a partir de produto.visual).
r = marca.get("rumo", (0, -1))
frente = Vector((r[0], r[1], 0)).normalized()
lado = Vector((-frente.y, frente.x, 0))
PRODUTO0 = Vector((*marca["pos"], 0.0)) + lado * 0.45 + frente * 0.1 + Vector((0, 0, 0.9))
VISUAL = (PACOTE.get("produto") or {}).get("visual", "").lower()
if any(k in VISUAL for k in ("velcro", "fita", "rolo")):
    produto = objetos.rolo_fita(raio=0.1, largura=0.032, nome="produto")
    produto.location = tuple(PRODUTO0)
    produto.keyframe_insert("location", frame=1)
    produto.keyframe_insert("rotation_euler", frame=1)
else:
    grande = 1.0 if PRESET["motor"] == "3d_cartoon" else 1.3     # nos estilos novos o produto aparece mais
    produto = base.prim("cube", "produto", principled("produto", (0.1, 0.55, 0.9), 0.35), tuple(PRODUTO0),
                        (0.07 * grande, 0.035 * grande, 0.1 * grande))

cam = Camera(T, planos=SPEC["planos"], fstop=5.6)
cam_pos = Vector(SPEC["planos"]["medio"]["posicao"])

# =================================================================== ações nos beats
beats = PACOTE.get("roteiro", {}).get("beats", [])
fim_fala = T.fim - args.cauda
n = max(1, len(beats))


def _reacao(nome):
    """A reação do preset; as que podem ficar na pose final (desmaiar) voltam ao repouso, senão o braço atravessa
    o corpo ao interpolar para a reação seguinte."""
    f = getattr(R, nome)
    return (lambda p_, t_: f(p_, t_, volta=True)) if "volta" in f.__code__.co_varnames else f


reacoes = [_reacao(nome) for nome in PRESET["gags"]["reacoes"]]
livre = 0.15                                   # instante a partir do qual o boneco está livre
cam.plano(0, PRESET["abertura"]["plano"], corte=False)
# Contrato 0.3: as falas com mostra_produto são onde o produto aparece (em close, ao lado do rosto); entre elas ele
# fica na mão, baixado. Pacotes antigos (sem o campo) mostram no penúltimo beat.
i_produtos = [i for i, b in enumerate(beats) if b.get("mostra_produto")] or [max(0, len(beats) - 2)]
mostrado = False


def enquadrar_corpo(seg):
    """Plano das gags: cabeça ao quadril no terço de cima (acima da legenda), de onde a câmera do cenário olha.
    Os planos prontos do cenário miram a mobília e podem deixar o protagonista fora de quadro."""
    sc.frame_set(T.F(seg))
    bpy.context.view_layer.update()
    cabeca = p.cranio.matrix_world.translation.copy()
    cam.close_produto(seg, [cabeca, cabeca - Vector((0, 0, 0.9))], direcao=cam_pos - cabeca, ocupacao=0.40,
                      centro_v=0.36, lente=30)


def enquadrar_rosto(seg):
    """Close calculado na cabeça (os planos "close" do cenário miram a mobília, que o fundo infinito tira)."""
    sc.frame_set(T.F(seg))
    bpy.context.view_layer.update()
    cabeca = p.cranio.matrix_world.translation.copy()
    cam.close_produto(seg, [cabeca + Vector((0, 0, 0.12)), cabeca - Vector((0, 0, 0.42))], direcao=cam_pos - cabeca,
                      ocupacao=0.34, centro_v=0.36, lente=40)


def enquadrar_personagem(seg, corte_em):
    """Plano que pega cabeça e produto já baixado (posição medida em `seg`, o fim da descida), cortado em `corte_em`
    (antes da descida começar: se o corte esperasse o fim, o produto cruzaria a faixa da legenda no plano de close)."""
    sc.frame_set(T.F(seg))
    bpy.context.view_layer.update()
    cabeca = p.cranio.matrix_world.translation.copy()
    cam.close_produto(corte_em, [cabeca, produto.matrix_world.translation.copy()], direcao=cam_pos - cabeca,
                      ocupacao=0.36, centro_v=0.24, lente=30)


spot = None
for i, beat in enumerate(beats):
    t = max(livre, instante(beat.get("ancora", ""), fim_fala * i / n))
    if i > 0 and not mostrado:
        # Só a abertura fica no "geral": as gags vão no plano do preset (no celular o geral fica minúsculo)
        if PRESET["gags"]["plano"] == "personagem":
            enquadrar_corpo(max(0.05, t - 0.1))
        elif PRESET["gags"]["plano"] in SPEC["planos"]:
            cam.plano(max(0.05, t - 0.1), PRESET["gags"]["plano"])
    if i in i_produtos:                         # produto em destaque, preso na mão e com luz própria
        # pega o produto 0,5 s antes (a 1ª vez); close com rosto e produto no terço de cima, acima da legenda
        pos = H.usar_produto(p, produto, t, cam_pos)
        sc.frame_set(T.F(t))
        cabeca = p.cranio.matrix_world.translation.copy()
        # mesma direção que usar_produto usou (do personagem para cam_pos): o produto fica ao lado do rosto na imagem
        cam.close_produto(max(0.05, t - 0.1), [cabeca, pos], direcao=cam_pos - cabeca,
                          ocupacao=PRESET["produto"]["ocupacao_close"])
        mostrado = True
        livre = t + 1.2
        # depois de ~2 s erguido, desce para perto do quadril (cotovelo dobrado), reenquadra e a mão segue viva:
        # sem braço esticado nem congelado (BRACO_DURO) e sem o produto sair de quadro
        proximo = next((instante(b.get("ancora", ""), fim_fala) for b in beats[i + 1:]), fim_fala)
        t_baixa = min(t + PRESET["produto"]["baixa_apos_s"], max(t + 1.4, proximo - 0.6))
        fim_baixa = H.baixar_produto(p, t_baixa)
        enquadrar_personagem(fim_baixa, max(0.05, t_baixa - 0.05))
        prox_prod = next((instante(beats[j].get("ancora", ""), fim_fala) for j in i_produtos if j > i), T.fim)
        H.segurar_vivo(p, "d", fim_baixa + 0.1, min(T.fim, prox_prod - 0.6) - 0.3)
        if spot is None:
            spot = luz("luz_produto", "SPOT", 0, (1.0, 0.95, 0.85), pos + Vector((0.3, -0.5, 0.7)), pos, 0.05)
            spot.data.spot_size = math.radians(35)
            spot.data.keyframe_insert("energy", frame=1)
        for s_, e in ((t - 0.04, 0), (t, 80), (t_baixa, 80), (t_baixa + 0.04, 0)):
            spot.data.energy = e
            spot.data.keyframe_insert("energy", frame=T.F(max(0, s_)))
        base.interpolacao(spot.data, "CONSTANT")
    elif i == len(beats) - 1:                  # fecho do preset (padrão: quebra da quarta parede; produto segue na mão)
        livre = (R.olhar_camera(p, t, cam_pos) if PRESET["final"] == "olhar_camera"
                 else _reacao(PRESET["final"])(p, t)) + 0.1
    elif mostrado:                             # depois de mostrado, só reações de cabeça (o produto segue na mão)
        livre = R.olhar_camera(p, t, cam_pos, expressao="sorriso") + 0.1
    else:
        livre = reacoes[i % len(reacoes)](p, t) + 0.1
        if MOTOR != "3d_cartoon":                 # ritmo do preset: cortes entre close e corpo até a próxima fala
            prox = next((instante(b.get("ancora", ""), fim_fala) for b in beats[i + 1:]), fim_fala)
            tc, k = t - 0.1 + PRESET["camera"]["corte_s"], 0
            while tc < prox - 0.6:
                if k % 2 == 0:
                    enquadrar_rosto(tc)
                else:
                    enquadrar_corpo(tc)
                tc += PRESET["camera"]["corte_s"]
                k += 1
    if i == 0 and PRESET["gags"]["tremor"]["ativo"]:   # tremor no primeiro susto (tom caótico)
        tr = PRESET["gags"]["tremor"]
        cam.tremor(t, t + 0.5, intensidade=tr["intensidade"], velocidade=tr["velocidade"], rotacao=0.03, semente=1)

vida.vida(p)                                    # fala, piscadas, respiração: sempre por último

# =================================================================== render
if MOTOR in ("3d_explicativo", "lowpoly_quiz"):
    from estudio import estilos
    estilos.massinha() if MOTOR == "3d_explicativo" else estilos.lowpoly()
sc.frame_set(1)
render.configurar(args, T.total)
if args.telemetria:
    # rosto e produto (legenda e PRODUTO_ILEGIVEL) + braço dentro do corpo (INTERPENETRACAO)
    telemetria.exportar_com_corpo(args.telemetria, {"rosto": p.objetos_rosto(), "produto": [produto]}, T.total, [p])
render.executar(args, T.total)
