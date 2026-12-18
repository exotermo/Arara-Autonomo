"""Ações do boneco 2D. Mesmos nomes das reações do 3D (presets valem nos dois motores) + coçar, apontar e mostrar.

Cada ação recebe o boneco e o instante t (s), anima pivôs e rosto, marca o intervalo em b.ocupado (a fala e a
piscada não mexem no rosto ali), volta ao repouso e devolve o instante em que o boneco fica livre.
"""
from . import graficos as G


def _ocupa(b, t0, t1):
    b.ocupado.append((t0, t1))
    return t1


def susto(b, t, **_):
    b.rosto(t, "susto", "grito")
    b.sobrancelha(t, t + 0.08, -18)
    b.ir(t, t + 0.12, ombro_e=b.abrir("e", 150), cotovelo_e=b.abrir("e", 40),
         ombro_d=b.abrir("d", 150), cotovelo_d=b.abrir("d", 40), pescoco=0)
    b.pulo(t, 0.10, 0.3)
    G.tremidas(b.T, t, b.centro_rosto(), 0.5)
    b.rosto(t + 0.9, "aberto", b.base_boca)
    b.sobrancelha(t + 0.85, t + 1.0, 0)
    b.ir(t + 0.75, t + 1.05, ombro_e=0, cotovelo_e=0, ombro_d=0, cotovelo_d=0)
    return _ocupa(b, t, t + 1.05)


def sei_la(b, t, **_):
    b.rosto(t, "aberto", "triste")
    b.sobrancelha(t, t + 0.15, -12)
    b.ir(t, t + 0.25, ombro_e=b.abrir("e", 32), cotovelo_e=b.abrir("e", -95),
         ombro_d=b.abrir("d", 32), cotovelo_d=b.abrir("d", -95), pescoco=9)
    b.rosto(t + 1.0, None, b.base_boca)
    b.sobrancelha(t + 0.95, t + 1.15, 0)
    b.ir(t + 0.9, t + 1.2, ombro_e=0, cotovelo_e=0, ombro_d=0, cotovelo_d=0, pescoco=0)
    return _ocupa(b, t, t + 1.2)


def facepalm(b, t, lado="d", **_):
    cx, cz = 0.0, b.cz + 0.52 + 0.02          # rosto no espaço do quadril
    b.mao_em(lado, t, t + 0.22, (cx + (0.05 if lado == "d" else -0.05), cz))
    b.rosto(t + 0.2, "fechado", "triste")
    b.ir(t + 0.15, t + 0.35, pescoco=-6 if lado == "d" else 6)
    b.rosto(t + 1.1, "aberto", b.base_boca)
    b.ir(t + 1.0, t + 1.3, **{f"ombro_{lado}": 0, f"cotovelo_{lado}": 0}, pescoco=0)
    return _ocupa(b, t, t + 1.3)


def comemorar(b, t, **_):
    b.rosto(t, "feliz", "aberta")
    b.ir(t, t + 0.18, ombro_e=b.abrir("e", 160), cotovelo_e=b.abrir("e", 15),
         ombro_d=b.abrir("d", 160), cotovelo_d=b.abrir("d", 15))
    b.pulo(t + 0.05, 0.12, 0.34)
    b.pulo(t + 0.45, 0.08, 0.3)
    G.confete(b.T, t + 0.1, b.centro_rosto(), 1.0)
    b.rosto(t + 1.1, "aberto", "sorriso")
    b.ir(t + 1.0, t + 1.3, ombro_e=0, cotovelo_e=0, ombro_d=0, cotovelo_d=0)
    return _ocupa(b, t, t + 1.3)


def raiva(b, t, duracao=1.0, **_):
    b.rosto(t, "aberto", "grito")
    b.sobrancelha(t, t + 0.1, 22)
    b.ir(t, t + 0.15, ombro_e=b.abrir("e", 25), cotovelo_e=b.abrir("e", -110),
         ombro_d=b.abrir("d", 25), cotovelo_d=b.abrir("d", -110))
    k = t + 0.15
    while k < t + duracao - 0.1:           # punhos tremendo
        b.ir(k, k + 0.06, ombro_e=b.abrir("e", 30), ombro_d=b.abrir("d", 20))
        b.ir(k + 0.06, k + 0.12, ombro_e=b.abrir("e", 20), ombro_d=b.abrir("d", 30))
        k += 0.12
    G.tremidas(b.T, t, b.centro_rosto(), duracao)
    b.rosto(t + duracao, "aberto", b.base_boca)
    b.sobrancelha(t + duracao, t + duracao + 0.15, 0)
    b.ir(t + duracao, t + duracao + 0.25, ombro_e=0, cotovelo_e=0, ombro_d=0, cotovelo_d=0)
    return _ocupa(b, t, t + duracao + 0.25)


