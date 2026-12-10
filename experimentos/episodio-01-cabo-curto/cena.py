"""Episódio 01 — "cabo curto" (quarto à noite). Usa a biblioteca producao-audiovisual/blender/estudio.

Tempos amarrados às palavras de saida/palavras.json (narração Kokoro pm_santa).
Poses, câmera e efeitos são keyframes; cabo e cobertor são aproximações procedurais.

  blender -b --factory-startup --python cena.py -- --palavras saida/palavras.json --out saida/frames
"""
import math
import sys
from pathlib import Path

import bpy

AQUI = Path(__file__).resolve().parent
RAIZ_REPO = AQUI.parents[1]
sys.path.insert(0, str(RAIZ_REPO / "producao-audiovisual/blender"))

from mathutils import Matrix, Vector  # noqa: E402

from estudio import base, cenario_quarto as Q, materiais, objetos, ragdoll, render, telemetria  # noqa: E402
from estudio.base import key, scl  # noqa: E402
from estudio.cabo import Cabo  # noqa: E402
from acervo import montar_cenario  # noqa: E402
from estudio.camera import Camera  # noqa: E402
from estudio.luzes import luz  # noqa: E402
from estudio.personagem import RELAX, Personagem  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402

args = render.argumentos("episódio 01", lambda ap: (ap.add_argument("--palavras", default=str(AQUI / "saida/palavras.json")),
                                                    ap.add_argument("--atraso", type=float, default=0.35),
                                                    ap.add_argument("--cauda", type=float, default=0.9)))
base.limpar()
sc = bpy.context.scene
T = Tempo(args.palavras, atraso=args.atraso, cauda=args.cauda)
W, F = T.W, T.F
sc.frame_start, sc.frame_end = 1, T.total

# =================================================================== materiais e cenário
pijama = materiais.mat_listrado("pijama", (0.55, 0.78, 1.0), (0.95, 0.97, 1.0), 16.0)
pijama_calca = materiais.mat_listrado("pijama_calca", (0.55, 0.78, 1.0), (0.95, 0.97, 1.0), 16.0, eixo="X")
M = materiais.paleta({"moletom": pijama, "calca": pijama_calca,
                      "moletom_escuro": materiais.principled("pijama_gola", (0.1, 0.18, 0.5), 0.7, sheen=0.4)})
montar_cenario(AQUI / "cenario.json", M)        # quarto montado do acervo (só os ativos citados)
M["meia"] = materiais.mat_tecido_xadrez("meia_pe", (0.95, 0.85, 0.2), (0.3, 0.3, 0.8), 40.0)
M["cabo_branco"] = materiais.principled("cabo_branco", (0.93, 0.93, 0.9), 0.4, coat=0.2)
M["cabo_trancado"] = objetos.mat_trancado()
Q.luzes_noite()
CX = (Q.CAMA_X0 + Q.CAMA_X1) / 2          # eixo da cama
Q.travesseiro(M, (CX, 0.93, 0.555))

# =================================================================== tempos (s, no vídeo)
t_bateria = W("bateria")
t_cabo, t_carreg, t_nao, t_chega, t_cama = W("cabo"), W("carregador"), W("não"), W("chega"), W("cama")
t_ai, t_cidadao, t_contor = W("aí"), W("cidadão"), W("contorcionista")
t_cai, t_chao, t_caralho = W("cai"), W("chão"), W("caralho")
t_solucao, t_comprido = W("solução"), W("comprido")
t_agora, t_cama2 = W("agora"), W("cama", 1)
t_celular, t_alcanca2, t_cara2 = W("celular"), W("alcança", 1), W("cara", 1)
t_fim = T.fim
CORTE_LARGO = t_bateria - 0.08         # do close da tela para o plano da cama
CORTE_CONTOR = t_ai - 0.05             # corte para a contorção
CORTE_PRODUTO = t_solucao - 0.05       # corte para o produto
CORTE_FINAL = t_agora - 0.12           # corte para a cama, agora com cabo comprido
PLUGA = t_carreg + 0.25                # conecta o celular ao cabo curto
PLOC = t_chega                         # plugue salta da tomada
IMPACTO = t_chao - 0.05                # cara no chão
BONK = t_cara2                         # celular na cara

