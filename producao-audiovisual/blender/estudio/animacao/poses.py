"""Poses canônicas. Toda ação parte de `parado` e volta a ele: é isso que mantém os cortes
coesos entre episódios."""
from .registro import acao

MAOS_PARADO = (0.27, -0.02, 0.74)          # alvo da mão direita no espaço da raiz (esquerda: x negativo)
POLO_PARADO = (0.4, 0.45, 0.05)            # polo do cotovelo (espaço do quadril)
PE_PARADO = (0.095, 0.0, 0.11)
JOELHO_PARADO = (0.095, -0.6, 0.42)


def _sg(lado):
    return -1 if lado == "e" else 1


@acao("parado", "poses", "De pé, braços soltos, mãos relaxadas, coluna reta. Partida e chegada de toda ação.", 0.0,
      {"bracos": True, "pernas": True, "corpo": True})
def parado(p, seg, bracos=True, pernas=True, corpo=True):
    if bracos:
        for lado in ("e", "d"):
            s = _sg(lado)
            p.alvo(lado, seg, MAOS_PARADO[0] * s, MAOS_PARADO[1], MAOS_PARADO[2])
            p.polo(lado, seg, POLO_PARADO[0] * s, POLO_PARADO[1], POLO_PARADO[2])
            p.gesto(lado, seg, "relaxada")
            p.punho(lado, seg, 0, 0)
            p.mira(lado, seg, 0.0)
            p.borracha(lado, seg, 0.0)
    if pernas and getattr(p, "alvos_pe", None):
        for lado in ("e", "d"):
            s = _sg(lado)
            p.perna(lado, seg, (PE_PARADO[0] * s, PE_PARADO[1], PE_PARADO[2]),
                    (JOELHO_PARADO[0] * s, JOELHO_PARADO[1], JOELHO_PARADO[2]))
    if corpo:
        p.coluna(seg, 0, 0, 0)
        p.pose_corpo(seg, (0, 0, 0), (0, 0, 0))


def maos(p, lado, seg, x, y, z, polo=None):
    """Alvo da mão com o x espelhado pelo lado (x > 0 = para fora)."""
    s = _sg(lado)
    p.alvo(lado, seg, x * s, y, z)
    if polo is not None:
        p.polo(lado, seg, polo[0] * s, polo[1], polo[2])
