"""Locomoção: andar com pés plantados (sem deslizar), sentar/levantar e deitar.

    from estudio.animacao import locomocao as L
    chegou = L.andar(p, 1.0, [(0, 0), (1.2, 0.3), (1.2, 1.0)])    # devolve o instante de chegada
    L.sentar(p, chegou + 0.2, assento=(1.2, 1.3, 0.45), rumo_frente=(0, -1))

O plano (logica.planejar_andar) é puro; aqui só se chaveia, quadro a quadro, a raiz (posição
e rumo) e os alvos dos pés (convertidos de mundo para o espaço da raiz). Braços balançam em
contrafase e a bacia/coluna torcem conforme a fase.
"""
import math

from mathutils import Vector

from .. import estilo
from ..base import loc, rot
from . import logica
from .poses import JOELHO_PARADO, PE_PARADO, maos, parado
from .registro import acao

q = estilo.q


def _raiz(p, fr, x, y, z, rumo):
    p.raiz.rotation_mode = "XYZ"
    p.raiz.location = (x, y, z)
    p.raiz.rotation_euler = (0.0, 0.0, rumo)
    p.raiz.keyframe_insert("location", frame=fr)
    p.raiz.keyframe_insert("rotation_euler", frame=fr)


@acao("andar", "locomocao", "Caminha por uma polilinha no chão com pés plantados, balanço do quadril, braços em "
      "contrafase; fecha os pés no fim e devolve o instante de chegada.", None,
      {"ini": "s", "caminho": "[(x, y), ...] mundo", "passo": estilo.ANDAR["passo"],
       "tempo_passo": estilo.ANDAR["tempo_passo"], "bracos": True},
      partes=("raiz", "pernas", "bracos"), desloca=True,
      sinonimos=("anda", "andando", "andar", "caminha", "caminhando", "caminhar", "atravessa", "atravessando", "passeia",
                 "passeando", "vai ate", "corre", "correndo", "correr", "volta pelo", "da a volta", "da uma volta"))
def andar(p, ini, caminho, passo=None, tempo_passo=None, bracos=True, primeiro="d"):
    T = p.t
    plano = logica.planejar_andar(caminho, ini, T.fps, passo, tempo_passo, primeiro=primeiro)
    cfg = estilo.ANDAR
    quadros = plano["quadros"]
    primeiro_fr = min(quadros)
    # pose atual da raiz antes de sair (sem isso o rumo da caminhada vaza para os quadros anteriores)
    p.raiz.rotation_mode = "XYZ"
    p.raiz.keyframe_insert("location", frame=primeiro_fr - 3)
    p.raiz.keyframe_insert("rotation_euler", frame=primeiro_fr - 3)
    parado(p, T.S(primeiro_fr - 1), bracos=bracos, corpo=True)
    for fr, d in sorted(quadros.items()):
        x, y, z, r = d["raiz"]
        _raiz(p, fr, x, y, z, r)
        for lado in ("e", "d"):
            lx, ly, lz = logica.para_local(d["raiz"], d["pes"][lado])
            loc(p.alvos_pe[lado], fr, lx, ly, lz)
        fase = d["fase"]
        if fr % 2 == 0 or fr == max(quadros):
            # torção: o ombro acompanha o braço que vai à frente
            onda = math.sin(2 * math.pi * fase) if d["balanca"] else 0.0
            sinal = 1 if (d["balanca"] and d["balanca"][0] == "d") else -1
            p.coluna(T.S(fr), 4, 0, cfg["torcao"] * onda * sinal * 0.5)
            if bracos:
                for lado in ("e", "d"):
                    s = -1 if lado == "e" else 1
                    frente = cfg["braco"] * onda * sinal * (1 if lado == "e" else -1)
                    maos(p, lado, T.S(fr), 0.25, -frente, 0.76 + 0.03 * abs(onda))
    chegada = plano["chegada"]
    fim = T.S(max(quadros))
    for lado in ("e", "d"):
        s = -1 if lado == "e" else 1
        p.perna(lado, fim, None, (JOELHO_PARADO[0] * s, JOELHO_PARADO[1], JOELHO_PARADO[2]))
    parado(p, fim + q(2), bracos=bracos, pernas=False)
    p.ultimo_rumo = plano["rumo_final"]
    return chegada