# =================================================================== personagem
p = Personagem(M, T, raiz=(0, 0, 0), capuz=False, bolso=False, calcados="meias")
p.raiz.rotation_mode = "XYZ"


def euler_de(eixo_z, frente):
    """Rotação da raiz: eixo_z = direção da cabeça (+Z local); frente = para onde o rosto olha (-Y local)."""
    z = Vector(eixo_z).normalized()
    y = -Vector(frente).normalized()
    x = y.cross(z)
    return Matrix((x, y, z)).transposed().to_euler("XYZ")


AO_LONGO = euler_de((0, 1, 0), (0, 0, 1))      # de costas, cabeça para o fundo (cabeceira)
ATRAVESSADO = euler_de((-1, 0, 0), (0, -1, 0))  # de lado, cabeça para a parede da tomada, rosto para a câmera
POS_CAMA = Vector((CX, 0.93 - 1.47, 0.655))     # raiz (pés) para a cabeça ficar no travesseiro


def raiz(seg, pos, eul):
    fr = F(seg)
    p.raiz.location = pos
    p.raiz.rotation_euler = eul
    p.raiz.keyframe_insert("location", frame=fr)
    p.raiz.keyframe_insert("rotation_euler", frame=fr)


# =================================================================== celular (filho da raiz do personagem)
cel = objetos.Celular(M, T)
cel.raiz.parent = p.raiz


def pose_celular(seg, pos_local, cima_local, alvo_local=None, rolagem=0.0):
    """Celular em coordenadas da raiz; tela (-Y do celular) virada para alvo_local."""
    fr = F(seg)
    pos = Vector(pos_local)
    cima = Vector(cima_local).normalized()
    if alvo_local is not None:
        y = -(Vector(alvo_local) - pos).normalized()
    else:
        y = Vector((0, 1, 0))
    z = (cima - y * cima.dot(y)).normalized()
    x = y.cross(z)
    m = Matrix((x, y, z)).transposed()
    if rolagem:
        m = m @ Matrix.Rotation(math.radians(rolagem), 3, "Y")
    cel.raiz.location = pos
    cel.raiz.rotation_euler = m.to_euler("XYZ", cel.raiz.rotation_euler)
    cel.raiz.keyframe_insert("location", frame=fr)
    cel.raiz.keyframe_insert("rotation_euler", frame=fr)


def no_rosto(seg, dist=0.33, dz=-0.04, dx=0.0):
    """Avalia a cabeça no quadro e devolve (ponto à frente do rosto, cima, centro da cabeça) no espaço da raiz."""
    sc.frame_set(F(seg))
    bpy.context.view_layer.update()
    mh = p.cabeca.matrix_world
    inv = p.raiz.matrix_world.inverted()
    frente = inv @ (mh @ Vector((dx, -dist, dz)))
    cima = (inv.to_3x3() @ (mh.to_3x3() @ Vector((0, 0, 1)))).normalized()
    centro = inv @ (mh @ Vector((0, -0.05, 0.03)))
    no_rosto.esquerda = (inv.to_3x3() @ (mh.to_3x3() @ Vector((-1, 0, 0)))).normalized()
    return frente, cima, centro


def segurar(seg, lado, pos, cima, alvo, grip=(40, 45, 50, 55), lateral=None):
    """Mão segura o celular. Sem `lateral`, por baixo; com `lateral` (vetor do lado da mão),
    pela borda do celular, deixando a capinha visível para a câmera."""
    pos, cima = Vector(pos), Vector(cima).normalized()
    costas = -(Vector(alvo) - pos).normalized()
    if lateral is None:
        p.alvo(lado, seg, *(pos - cima * 0.075 + costas * 0.025))
        p.mira(lado, seg, 1.0, pos + cima * 0.3 + costas * 0.03)
    else:
        lat = Vector(lateral).normalized()
        p.alvo(lado, seg, *(pos + lat * 0.085 - cima * 0.02 + costas * 0.03))
        p.mira(lado, seg, 1.0, pos - lat * 0.3 + costas * 0.02)
    p.dedos_pose(lado, seg, grip, 40)


def celular_na_mao(seg, lado="e", dist=0.27, dz=-0.17, dx=-0.15, rolagem=0.0):
    f, cima, centro = no_rosto(seg, dist, dz, dx)
    pose_celular(seg, f, cima, centro, rolagem)
    segurar(seg, lado, f, cima, centro, lateral=no_rosto.esquerda if lado == "e" else -no_rosto.esquerda)
    return f, cima, centro


