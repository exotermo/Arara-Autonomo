"""Decoração: vaso de planta, suculenta, abajur, pilha de livros, tapete redondo, quadro abstrato."""
import math

from estudio.base import bevel, prim
from estudio.luzes import luz

from .materiais import garantir
from .registro import ativo


@ativo("vaso_planta", "decoracao", "Vaso cilíndrico de chão com folhagem alongada (planta de canto).",
       (0.4, 0.4, 0.8), params={"raio": 0.14, "altura": 0.34, "folhas": 9, "anel": [0.1, 0.08], "folha": [0.06, 0.06, 0.2],
                                "z_folha": 0.55, "var_z": 0.12, "passo": 5, "mat_vaso": "vaso_q", "mat_folha": "planta_q",
                                "prefixo": "q"})
def vaso_planta(M, raio=0.14, altura=0.34, folhas=9, anel=(0.1, 0.08), folha=(0.06, 0.06, 0.2), z_folha=0.55, var_z=0.12,
                passo=5, mat_vaso="vaso_q", mat_folha="planta_q", prefixo="q"):
    garantir(M, mat_vaso, mat_folha)
    nome_vaso, nome_folha = (f"vaso_{prefixo}", f"folha_{prefixo}") if prefixo != "chao" else ("vaso_chao", "folhagem")
    bevel(prim("cyl", nome_vaso, M[mat_vaso], (0, 0, altura / 2), (raio, raio, altura / 2)), 0.02)
    for i in range(folhas):
        a = i / folhas * math.tau
        prim("sphere", f"{nome_folha}_{i}", M[mat_folha], (anel[0] * math.cos(a), anel[1] * math.sin(a),
                                                          z_folha + var_z * ((i * passo) % 3) / 2),
             tuple(folha), rotation=(25 * math.sin(a), 25 * math.cos(a), 0), segments=16, ring_count=10)


@ativo("suculenta", "decoracao", "Vasinho branco de mesa com suculenta (6 folhas).", (0.1, 0.1, 0.14))
def suculenta(M):
    garantir(M, "branco_tinta", "planta")
    prim("cyl", "vasinho", M["branco_tinta"], (0, 0, 0.045), (0.045, 0.045, 0.045))
    for i in range(6):
        a = i / 6 * math.tau
        prim("sphere", f"suculenta_{i}", M["planta"], (0.022 * math.cos(a), 0.022 * math.sin(a), 0.1),
             (0.018, 0.018, 0.035), rotation=(35 * math.sin(a), -35 * math.cos(a), 0), segments=12, ring_count=8)


@ativo("abajur", "decoracao", "Abajur de mesa (base turquesa, cúpula laranja emissiva) com luz pontual quente.",
       (0.24, 0.24, 0.38), ancoras={"cupula": (0, 0, 0.31)}, params={"luz": True, "energia": 35, "especular": 1.0})
def abajur(M, luz=True, energia=35, especular=1.0):
    garantir(M, "abajur_base", "abajur_cupula", "metal")
    prim("cyl", "abajur_base", M["abajur_base"], (0, 0, 0.07), (0.05, 0.05, 0.07))
    prim("cyl", "abajur_haste", M["metal"], (0, 0, 0.19), (0.008, 0.008, 0.07), vertices=12)
    prim("cone", "abajur_cupula", M["abajur_cupula"], (0, 0, 0.31), (1, 1, 1),
         radius1=0.12, radius2=0.07, depth=0.14, end_fill_type="NOTHING")
    if luz:
        lz = _luz("abajur_luz", "POINT", energia, (1.0, 0.62, 0.3), (0, 0, 0.27), (-0.07, -0.03, -0.55), 0.06)
        lz.data.specular_factor = especular       # < 1: sem a "bolinha" refletida em piso envernizado


_luz = luz


@ativo("pilha_livros", "decoracao", "Livros deitados empilhados (capas lisas, sem texto).", (0.16, 0.12, 0.06),
       ancoras={"topo": (0, 0, 0.058)}, params={"cores": ["livro_q1", "livro_q2"]})
def pilha_livros(M, cores=("livro_q1", "livro_q2")):
    garantir(M, *cores)
    for i, m in enumerate(cores):
        bevel(prim("cube", f"livro_criado_{i}", M[m], (0, 0, 0.015 + 0.03 * i), (0.08, 0.06, 0.014),
                   rotation=(0, 0, 8 * i)), 0.003)
    return {"topo": (0, 0, 0.03 * len(cores) - 0.002)}


@ativo("tapete_redondo", "decoracao", "Tapete oval xadrez turquesa.", (0.84, 1.2, 0.012),
       params={"rx": 0.42, "ry": 0.6})
def tapete_redondo(M, rx=0.42, ry=0.6):
    garantir(M, "tapete")
    prim("cyl", "tapete", M["tapete"], (0, 0, 0.006), (rx, ry, 0.006), vertices=64)


@ativo("quadro_abstrato", "decoracao", "Quadro de parede sem texto (céu noturno e lua). Origem no centro do verso, "
       "encostado na parede; frente para −Y.", (0.52, 0.05, 0.38))
def quadro_abstrato(M):
    garantir(M, "madeira_cama", "ceu_noite", "lua")
    bevel(prim("cube", "quadro_moldura", M["madeira_cama"], (0, -0.02, 0), (0.26, 0.02, 0.19)), 0.01)
    prim("cube", "quadro_tela", M["ceu_noite"], (0, -0.042, 0), (0.22, 0.004, 0.15))
    prim("sphere", "quadro_lua", M["lua"], (0.07, -0.05, 0.05), (0.05, 0.004, 0.05))
