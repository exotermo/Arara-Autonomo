"""Parque: árvore, arbusto, banco de praça, poste, lixeira, canteiro de flores."""
import math

from estudio.base import bevel, caixa, prim
from estudio.luzes import luz as criar_luz

from .materiais import garantir
from .registro import ativo


@ativo("arvore", "parque", "Árvore cartoon: tronco cônico e copa de esferas agrupadas.", (2.4, 2.4, 4.2),
       ancoras={"copa": (0, 0, 3.0)}, params={"altura": 4.2, "semente": 1})
def arvore(M, altura=4.2, semente=1):
    garantir(M, "casca", "folhagem")
    e = altura / 4.2
    prim("cone", "arv_tronco", M["casca"], (0, 0, 1.1 * e), (1, 1, 1), radius1=0.22 * e, radius2=0.12 * e,
         depth=2.2 * e)
    for k, (dx, dy, dz, r) in enumerate(((0, 0, 3.0, 1.1), (0.7, 0.2, 2.7, 0.75), (-0.7, -0.1, 2.75, 0.8),
                                         (0.1, 0.6, 2.8, 0.75), (-0.1, -0.6, 2.9, 0.7), (0.3, -0.2, 3.6, 0.7))):
        a = semente * 1.3 + k
        prim("ico", f"arv_copa_{k}", M["folhagem"], (dx * e, dy * e, dz * e),
             (r * e, r * e * (0.9 + 0.1 * math.sin(a)), r * e * 0.85), subdivisions=3)


@ativo("arbusto", "parque", "Arbusto redondo (3 esferas).", (0.9, 0.7, 0.6))
def arbusto(M):
    garantir(M, "folhagem")
    for k, (dx, dy, r) in enumerate(((0, 0, 0.35), (0.3, 0.05, 0.25), (-0.28, -0.04, 0.27))):
        prim("ico", f"arb_{k}", M["folhagem"], (dx, dy, r * 0.8), (r, r, r * 0.85), subdivisions=3)


@ativo("banco_praca", "parque", "Banco de praça com ripas de madeira e pés de ferro. Frente para -Y.",
       (1.6, 0.6, 0.85), ancoras={"assento": (0, -0.03, 0.45), "assento_e": (-0.45, -0.03, 0.45),
                                  "assento_d": (0.45, -0.03, 0.45)})
def banco_praca(M):
    garantir(M, "madeira_clara", "ferro_pintado")
    for k in range(4):
        y0 = -0.24 + k * 0.105
        bevel(caixa(f"bp_ripa_{k}", M["madeira_clara"], -0.8, 0.8, y0, y0 + 0.09, 0.42, 0.45), 0.008)
    for k in range(3):
        z0 = 0.55 + k * 0.1
        bevel(caixa(f"bp_encosto_{k}", M["madeira_clara"], -0.8, 0.8, 0.2 + k * 0.025, 0.225 + k * 0.025, z0,
                    z0 + 0.08), 0.008)
    for s in (-1, 1):
        x = 0.68 * s
        caixa(f"bp_pe_f_{s}", M["ferro_pintado"], x - 0.025, x + 0.025, -0.25, -0.2, 0.0, 0.42)
        caixa(f"bp_pe_t_{s}", M["ferro_pintado"], x - 0.025, x + 0.025, 0.18, 0.23, 0.0, 0.85)
        caixa(f"bp_travessa_{s}", M["ferro_pintado"], x - 0.02, x + 0.02, -0.25, 0.23, 0.38, 0.42)
        caixa(f"bp_braco_{s}", M["ferro_pintado"], x - 0.02, x + 0.02, -0.25, 0.2, 0.6, 0.63, chanfro=0.008)


@ativo("poste", "parque", "Poste de praça com luminária (luz opcional para cena de fim de tarde).", (0.4, 0.4, 3.2),
       ancoras={"luminaria": (0, 0, 3.0)}, params={"luz": False, "energia": 150})
def poste(M, luz=False, energia=150):
    garantir(M, "ferro_pintado", "abajur_cupula")
    prim("cyl", "poste_base", M["ferro_pintado"], (0, 0, 0.1), (0.12, 0.12, 0.1))
    prim("cyl", "poste_haste", M["ferro_pintado"], (0, 0, 1.55), (0.05, 0.05, 1.45))
    prim("sphere", "poste_globo", M["abajur_cupula"], (0, 0, 3.08), (0.17, 0.17, 0.2))
    prim("cone", "poste_chapeu", M["ferro_pintado"], (0, 0, 3.3), (1, 1, 1), radius1=0.22, radius2=0.03, depth=0.12)
    if luz:
        criar_luz("poste_luz", "POINT", energia, (1.0, 0.8, 0.5), (0, 0, 3.05), (0, 0, 0), 0.1)


@ativo("lixeira", "parque", "Lixeira verde de praça com aro de metal.", (0.45, 0.45, 0.85),
       ancoras={"boca": (0, 0, 0.85)})
def lixeira(M):
    garantir(M, "ferro_pintado", "inox", "armario_cozinha")
    o = prim("cyl", "lix_corpo", M["armario_cozinha"], (0, 0, 0.45), (0.2, 0.2, 0.4))
    o.modifiers.new("esp", "SOLIDIFY").thickness = 0.01
    prim("torus", "lix_aro", M["inox"], (0, 0, 0.85), (1, 1, 1), major_radius=0.2, minor_radius=0.015)
    prim("cyl", "lix_haste", M["ferro_pintado"], (0, 0, 0.03), (0.06, 0.06, 0.03))


@ativo("flores", "parque", "Canteiro com flores rosa e amarelas (≈0,8 m).", (0.8, 0.5, 0.3))
def flores(M):
    garantir(M, "folhagem", "flor_rosa", "flor_amarela", "caminho")
    prim("cyl", "flor_canteiro", M["caminho"], (0, 0, 0.02), (0.42, 0.27, 0.02))
    for k in range(14):
        a = k * 2.4
        r = 0.08 + 0.025 * (k % 6)
        x, y = r * math.cos(a) * 1.5, r * math.sin(a)
        prim("cyl", f"flor_haste_{k}", M["folhagem"], (x, y, 0.12), (0.006, 0.006, 0.1), vertices=6)
        prim("ico", f"flor_{k}", M["flor_rosa" if k % 2 else "flor_amarela"], (x, y, 0.23), (0.035, 0.035, 0.02),
             subdivisions=2)