def mundo_para_raiz(seg, ponto):
    sc.frame_set(F(seg))
    bpy.context.view_layer.update()
    return p.raiz.matrix_world.inverted() @ Vector(ponto)


# =================================================================== carregador, cabos, produto
carreg, carreg_saida = objetos.carregador(M)
NORMAL_TOMADA = Vector((1, 0, 0))
ROT_TOMADA = NORMAL_TOMADA.to_track_quat("-Y", "Z").to_euler()
POS_TOMADA = Q.TOMADA + NORMAL_TOMADA * 0.012


def carregador_em(seg, pos, rot=None):
    fr = F(seg)
    carreg.location = pos
    carreg.rotation_euler = rot if rot is not None else ROT_TOMADA
    carreg.keyframe_insert("location", frame=fr)
    carreg.keyframe_insert("rotation_euler", frame=fr)


ponta = base.empty("ponta_cabo_curto")
ponta_cl = ponta.constraints.new("COPY_LOCATION")
ponta_cl.target = cel.conector
cabo_curto = Cabo("cabo_curto", carreg_saida, ponta, comprimento=0.55, raio=0.0032, material=M["cabo_branco"],
                  barriga=0.45)
base.prim("cube", "ponta_solta", M["plastico_branco"], (0, 0, 0), (0.006, 0.004, 0.009), parent=ponta)
carreg2, carreg2_saida = objetos.carregador(M, "carregador2")
carreg2.location = POS_TOMADA
carreg2.rotation_euler = ROT_TOMADA
cabo_longo = Cabo("cabo_comprido", carreg2_saida, cel.conector, comprimento=2.0, raio=0.0045,
                  material=M["cabo_trancado"], barriga=0.5, ondas=0.05)
PRODUTO = Vector((0.42, -0.32, 0.012))
rolo = objetos.cabo_enrolado(M, M["cabo_trancado"], PRODUTO, raio=0.1, voltas=6, plana=True)
rolo_plug = base.prim("cube", "rolo_plugue", M["plastico_branco"], PRODUTO + Vector((0.115, -0.012, 0.011)),
                      (0.018, 0.008, 0.007), rotation=(0, 0, -25))
rolo_metal = base.prim("cube", "rolo_metal", M["metal"], PRODUTO + Vector((0.137, -0.022, 0.011)), (0.006, 0.0045, 0.0022),
                       rotation=(0, 0, -25))
base.bevel(rolo_plug, 0.003)


def vis(objs, seg, sim):
    for o in objs:
        objetos.visivel(o, F(seg), sim)


curtos = [cabo_curto.obj, carreg, ponta]
longos = [cabo_longo.obj, carreg2]
produto = [rolo, rolo_plug, rolo_metal]
vis(curtos, 0, True)
vis(longos, 0, False)
vis(produto, 0, False)
vis(produto, CORTE_PRODUTO, True)
vis(curtos, CORTE_FINAL, False)
vis(longos, CORTE_FINAL, True)

# cobertor sobre as pernas (some durante a contorção: ele saiu de baixo dele e o cobertor caiu)
pernas = lambda x, y: 0.1 * math.exp(-((x - CX) / 0.17) ** 2) * (1 if y < 0.2 else math.exp(-((y - 0.2) / 0.1) ** 2))
cobertor = Q.cobertor_sobre(M, "cobertor", Q.CAMA_X0 + 0.02, Q.CAMA_X1 - 0.02, Q.CAMA_Y0 + 0.06, 0.3,
                            Q.COLCHAO_Z + 0.04, pernas, sobra=0.14)
cobertor_amassado = Q.cobertor_sobre(M, "cobertor_amassado", Q.CAMA_X0 + 0.2, Q.CAMA_X1 - 0.02, Q.CAMA_Y0 + 0.06,
                                     0.05, Q.COLCHAO_Z + 0.05,
                                     lambda x, y: 0.06 * math.sin(x * 14) * math.sin(y * 9) + 0.05, sobra=0.12)