def desmaiar(b, t, volta=True, **_):
    b.rosto(t, "fechado", "aberta")
    b.ir(t, t + 0.35, quadril=-14, pescoco=-20, ombro_e=b.abrir("e", 40), ombro_d=b.abrir("d", 25),
         joelho_e=-8, joelho_d=8)
    fim = t + 1.2
    if volta:
        b.rosto(fim, "aberto", b.base_boca)
        b.ir(fim - 0.1, fim + 0.25, quadril=0, pescoco=0, ombro_e=0, ombro_d=0, joelho_e=0, joelho_d=0)
        fim += 0.25
    return _ocupa(b, t, fim)


def cochilar(b, t, duracao=1.4, **_):
    b.rosto(t, "fechado", "neutra")
    b.ir(t, t + 0.4, pescoco=14)
    G.zzz(b.T, t + 0.2, b.centro_rosto(), duracao)
    b.rosto(t + duracao, "susto", "aberta")
    b.ir(t + duracao, t + duracao + 0.12, pescoco=0)
    b.rosto(t + duracao + 0.5, "aberto", b.base_boca)
    return _ocupa(b, t, t + duracao + 0.5)


def cocar(b, t, duracao=1.2, lado="d", **_):
    """Coçando o outro braço (a cena do piolho)."""
    alvo_a = (-0.17 if lado == "d" else 0.17, 0.30)
    alvo_b = (-0.15 if lado == "d" else 0.15, 0.22)
    b.rosto(t, "aberto", "triste")
    b.mao_em(lado, t, t + 0.2, alvo_a)
    k, i = t + 0.2, 0
    while k < t + duracao:
        b.mao_em(lado, k, k + 0.1, alvo_b if i % 2 == 0 else alvo_a)
        k += 0.1
        i += 1
    b.ir(k, k + 0.25, **{f"ombro_{lado}": 0, f"cotovelo_{lado}": 0})
    b.rosto(k + 0.1, None, b.base_boca)
    return _ocupa(b, t, k + 0.25)


def apontar(b, t, alvo_mundo, lado=None, duracao=1.0, **_):
    """Braço esticado na direção de um ponto do cenário."""
    qx, qz = b.mundo_para_quadril(*alvo_mundo)
    lado = lado or ("d" if qx >= 0 else "e")
    b.rosto(t, "aberto", "aberta")
    import math
    ox = 0.215 if lado == "d" else -0.215
    ang = math.degrees(math.atan2(qz - 0.47, qx - ox)) + 90
    b.ir(t, t + 0.2, **{f"ombro_{lado}": ang, f"cotovelo_{lado}": 0})
    b.ir(t + duracao, t + duracao + 0.25, **{f"ombro_{lado}": 0})
    b.rosto(t + duracao, None, b.base_boca)
    return _ocupa(b, t, t + duracao + 0.25)


def olhar_camera(b, t, **_):
    """Fecho: sorriso aberto e joinha para quem assiste."""
    lado = "e" if "d" in b.segurando else "d"          # a mão direita pode estar com o produto
    b.rosto(t, "feliz", "sorriso")
    b.mao_em(lado, t, t + 0.25, (0.30 if lado == "d" else -0.30, 0.62))
    G.joinha(b.T, t + 0.2, b.mao[lado], 1.4)
    b.ir(t + 1.6, t + 1.9, **{f"ombro_{lado}": 0, f"cotovelo_{lado}": 0})
    return _ocupa(b, t, t + 1.9)


REACOES = {"susto": susto, "sei_la": sei_la, "facepalm": facepalm, "comemorar": comemorar, "raiva": raiva,
           "desmaiar": desmaiar, "cochilar": cochilar, "cocar": cocar}
FINAIS = {"olhar_camera": olhar_camera, "comemorar": comemorar, "sei_la": sei_la, "facepalm": facepalm}