@acao("virar", "locomocao", "Gira no lugar para um rumo (passinhos curtos).", 0.5,
      {"seg": "s", "para": "(dx, dy) direção ou ângulo em graus", "duracao": 0.5}, partes=("raiz", "pernas"),
      sinonimos=("vira", "virando", "gira", "da meia volta"))
def virar(p, seg, para, duracao=0.5):
    T = p.t
    rumo = math.radians(para) if isinstance(para, (int, float)) else logica.rumo_de(*para)
    pos = p.raiz.location.copy()
    rumo0 = getattr(p, "ultimo_rumo", p.raiz.rotation_euler.z)
    while rumo - rumo0 > math.pi:
        rumo -= math.tau
    while rumo - rumo0 < -math.pi:
        rumo += math.tau
    f0, f1 = T.F(seg), T.F(seg + duracao)
    for fr in range(f0, f1 + 1, 2):
        u = (fr - f0) / max(1, f1 - f0)
        _raiz(p, fr, pos.x, pos.y, -0.012 * math.sin(math.pi * u), rumo0 + (rumo - rumo0) * u)
        # pés: passinho alternado no lugar
        for k, lado in enumerate(("e", "d")):
            s = -1 if lado == "e" else 1
            subida = max(0.0, math.sin(2 * math.pi * u + k * math.pi)) * 0.04
            loc(p.alvos_pe[lado], fr, PE_PARADO[0] * s, PE_PARADO[1], PE_PARADO[2] + subida)
    _raiz(p, f1, pos.x, pos.y, 0.0, rumo)
    p.ultimo_rumo = rumo
    return seg + duracao


@acao("sentar", "locomocao", "Senta num assento (âncora 'assento' do acervo): inclina, desce com os pés plantados, "
      "assenta. Começa de pé, de costas para o assento.", 0.8,
      {"seg": "s", "assento": "(x, y, z) mundo (topo do assento)", "rumo_frente": "(dx, dy) para onde fica virado",
       "duracao": 0.7}, partes=("raiz", "pernas", "coluna"), sinonimos=("senta", "sentando", "sentar"))
def sentar(p, seg, assento, rumo_frente=(0, -1), duracao=0.7):
    T = p.t
    ax, ay, az = assento
    rumo = logica.rumo_de(*rumo_frente)
    fx, fy = math.sin(rumo), -math.cos(rumo)              # frente (mundo)
    pe_frente = 0.34                                       # pés à frente do centro do assento
    de_pe = (ax + fx * pe_frente, ay + fy * pe_frente)
    sentado_z = az + 0.14 - 0.74
    f0, f1 = T.F(seg - duracao), T.F(seg)
    _raiz(p, f0, de_pe[0], de_pe[1], 0.0, rumo)
    parado(p, T.S(f0), bracos=False, pernas=True, corpo=True)
    meio = (f0 + f1) // 2
    _raiz(p, meio, (de_pe[0] + ax) / 2, (de_pe[1] + ay) / 2, sentado_z * 0.55, rumo)
    _raiz(p, f1, ax, ay, sentado_z - 0.012, rumo)          # afunda um pouco (exagero)
    _raiz(p, f1 + 3, ax, ay, sentado_z, rumo)
    p.coluna(T.S(meio), 24, 0, 0)                          # inclina para a frente ao descer
    p.coluna(T.S(f1 + 3), 4, 0, 0)
    for fr in (f0, meio, f1, f1 + 3):                      # pés plantados no mundo
        z = {f0: 0.0, meio: sentado_z * 0.55, f1: sentado_z - 0.012, f1 + 3: sentado_z}[fr]
        px = {f0: de_pe[0], meio: (de_pe[0] + ax) / 2, f1: ax, f1 + 3: ax}[fr]
        py = {f0: de_pe[1], meio: (de_pe[1] + ay) / 2, f1: ay, f1 + 3: ay}[fr]
        for lado in ("e", "d"):
            s = -1 if lado == "e" else 1
            mundo = (de_pe[0] + s * 0.11 * math.cos(rumo), de_pe[1] + s * 0.11 * math.sin(rumo), PE_PARADO[2])
            lx, ly, lz = logica.para_local((px, py, z, rumo), mundo)
            loc(p.alvos_pe[lado], fr, lx, ly, lz)
            loc(p.polos_joelho[lado], fr, 0.13 * s, -0.9, 0.6)
    for lado in ("e", "d"):                                # mãos no colo
        maos(p, lado, T.S(f1 + 3), 0.14, -0.25, 0.76 + sentado_z)
        p.gesto(lado, T.S(f1 + 3), "relaxada")
    p.sentado = (ax, ay, az, rumo, de_pe)
    return T.S(f1 + 3)