vis([cobertor], 0, True)
vis([cobertor_amassado], 0, False)
vis([cobertor], CORTE_CONTOR, False)
vis([cobertor_amassado], CORTE_CONTOR, True)
vis([cobertor], CORTE_FINAL, True)
vis([cobertor_amassado], CORTE_FINAL, False)

# =================================================================== 1) na cama, bateria em 3%
raiz(0, POS_CAMA, AO_LONGO)
p.pose_corpo(0, (0, 0, 0), (12, 0, 0))
for lado, s in (("e", -1), ("d", 1)):
    p.polo(lado, 0, 0.55 * s, -0.1, -0.3)
p.alvo("d", 0, 0.2, -0.16, 0.95)                    # mão direita na barriga
p.dedos_pose("d", 0, RELAX, 10)
p.expressao(0, None, (0.0, 0), p.SONOLENTO)
p.olhar(0, 0, 0)
for i, s in enumerate((0.0, 0.7, 1.4)):
    p.pose_corpo(s, (0, 0, 0), (12 + 2 * (-1) ** i, 0, 3 * (-1) ** i))
celular_na_mao(0)
celular_na_mao(0.7)
cel.estado(1, "baixa")
cel.piscar_bateria(0.0, PLUGA)
p.piscar(0.75, p.SONOLENTO)
p.expressao(t_bateria - 0.05, "O", (0.035, -12), p.ARREGALADO, 1.2)
p.pose_corpo(t_bateria + 0.1, (0, 0, 0), (18, 0, 0))   # ergue a cabeça, assustado
p.gesto("d", t_bateria - 0.1, "relaxada")
p.gesto("d", t_bateria + 0.05, "espalhada")              # dedos abrem no susto
p.punho("d", t_bateria - 0.1, 0, 0)
p.punho("d", t_bateria + 0.08, -35, 10)
p.coluna(0, 0, 0, 0)
p.coluna(t_bateria + 0.1, 12, 0, 0)                      # encolhe a barriga no susto
celular_na_mao(t_bateria + 0.1, dist=0.3)

# =================================================================== 2) estica o braço até o cabo curto, conecta, "ploc"
PONTA_SOLTA = POS_TOMADA + Vector((0.46, -0.05, 0.22))   # pendurada, 10 cm antes da cama
carregador_em(0, POS_TOMADA)
key(ponta_cl, "influence", 1, 0.0)
base.loc(ponta, 1, *PONTA_SOLTA)
p.olhar(t_cabo - 0.15, -30, -10)
p.pose_corpo(t_cabo, (0, 0, 0), (14, 0, 20))           # vira a cabeça para a tomada
p.expressao(t_cabo, "malicia", (0.01, 8), -50, 1.0, peso=0.5)
p.alvo("d", t_cabo - 0.15, 0.2, -0.16, 0.95)
p.alvo("d", t_cabo + 0.1, -0.05, -0.35, 1.2)            # aponta o cabo, por cima do corpo
p.gesto("d", t_cabo + 0.05, "apontar")
p.alvo("d", PLUGA, 0.2, -0.2, 1.0)
p.gesto("d", PLUGA, "joia")                              # conectou: joinha
p.alvo("d", t_cama, 0.2, -0.16, 0.95)
p.gesto("d", t_cama, "relaxada")
p.coluna(t_cabo, 8, 14, 10)                              # torce na direção da tomada
p.coluna(PLUGA, 4, 22, 18)
p.coluna(t_cama + 0.15, 0, 0, 0)
celular_na_mao(t_cabo, dist=0.32, dx=-0.05)
# braço estica até a ponta solta (mundo -> raiz)
ESTICA = mundo_para_raiz(PLUGA, PONTA_SOLTA + Vector((0.0, 0.0, 0.08)))
p.pose_corpo(PLUGA, (0, -6, -8), (10, 0, 30))
pose_celular(PLUGA, ESTICA, (0, 0, 1), ESTICA + Vector((0.3, -0.5, 0.0)))
segurar(PLUGA, "e", ESTICA, (0, 0, 1), ESTICA + Vector((0.3, -0.5, 0.0)))
p.polo("e", PLUGA, -0.6, 0.3, 0.2)
key(ponta_cl, "influence", F(PLUGA) - 1, 0.0)
key(ponta_cl, "influence", F(PLUGA), 1.0)
cel.estado(F(PLUGA), "carregando")
p.expressao(PLUGA + 0.08, "sorriso", (0.03, 4), p.ABERTO, 1.0)
p.olhar(PLUGA, -35, -12)
# puxa o celular de volta para o rosto: o cabo estica e o carregador salta da tomada
p.pose_corpo(t_nao, (0, -3, -4), (12, 0, 12))
puxa = ESTICA + Vector((0.12, 0.0, 0.0))
pose_celular(t_nao, puxa, (0, 0, 1), puxa + Vector((0.3, -0.5, 0.0)))
segurar(t_nao, "e", puxa, (0, 0, 1), puxa + Vector((0.3, -0.5, 0.0)))
carregador_em(PLOC - 0.02, POS_TOMADA)
p.pose_corpo(PLOC + 0.2, (0, 0, 0), (14, 0, 0))
p.polo("e", PLOC + 0.2, -0.55, -0.1, -0.3)
celular_na_mao(PLOC + 0.2, dist=0.3)
VOO = [(0.0, POS_TOMADA), (0.07, POS_TOMADA + Vector((0.2, 0.0, 0.14))), (0.17, Vector((-1.1, 0.45, 0.7))),
       (0.28, Vector((-0.82, 0.42, 0.53))), (0.34, Vector((-0.8, 0.42, 0.57))), (0.42, Vector((-0.79, 0.42, 0.535)))]
