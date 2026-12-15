"""Reações cômicas prontas (personagem de pé). Todas: antecipação -> ação (com exagero) ->
pose mantida -> volta a `parado` (volta=False deixa na pose). Devolvem o instante (s) em que terminam.

    from estudio.animacao import reacoes as R
    fim = R.susto(p, W("bateria"))
    R.olhar_camera(p, fim + 0.3, cam.obj.location)

`seg` é o instante do PICO da ação (sincronize com a palavra); a antecipação começa antes.
Coordenadas de mão no espaço da raiz com x espelhado (x > 0 = para fora); ver poses.maos.
"""
import math

import bpy
from mathutils import Vector

from .. import estilo
from ..base import fcurves, rot
from . import base as vida_base
from .poses import maos, parado
from .registro import acao

TM = estilo.TIMING
q = estilo.q


def _raiz_base(p, seg):
    """Posição da raiz no instante (lida das curvas; sem curvas, a posição atual)."""
    ad = p.raiz.animation_data
    fr = p.t.F(seg)
    if ad and ad.action:
        cs = {fc.array_index: fc for fc in fcurves(ad.action) if fc.data_path == "location"}
        if len(cs) == 3:
            return Vector([cs[i].evaluate(fr) for i in range(3)])
    return p.raiz.location.copy()


def _raiz_dz(p, seg, dz, base_pos, dx=0.0):
    p.raiz.location = base_pos + Vector((dx, 0, dz))
    p.raiz.keyframe_insert("location", frame=p.t.F(seg))


def _pescoco(p, seg, x=0.0, y=0.0, z=0.0):
    rot(p.pescoco, p.t.F(seg), x, y, z)


def _partida(p, seg, partida):
    if partida:
        parado(p, seg)
        _pescoco(p, seg)


def _volta(p, seg, volta, raiz0):
    if not volta:
        return seg
    fim = seg + q(TM["retorno"])
    parado(p, fim)
    _pescoco(p, fim)
    _raiz_dz(p, fim, 0.0, raiz0)
    return fim


@acao("susto", "reacoes", "Pula de susto: agacha, salta com braços para cima e dedos espalhados, olhos arregalados.",
      1.0, {"seg": "pico", "intensidade": 1.0, "volta": True, "partida": True})
def susto(p, seg, intensidade=1.0, volta=True, partida=True, segurar=None):
    i = intensidade
    t0 = seg - q(TM["antecipacao"])
    r0 = _raiz_base(p, t0)
    _partida(p, t0 - q(2), partida)
    _raiz_dz(p, t0 - q(2), 0.0, r0)
    # antecipação: encolhe
    _raiz_dz(p, t0, -0.035 * i, r0)
    p.coluna(t0, 10 * i, 0, 0)
    p.expressao(t0, None, (-0.005, 6), -40.0, 0.9)
    # pico: salta, braços para cima, dedos espalhados
    _raiz_dz(p, seg, 0.07 * i, r0)
    for lado in ("e", "d"):
        maos(p, lado, seg, 0.38, -0.12, 1.3 + 0.08 * i, polo=(0.65, 0.25, 0.25))
        p.gesto(lado, seg, "espalhada")
        p.punho(lado, seg, -25, 0)
    p.coluna(seg, -12 * i, 0, 0)
    _pescoco(p, seg, -8 * i)
    p.expressao(seg, "O", (0.04, -12), p.ARREGALADO, 1.25)
    # assenta (exagero nos braços) e mantém
    t1 = seg + q(TM["acao"])
    _raiz_dz(p, t1, -0.01, r0)
    for lado in ("e", "d"):
        maos(p, lado, t1, 0.4, -0.14, 1.36 + 0.08 * i)
    t2 = t1 + q(segurar or TM["hold"])
    _raiz_dz(p, t2, 0.0, r0)
    p.expressao(t2, "ops", (0.015, -16), -40.0, 1.0)
    return _volta(p, t2, volta, r0)


@acao("facepalm", "reacoes", "Mão na cara, cabeça baixa, olhos fechando: 'não acredito'.", 1.4,
      {"seg": "pico", "lado": "d", "volta": True})
def facepalm(p, seg, lado="d", volta=True, partida=True, segurar=None):
    t0 = seg - q(TM["antecipacao"])
    r0 = _raiz_base(p, t0)
    _partida(p, t0 - q(2), partida)
    maos(p, lado, t0, 0.3, 0.06, 0.82)                       # recua antes de bater
    sx = 1 if lado == "d" else -1
    maos(p, lado, seg, 0.03, -0.45, 1.38, polo=(0.45, 0.0, -0.2))     # à frente: a cabeça baixa e vem até a mão
    p.mira(lado, seg, 1.0, (-0.08 * sx, -0.3, 1.9))
    p.gesto(lado, seg, "aberta")
    _pescoco(p, seg, 20, 0, 0)
    p.coluna(seg, 9, 0, 0)
    p.expressao(seg, "dor", (0.01, -10), -15.0, 1.0, peso=0.7)
    t1 = seg + q(TM["acao"])
    _pescoco(p, t1, 24, 0, -4)                                # afunda mais (exagero)
    t2 = t1 + q(segurar or TM["hold"] * 2)
    _pescoco(p, t2, 22, 0, 4)                                 # balança a cabeça na mão
    p.mira(lado, t2, 1.0)
    if volta:
        p.mira(lado, t2 + q(TM["retorno"]), 0.0)
    return _volta(p, t2, volta, r0)


