"""Home office: escrivaninha, cadeira giratória, notebook, monitor, teclado e mouse, luminária de mesa."""
import math

from estudio.base import bevel, caixa, peca, prim
from estudio.luzes import luz as criar_luz

from .materiais import garantir
from .registro import ativo


@ativo("escrivaninha", "escritorio", "Escrivaninha de madeira clara com pés pretos e gaveteiro à direita.",
       (1.2, 0.6, 0.75), ancoras={"tampo": (0, 0, 0.75)}, params={"largura": 1.2})
def escrivaninha(M, largura=1.2):
    garantir(M, "madeira_clara", "plastico_preto", "eletro_branco", "inox")
    hw = largura / 2
    bevel(caixa("escr_tampo", M["madeira_clara"], -hw, hw, -0.3, 0.3, 0.72, 0.75), 0.008)
    for i, (x, y) in enumerate(((-hw + 0.04, -0.26), (-hw + 0.04, 0.26))):
        caixa(f"escr_pe_{i}", M["plastico_preto"], x - 0.02, x + 0.02, y - 0.02, y + 0.02, 0.0, 0.72)
    caixa("escr_gaveteiro", M["eletro_branco"], hw - 0.42, hw - 0.02, -0.28, 0.28, 0.0, 0.72, chanfro=0.008)
    for i in range(3):
        z0 = 0.04 + i * 0.225
        caixa(f"escr_gaveta_{i}", M["eletro_branco"], hw - 0.41, hw - 0.03, -0.3, -0.28, z0, z0 + 0.21, chanfro=0.005)
        caixa(f"escr_puxa_{i}", M["inox"], hw - 0.27, hw - 0.17, -0.32, -0.3, z0 + 0.17, z0 + 0.185, chanfro=0.003)


@ativo("cadeira_escritorio", "escritorio", "Cadeira giratória preta com encosto em tela, base estrela de 5 pés e "
       "rodízios. Frente para -Y.", (0.62, 0.62, 1.05), ancoras={"assento": (0, 0.02, 0.48)})
def cadeira_escritorio(M):
    garantir(M, "plastico_preto", "inox", "plastico_cinza")
    for i in range(5):
        a = i / 5 * math.tau + math.pi / 2
        peca("cube", f"cad_pe_{i}", M["plastico_preto"], (0.15 * math.cos(a), 0.15 * math.sin(a), 0.07),
             (0.15, 0.022, 0.015), rotation=(0, 0, math.degrees(a)))
        prim("sphere", f"cad_rodizio_{i}", M["plastico_preto"], (0.29 * math.cos(a), 0.29 * math.sin(a), 0.03),
             (0.03, 0.022, 0.03))
    prim("cyl", "cad_coluna", M["inox"], (0, 0, 0.26), (0.025, 0.025, 0.18))
    bevel(caixa("cad_assento", M["plastico_cinza"], -0.25, 0.25, -0.24, 0.24, 0.42, 0.48), 0.025)
    caixa("cad_haste", M["plastico_preto"], -0.03, 0.03, 0.22, 0.26, 0.42, 0.72)
    bevel(caixa("cad_encosto", M["plastico_cinza"], -0.23, 0.23, 0.24, 0.29, 0.6, 1.05), 0.03)
    for s in (-1, 1):
        caixa(f"cad_braco_{s}", M["plastico_preto"], 0.25 * s - 0.02, 0.25 * s + 0.02, -0.12, 0.18, 0.6, 0.63,
              chanfro=0.008)
        caixa(f"cad_braco_suporte_{s}", M["plastico_preto"], 0.25 * s - 0.015, 0.25 * s + 0.015, 0.02, 0.06, 0.47, 0.6)


@ativo("notebook", "escritorio", "Notebook prata aberto com tela ligada (azul) e teclado escuro.", (0.34, 0.25, 0.24),
       ancoras={"tela": (0, 0.11, 0.13)}, params={"ligado": True})