for k, (dt, pos) in enumerate(VOO):
    carregador_em(PLOC + dt, pos, ROT_TOMADA if k == 0 else (math.radians(50 * k), math.radians(20 * k), math.radians(90 + 25 * k)))
cel.estado(F(PLOC + 0.05), "baixa")
p.expressao(PLOC + 0.05, "O", (0.04, -8), p.ARREGALADO, 1.2)
p.olhar(PLOC + 0.1, -20, -20)
p.expressao(t_cama + 0.05, "ops", (0.015, -16), -40, 1.0)
p.olhar(t_cama + 0.15, 0, -15)                        # olha para a câmera, sem graça
p.atraso_secundario("d", t_cabo - 0.2, t_cama + 0.3)
p.pose_corpo(t_cama + 0.15, (0, 0, 0), (16, 0, -6))
celular_na_mao(t_cama + 0.15, dist=0.3)

# =================================================================== 3) contorcionista: atravessado, pendurado pela lateral
carregador_em(CORTE_CONTOR - 0.04, VOO[-1][1], (math.radians(250), math.radians(100), math.radians(215)))
carregador_em(CORTE_CONTOR, POS_TOMADA)
base.interpolacao(carreg, "LINEAR")
cel.estado(F(CORTE_CONTOR), "carregando")
POS_PEND = Vector((Q.CAMA_X0 + 0.74, 0.3, 0.70))        # quadril na beira esquerda da cama
raiz(CORTE_CONTOR - 0.04, POS_CAMA, AO_LONGO)
raiz(CORTE_CONTOR, POS_PEND, ATRAVESSADO)
p.pose_corpo(CORTE_CONTOR - 0.04, (0, 0, 0), (16, 0, -6))
p.pose_corpo(CORTE_CONTOR, (0, -32, 0), (0, -28, 0))
p.coluna(CORTE_CONTOR - 0.04, 0, 0, 0)
p.coluna(CORTE_CONTOR, 10, -18, 0)
p.alvo("d", CORTE_CONTOR, 0.45, -0.2, 1.05)             # braço livre se agarra no ar
p.polo("d", CORTE_CONTOR, 0.6, -0.3, 0.2)
p.dedos_pose("d", CORTE_CONTOR, (5, 5, 5, 5), 10)
p.polo("e", CORTE_CONTOR, -0.5, -0.3, 0.0)
p.expressao(CORTE_CONTOR, "sorriso", (0.04, -10), p.ABERTO, 1.0, peso=0.8)
p.olhar(CORTE_CONTOR, 25, 0)
celular_na_mao(CORTE_CONTOR, dist=0.26, dz=-0.04, dx=-0.15)
# esforço: treme, suando, cara de dor
k = 0
s = CORTE_CONTOR + 0.2
while s < t_cai - 0.1:
    p.pose_corpo(s, (3 * (-1) ** k, -32 - 4 * (k % 2), 0), (0, -28 + 6 * (-1) ** k, 0))
    p.coluna(s, 10 + 6 * (-1) ** k, -18 - 10 * (k % 2), 6 * (-1) ** k)   # se retorce
    # pernas pedalando no ar (bicicleta), alternadas
    for lado, sg in (("e", -1), ("d", 1)):
        alto = (k + (0 if lado == "e" else 1)) % 2
        p.perna(lado, s, (0.095 * sg, -0.28 * alto - 0.04, 0.11 + 0.3 * alto), (0.095 * sg, -0.7, 0.5))
    p.gesto("d", s, "garra" if k % 2 else "espalhada")
    celular_na_mao(s, dist=0.26, dz=-0.04, dx=-0.15)
    k += 1
    s += 0.25