@acao("sei_la", "reacoes", "Dá de ombros com as palmas para cima e a cabeça inclinada: 'sei lá'.", 1.2,
      {"seg": "pico", "volta": True})
def sei_la(p, seg, volta=True, partida=True, segurar=None):
    t0 = seg - q(TM["antecipacao"])
    r0 = _raiz_base(p, t0)
    _partida(p, t0 - q(2), partida)
    _raiz_dz(p, t0, -0.012, r0)
    _raiz_dz(p, seg, 0.018, r0)                               # "ombros" sobem com o corpo
    for lado in ("e", "d"):
        s = -1 if lado == "e" else 1
        maos(p, lado, seg, 0.34, -0.24, 0.98, polo=(0.6, 0.1, 0.1))
        p.mira(lado, seg, 1.0, (0.75 * s, -0.45, 1.05))
        p.gesto(lado, seg, "aberta")
    _pescoco(p, seg, -4, 12, 0)
    p.coluna(seg, -4, 6, 0)
    p.expressao(seg, "ops", (0.035, -10), -55.0, 1.05)
    t1 = seg + q(TM["acao"])
    _raiz_dz(p, t1, 0.012, r0)
    _pescoco(p, t1, -5, 15, 0)
    t2 = t1 + q(segurar or int(TM["hold"] * 1.5))
    _raiz_dz(p, t2, 0.0, r0)
    for lado in ("e", "d"):
        p.mira(lado, t2, 1.0)
        if volta:
            p.mira(lado, t2 + q(TM["retorno"]), 0.0)
    return _volta(p, t2, volta, r0)


@acao("comemorar", "reacoes", "Soco no ar com pulinho e grito ('yes!'); repete o soco duas vezes.", 1.3,
      {"seg": "pico", "lado": "d", "volta": True})
def comemorar(p, seg, lado="d", volta=True, partida=True):
    outro = "e" if lado == "d" else "d"
    t0 = seg - q(TM["antecipacao"])
    r0 = _raiz_base(p, t0)
    _partida(p, t0 - q(2), partida)
    _raiz_dz(p, t0, -0.04, r0)
    maos(p, lado, t0, 0.26, 0.1, 0.8)
    p.gesto(lado, t0, "punho")
    p.coluna(t0, 12, 0, 0)
    _raiz_dz(p, seg, 0.06, r0)
    maos(p, lado, seg, 0.24, -0.08, 1.8, polo=(0.5, 0.1, 0.3))   # punho fora da cabeça (corpo inclina para trás)
    maos(p, outro, seg, 0.3, -0.22, 1.0, polo=(0.55, 0.3, 0.0))
    p.gesto(outro, seg, "punho")
    p.coluna(seg, -10, 0, 0)
    _pescoco(p, seg, -10, 0, 0)
    p.expressao(seg, "grito", (0.04, -6), p.ARREGALADO, 1.1)
    t = seg + q(TM["acao"])
    _raiz_dz(p, t, 0.0, r0)
    for k in range(2):                                        # bomba: desce e sobe
        maos(p, lado, t + q(3), 0.24, -0.1, 1.5)
        maos(p, lado, t + q(6), 0.24, -0.08, 1.8)
        t += q(6)
    p.expressao(t, "sorriso", (0.03, 6), p.ABERTO, 1.0)
    t2 = t + q(TM["hold"])
    return _volta(p, t2, volta, r0)


@acao("raiva", "reacoes", "Punhos cerrados, corpo travado tremendo, sobrancelhas para baixo.", 1.2,
      {"seg": "pico", "duracao": 1.0, "volta": True})
def raiva(p, seg, duracao=1.0, volta=True, partida=True):
    t0 = seg - q(TM["antecipacao"])
    r0 = _raiz_base(p, t0)
    _partida(p, t0 - q(2), partida)
    for lado in ("e", "d"):
        maos(p, lado, seg, 0.3, -0.12, 0.86, polo=(0.5, 0.3, 0.0))
        p.gesto(lado, seg, "punho")
        p.punho(lado, seg, 12, 0)
    p.coluna(seg, 12, 0, 0)
    _pescoco(p, seg, -6, 0, 0)
    p.expressao(seg, "dor", (-0.012, 18), -48.0, 0.95)
    fr0, fr1 = p.t.F(seg), p.t.F(seg + duracao)
    k = 0
    for fr in range(fr0, fr1, 2):                             # tremedeira (2 em 2 quadros)
        _raiz_dz(p, p.t.S(fr), 0.0, r0, dx=0.006 * (-1) ** k)
        k += 1
    _raiz_dz(p, p.t.S(fr1), 0.0, r0)
    respira_fim = seg + duracao
    vida_base.respirar(p, seg, respira_fim, agitada=True)
    return _volta(p, respira_fim, volta, r0)