def notebook(M, ligado=True):
    garantir(M, "inox", "plastico_preto", "tela_ligada", "vidro_escuro")
    caixa("nb_base", M["inox"], -0.17, 0.17, -0.12, 0.12, 0.0, 0.015, chanfro=0.004)
    caixa("nb_teclado", M["plastico_preto"], -0.15, 0.15, -0.02, 0.1, 0.015, 0.017)
    caixa("nb_touch", M["plastico_preto"], -0.05, 0.05, -0.1, -0.04, 0.015, 0.0165)
    tampa = peca("cube", "nb_tampa", M["inox"], (0, 0.12 + 0.11 * math.sin(math.radians(15)), 0.11),
                 (0.17, 0.005, 0.11), rotation=(-15, 0, 0))
    bevel(tampa, 0.004)
    peca("cube", "nb_tela", M["tela_ligada" if ligado else "vidro_escuro"],
         (0, 0.114 + 0.11 * math.sin(math.radians(15)), 0.115), (0.155, 0.002, 0.095), rotation=(-15, 0, 0))


@ativo("monitor", "escritorio", "Monitor de 24\" com tela ligada, pé preto.", (0.56, 0.2, 0.45),
       ancoras={"tela": (0, 0.0, 0.3)}, params={"ligado": True})
def monitor(M, ligado=True):
    garantir(M, "plastico_preto", "tela_ligada", "vidro_escuro")
    caixa("mon_pe", M["plastico_preto"], -0.12, 0.12, -0.08, 0.1, 0.0, 0.012, chanfro=0.004)
    caixa("mon_haste", M["plastico_preto"], -0.025, 0.025, 0.04, 0.06, 0.0, 0.2)
    caixa("mon_moldura", M["plastico_preto"], -0.28, 0.28, -0.01, 0.02, 0.14, 0.46, chanfro=0.006)
    caixa("mon_tela", M["tela_ligada" if ligado else "vidro_escuro"], -0.27, 0.27, -0.012, -0.01, 0.15, 0.45)


@ativo("teclado_mouse", "escritorio", "Teclado sem fio cinza e mouse (o mouse à direita).", (0.55, 0.15, 0.03))
def teclado_mouse(M):
    garantir(M, "plastico_cinza", "plastico_preto")
    caixa("tec_corpo", M["plastico_cinza"], -0.22, 0.2, -0.065, 0.065, 0.0, 0.018, chanfro=0.005)
    for r in range(4):
        for c in range(14):
            caixa(f"tec_k_{r}_{c}", M["plastico_preto"], -0.21 + c * 0.0285, -0.21 + c * 0.0285 + 0.024,
                  -0.055 + r * 0.028, -0.055 + r * 0.028 + 0.023, 0.018, 0.024)
    prim("sphere", "mouse", M["plastico_preto"], (0.27, 0.0, 0.015), (0.032, 0.05, 0.02))


@ativo("luminaria_mesa", "escritorio", "Luminária de mesa articulada amarela com luz quente pontual.", (0.2, 0.3, 0.5),
       ancoras={"cupula": (0, -0.18, 0.42)}, params={"luz": True, "energia": 25})
def luminaria_mesa(M, luz=True, energia=25):
    garantir(M, "fruta_amarela", "plastico_preto", "abajur_cupula")
    prim("cyl", "lum_base", M["plastico_preto"], (0, 0.05, 0.01), (0.07, 0.07, 0.01))
    peca("cyl", "lum_braco1", M["fruta_amarela"], (0, 0.02, 0.17), (0.01, 0.01, 0.17), rotation=(-12, 0, 0))
    peca("cyl", "lum_braco2", M["fruta_amarela"], (0, -0.08, 0.38), (0.01, 0.01, 0.12), rotation=(60, 0, 0))
    peca("cone", "lum_cupula", M["fruta_amarela"], (0, -0.18, 0.42), (1, 1, 1), rotation=(-35, 0, 0),
         radius1=0.07, radius2=0.025, depth=0.1)
    prim("sphere", "lum_lampada", M["abajur_cupula"], (0, -0.2, 0.39), (0.022,) * 3)
    if luz:
        criar_luz("lum_luz", "SPOT", energia, (1.0, 0.85, 0.6), (0, -0.2, 0.38), (0, -0.3, 0.0), 0.05)