p.suar([t_cidadao, t_contor + 0.2, t_contor + 0.7])
p.expressao(t_contor, "dor", (0.03, -14), -55, 1.0, peso=0.8)
p.olhar(t_contor + 0.3, 30, 0)

# =================================================================== 4) cai de cara no chão
p.expressao(t_cai, "grito", (0.04, -14), p.ARREGALADO, 1.25)
raiz(t_cai - 0.05, POS_PEND, ATRAVESSADO)
p.pose_corpo(t_cai - 0.05, (0, -34, 0), (0, -28, 0))
celular_na_mao(t_cai - 0.05, dist=0.26, dz=-0.04, dx=-0.15)
# a queda é física (ragdoll, montado depois de toda a animação por keyframes):
# solta em SOLTA com um empurrão para a parede e para baixo; os ossos copiam os proxies
SOLTA = t_cai + 0.02
FIM_FISICA = CORTE_PRODUTO + 0.1
raiz(IMPACTO, POS_PEND, ATRAVESSADO)                    # a raiz fica parada (só carrega o celular)
CEL_CHAO = mundo_para_raiz(IMPACTO, (-1.2, -0.08, 0.012))
celular_na_mao(SOLTA - 0.03, dist=0.26, dz=-0.04, dx=-0.15)
for lado, sg in (("e", -1), ("d", 1)):                   # pernas esticadas na soltura (sem invadir o colchão)
    p.perna(lado, SOLTA - 0.12, (0.095 * sg, 0, 0.11), (0.095 * sg, -0.6, 0.42))
p.coluna(SOLTA - 0.12, 10, -18, 0)
pose_celular(IMPACTO, CEL_CHAO, (0, 0, 1), CEL_CHAO + Vector((0, 0, -1)), 0)
for lado in ("e", "d"):
    p.mira(lado, IMPACTO, 0.0)
    p.gesto(lado, SOLTA, "espalhada")
    p.gesto(lado, IMPACTO + 0.1, "garra")
p.expressao(IMPACTO + 0.04, "dor", (-0.01, 18), 5, 0.9)
p.expressao(t_caralho, "grito", (0.0, 20), -45, 1.1)    # xinga (bipado)
p.expressao(t_caralho + 0.45, "dor", (-0.005, 18), -30, 1.0)
cel.estado(F(t_cai + 0.3), "baixa")

# =================================================================== 6) de volta à cama, cabo comprido; celular cai na cara
raiz(CORTE_FINAL - 0.04, POS_PEND, ATRAVESSADO)
raiz(CORTE_FINAL, POS_CAMA, AO_LONGO)
p.pose_corpo(CORTE_FINAL - 0.04, (0, -34, 0), (0, -28, 0))
p.pose_corpo(CORTE_FINAL, (0, 0, 0), (12, 0, 0))
p.coluna(CORTE_FINAL - 0.04, 10, -18, 0)
p.coluna(CORTE_FINAL, 0, 0, 0)
for lado, sg in (("e", -1), ("d", 1)):
    p.perna(lado, CORTE_FINAL - 0.04, (0.095 * sg, -0.04, 0.11), (0.095 * sg, -0.7, 0.5))
    p.perna(lado, CORTE_FINAL, (0.095 * sg, 0, 0.11), (0.095 * sg, -0.6, 0.42))
cel.estado(F(CORTE_FINAL), "carregando")
for lado, s in (("e", -1), ("d", 1)):
    p.polo(lado, CORTE_FINAL, 0.55 * s, -0.1, -0.3)