@acao("levantar", "locomocao", "Levanta do assento (inverso de sentar): inclina, sobe, fica de pé.", 0.7,
      {"seg": "s", "duracao": 0.7}, partes=("raiz", "pernas", "coluna"), sinonimos=("levanta", "levantando", "fica de pe"))
def levantar(p, seg, duracao=0.7):
    T = p.t
    ax, ay, az, rumo, de_pe = p.sentado
    sentado_z = az + 0.14 - 0.74
    f0, f1 = T.F(seg), T.F(seg + duracao)
    meio = (f0 + f1) // 2
    p.coluna(T.S(f0), 4, 0, 0)
    p.coluna(T.S(meio), 28, 0, 0)
    for fr, (px, py, z) in ((f0, (ax, ay, sentado_z)), (meio, ((de_pe[0] + ax) / 2, (de_pe[1] + ay) / 2,
                                                                sentado_z * 0.5)),
                            (f1, (de_pe[0], de_pe[1], 0.012)), (f1 + 3, (de_pe[0], de_pe[1], 0.0))):
        _raiz(p, fr, px, py, z, rumo)
        for lado in ("e", "d"):
            s = -1 if lado == "e" else 1
            mundo = (de_pe[0] + s * 0.11 * math.cos(rumo), de_pe[1] + s * 0.11 * math.sin(rumo), PE_PARADO[2])
            lx, ly, lz = logica.para_local((px, py, z, rumo), mundo)
            loc(p.alvos_pe[lado], fr, lx, ly, lz)
    parado(p, T.S(f1 + 3))
    p.sentado = None
    p.ultimo_rumo = rumo
    return T.S(f1 + 3)


def euler_deitado(eixo_cabeca, frente):
    """Rotação da raiz com a cabeça para eixo_cabeca e o rosto virado para `frente` (mundo)."""
    from mathutils import Matrix
    z = Vector(eixo_cabeca).normalized()
    y = -Vector(frente).normalized()
    x = y.cross(z)
    return Matrix((x, y, z)).transposed().to_euler("XYZ")


@acao("deitar", "locomocao", "Põe o personagem deitado com a cabeça num ponto (ex.: âncora 'travesseiro' da cama). "
      "de_costas=True: rosto para cima.", 0.0,
      {"seg": "s", "cabeca": "(x, y, z) mundo", "direcao_pes": "(dx, dy, dz)", "de_costas": True})
def deitar(p, seg, cabeca, direcao_pes, de_costas=True, transicao=0.0):
    T = p.t
    pes = Vector(direcao_pes).normalized()
    eixo = -pes
    frente = Vector((0, 0, 1)) if de_costas else Vector((0, 0, -1))
    eul = euler_deitado(eixo, frente)
    pos = Vector(cabeca) - eixo * p.CAB.z
    fr = T.F(seg)
    if transicao:
        p.raiz.keyframe_insert("location", frame=T.F(seg - transicao))
        p.raiz.keyframe_insert("rotation_euler", frame=T.F(seg - transicao))
    p.raiz.rotation_mode = "XYZ"
    p.raiz.location = pos
    p.raiz.rotation_euler = eul
    p.raiz.keyframe_insert("location", frame=fr)
    p.raiz.keyframe_insert("rotation_euler", frame=fr)
    parado(p, seg)
    rot(p.pescoco, fr, 12, 0, 0)                           # queixo levemente para o peito (travesseiro)
    return seg
