"""Têxteis: travesseiro, cobertor (cai pelas bordas), meia largada."""
from estudio.base import prim

from .materiais import garantir
from .registro import ativo


@ativo("travesseiro", "textil", "Travesseiro fofo amarelo-claro (elipsoide).", (0.6, 0.38, 0.12),
       params={"escala": [0.3, 0.19, 0.06]})
def travesseiro(M, escala=(0.3, 0.19, 0.06)):
    garantir(M, "fronha")
    prim("sphere", "travesseiro", M["fronha"], (0, 0, escala[2]), tuple(escala), segments=48, ring_count=24)


@ativo("cobertor", "textil", "Cobertor xadrez que cobre um retângulo e cai pelas bordas; origem no centro, "
       "z = topo do apoio (ex.: âncora 'colchao' da cama).", (1.25, 1.5, 0.05),
       params={"largura": 0.93, "comprimento": 1.2, "sobra": 0.16})
def cobertor(M, largura=0.93, comprimento=1.2, sobra=0.16):
    from estudio.cenario_quarto import cobertor_sobre
    garantir(M, "cobertor")
    cobertor_sobre(M, "cobertor", -largura / 2, largura / 2, -comprimento / 2, comprimento / 2, 0.0, sobra=sobra)


@ativo("meia", "textil", "Meia largada no chão (xadrez amarelo/azul).", (0.18, 0.07, 0.04),
       params={"prefixo": "meia_chao"})
def meia(M, prefixo="meia_chao"):
    garantir(M, "meia")
    prim("sphere", prefixo, M["meia"], (0, 0, 0.02), (0.09, 0.035, 0.02))