p.alvo("d", CORTE_FINAL - 0.04, 0.4, -0.3, 1.35)
p.alvo("d", CORTE_FINAL, 0.2, -0.16, 0.95)
p.dedos_pose("d", CORTE_FINAL, RELAX, 10)
p.mira("d", CORTE_FINAL, 0.0)
CF, CC, CCen = celular_na_mao(CORTE_FINAL)
p.expressao(CORTE_FINAL, "sorriso", (0.02, 6), p.ABERTO, 1.0)
p.olhar(CORTE_FINAL, 0, 0)
p.olhar(t_agora + 0.2, 10, -5)                          # pisca para a câmera
p.expressao(t_cama2, "sorriso", (0.01, 4), p.SONOLENTO, 1.0, peso=0.7)
p.palpebra(t_celular, -20)
p.expressao(t_alcanca2 - 0.1, "bocejo", (0.02, 0), -12, 1.0, peso=0.8)
p.palpebra(t_alcanca2 + 0.25, p.FECHADO)
# pausa: cochila — a mão direita amolece e o punho cai, a cabeça pende
p.gesto("d", t_cama2 + 0.3, "relaxada")
p.punho("d", t_cama2 + 0.3, 0, 0)
p.punho("d", t_celular - 0.1, -55, 15)
p.gesto("d", t_celular - 0.1, "aberta")
p.pose_corpo(t_cama2 + 0.4, (0, 0, 0), (12, 0, 0))
p.pose_corpo(t_celular - 0.2, (0, 0, 0), (4, 0, 14))       # cabeça tomba de lado
p.coluna(t_cama2 + 0.3, 0, 0, 0)
p.coluna(t_celular - 0.2, -6, 8, 0)
QUEDA = BONK - 0.16
celular_na_mao(QUEDA)
NA_CARA, cima_c, cen_c = no_rosto(BONK, dist=0.215, dz=0.0)
pose_celular(BONK, NA_CARA, cima_c, cen_c, 70)
pose_celular(BONK + 0.08, NA_CARA + (NA_CARA - cen_c).normalized() * 0.025, cima_c, cen_c, 75)
pose_celular(BONK + 0.16, NA_CARA, cima_c, cen_c, 70)
p.alvo("e", BONK, -0.3, -0.2, 1.1)
p.mira("e", BONK, 0.0)
p.dedos_pose("e", BONK, (10, 10, 10, 10), 10)
p.expressao(BONK + 0.04, "dor", (0.0, 20), p.ARREGALADO, 1.1)
p.expressao(t_fim, "dor", (0.0, 20), -50, 1.0)

# =================================================================== física da queda (depois de toda a animação)
COLISORES = [
    ragdoll.colisor_caixa("col_chao", -1.75, 1.5, -1.5, 1.25, -0.2, 0.0),
    ragdoll.colisor_caixa("col_cama", Q.CAMA_X0 + 0.08, Q.CAMA_X1, Q.CAMA_Y0, Q.CAMA_Y1, 0.0, Q.COLCHAO_Z - 0.06, atrito=0.3),
    ragdoll.colisor_caixa("col_parede", -1.95, -1.75, -1.5, 1.25, 0.0, 2.5),
]
RD = ragdoll.Ragdoll(p, SOLTA, FIM_FISICA, empurrao=((-1.0, 0.0, -0.1), 380.0, 0.35))