@acao("cochilar", "reacoes", "Pálpebras pesando, cabeça tomba, mãos amolecem; acorda=True dá o tranco de volta.", 1.8,
      {"seg": "início", "duracao": 1.5, "acorda": False})
def cochilar(p, seg, duracao=1.5, acorda=False):
    p.palpebra(seg, p.SONOLENTO)
    p.palpebra(seg + duracao * 0.35, -8.0)
    p.palpebra(seg + duracao * 0.6, p.FECHADO)
    _pescoco(p, seg, 0, 0, 0)
    _pescoco(p, seg + duracao * 0.7, 22, 0, 10)
    p.coluna(seg + duracao * 0.7, 6, 4, 0)
    for lado in ("e", "d"):
        p.gesto(lado, seg + duracao * 0.5, "relaxada")
        p.punho(lado, seg + duracao * 0.6, -30, 8)
    fim = seg + duracao
    if acorda:
        _pescoco(p, fim, 20, 0, 9)
        _pescoco(p, fim + q(3), -6, 0, 0)
        p.palpebra(fim, p.FECHADO)
        p.palpebra(fim + q(3), p.ARREGALADO)
        p.expressao(fim + q(3), "O", (0.04, -10), p.ARREGALADO, 1.2)
        fim += q(3 + TM["hold"])
    return fim


@acao("olhar_camera", "reacoes", "Vira a cabeça e os olhos para a câmera e segura (a gag recorrente da série).", 1.0,
      {"seg": "pico", "camera": "posição (mundo)", "duracao": 0.8, "expressao": "malicia", "volta": True})
def olhar_camera(p, seg, camera, duracao=0.8, expressao="malicia", volta=True):
    sc = bpy.context.scene
    t0 = seg - q(TM["antecipacao"])
    _pescoco(p, t0, 0, 0, 0)
    sc.frame_set(p.t.F(seg))
    bpy.context.view_layer.update()
    m = p.pescoco.parent.matrix_world if p.pescoco.parent else p.raiz.matrix_world
    d = m.inverted().to_3x3() @ (Vector(camera) - p.cabeca.matrix_world.translation)
    yaw = math.degrees(math.atan2(d.x, -d.y))
    pitch = -math.degrees(math.atan2(d.z, math.hypot(d.x, d.y)))
    yaw, pitch = max(-60, min(60, yaw)), max(-25, min(25, pitch))
    _pescoco(p, seg, pitch * 0.8, 0, yaw * 0.85)
    _pescoco(p, seg + q(2), pitch * 0.85, 0, yaw * 0.95)      # chega um pouco além (exagero)
    _pescoco(p, seg + q(2 + TM["assentamento"]), pitch * 0.8, 0, yaw * 0.9)
    vida_base.olhar_para(p, seg + q(2), camera)
    if expressao:
        p.expressao(seg, expressao, (0.03, 8), -50.0, 1.0, peso=0.8)
    fim = seg + max(duracao, q(TM["hold"]))
    vida_base.olhar_para(p, fim, camera)
    if volta:
        fim2 = fim + q(TM["retorno"])
        _pescoco(p, fim2, 0, 0, 0)
        for o in p.olhares:
            rot(o, p.t.F(fim2), 0, 0, 0)
        return fim2
    return fim


@acao("desmaiar", "reacoes", "Desmaio dramático: costas da mão na testa, cabeça para trás, joelhos cedendo. "
      "Termina na pose (combine com ragdoll.Ragdoll para a queda); volta=True levanta de volta ao repouso.", 1.0,
      {"seg": "pico", "volta": False})
def desmaiar(p, seg, partida=True, volta=False):
    t0 = seg - q(TM["antecipacao"] * 2)
    r0 = _raiz_base(p, t0)
    _partida(p, t0 - q(2), partida)
    maos(p, "d", seg, 0.06, -0.22, 1.62, polo=(0.55, 0.1, 0.2))
    p.mira("d", seg, 1.0, (-0.35, -0.3, 1.65))
    p.gesto("d", seg, "relaxada")
    maos(p, "e", seg, 0.42, -0.1, 0.9, polo=(0.6, 0.3, 0.0))
    p.gesto("e", seg, "aberta")
    p.coluna(seg, -16, -6, 0)
    _pescoco(p, seg, -18, -8, 0)
    p.expressao(seg, "O", (0.03, -16), p.FECHADO, 1.0, peso=0.6)
    _raiz_dz(p, seg + q(TM["acao"]), -0.06, r0)
    if getattr(p, "alvos_pe", None):
        for lado, s in (("e", -1), ("d", 1)):
            p.perna(lado, seg + q(TM["acao"]), (0.1 * s, 0.0, 0.11 + 0.06), (0.15 * s, -0.8, 0.45))
    return _volta(p, seg + q(TM["acao"]), volta, r0)