# =================================================================== câmera
cam = Camera(T, lente=35, fstop=2.8)
sc.frame_set(1)
bpy.context.view_layer.update()
CABECA_CAMA = p.cabeca.matrix_world.translation.copy()
TELA = cel.raiz.matrix_world.translation.copy()
# 0) close da tela, visto de perto do rosto (a tela mostra a bateria vermelha)
cam.pose(0, CABECA_CAMA + Vector((0.12, -0.25, 0.1)), TELA, TELA)
cam.pose(CORTE_LARGO - 0.04, CABECA_CAMA + Vector((0.1, -0.22, 0.08)), TELA, TELA)
# 1) plano da cama, visto dos pés, de cima
cam.corte(CORTE_LARGO, (CX + 0.2, -0.2, 1.6), (CX - 0.02, 0.85, 0.55), CABECA_CAMA)
cam.pose(t_cabo, (CX - 0.05, -0.4, 1.58), (CX - 0.3, 0.78, 0.5), CABECA_CAMA)
cam.pose(PLUGA, (-0.8, -0.95, 1.55), (-1.05, 0.62, 0.5), CABECA_CAMA)
cam.pose(t_cama + 0.1, (-0.78, -0.9, 1.55), (-1.0, 0.65, 0.5), CABECA_CAMA)
# 2) contorção: câmera baixa, de frente para a lateral da cama
# alvo baixo e câmera um pouco mais longe: a cabeça (de ponta-cabeça, perto do chão) sobe no
# quadro e fica acima da faixa da legenda
cam.corte(CORTE_CONTOR, (-1.1, -1.15, 0.58), (-1.32, 0.3, 0.08), Vector((-1.35, 0.25, 0.35)))
cam.pose(t_cai - 0.05, (-1.12, -1.2, 0.58), (-1.34, 0.3, 0.06), Vector((-1.35, 0.25, 0.3)))
cam.pose(IMPACTO, (-1.05, -1.25, 0.72), (-1.3, 0.3, 0.3), Vector((-1.45, 0.3, 0.2)))
cam.pose(CORTE_PRODUTO - 0.04, (-1.05, -1.2, 0.68), (-1.32, 0.3, 0.28), Vector((-1.45, 0.3, 0.2)))
# 3) produto
cam.corte(CORTE_PRODUTO, PRODUTO + Vector((0.1, -0.5, 0.32)), PRODUTO + Vector((0.05, -0.035, 0.0)), PRODUTO)
cam.pose(t_comprido + 0.35, PRODUTO + Vector((0.06, -0.4, 0.25)), PRODUTO + Vector((0.05, -0.03, 0.0)), PRODUTO)
# 4) cama de novo
cam.corte(CORTE_FINAL, (CX - 0.1, -0.4, 1.62), (CX - 0.25, 0.8, 0.5), CABECA_CAMA)
cam.pose(QUEDA, (CX + 0.12, -0.1, 1.55), (CX - 0.02, 0.84, 0.52), CABECA_CAMA)
cam.pose(t_fim, (CX + 0.1, 0.05, 1.48), (CX, 0.86, 0.55), CABECA_CAMA)
for s, mm in ((0, 30), (CORTE_LARGO - 0.04, 30), (CORTE_LARGO, 35), (t_cabo, 35), (PLUGA, 26), (CORTE_CONTOR - 0.04, 26), (CORTE_CONTOR, 30), (CORTE_PRODUTO - 0.04, 30), (CORTE_PRODUTO, 50),
              (CORTE_FINAL - 0.04, 50), (CORTE_FINAL, 35)):
    cam.lente(s, mm)
base.interpolacao(cam.data, "CONSTANT")
# câmera tremida (caos): leve na contorção, forte na queda, curta no "bonk"
cam.tremor(CORTE_CONTOR + 0.1, t_cai, intensidade=0.006, velocidade=1.0, rotacao=0.01, semente=1)
cam.tremor(IMPACTO - 0.02, t_caralho + 0.5, intensidade=0.03, velocidade=3.0, rotacao=0.05, semente=2)
cam.tremor(BONK - 0.02, BONK + 0.45, intensidade=0.012, velocidade=3.0, rotacao=0.03, semente=3)

# luz de produto (só no plano do cabo)
spot = luz("luz_produto", "SPOT", 0, (1.0, 0.95, 0.85), PRODUTO + Vector((0.25, -0.4, 0.6)), PRODUTO, 0.05)
spot.data.spot_size = math.radians(35)
for s, e in ((0, 0), (CORTE_PRODUTO - 0.04, 0), (CORTE_PRODUTO, 80), (CORTE_FINAL - 0.04, 80), (CORTE_FINAL, 0)):
    spot.data.energy = e
    spot.data.keyframe_insert("energy", frame=F(s))
base.interpolacao(spot.data, "CONSTANT")

# =================================================================== render
RD.assar()
sc.frame_set(1)
render.configurar(args, T.total)
render.narracao_no_blend(str(AQUI / "saida/narracao.wav"), F(args.atraso))
if args.telemetria:
    telemetria.exportar(args.telemetria, {"rosto": p.objetos_rosto(), "produto": cel.objetos() + [rolo]}, T.total)
render.executar(args, T.total)
