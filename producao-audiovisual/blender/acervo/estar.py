"""Sala de estar: sofá, rack, TV, mesa de centro, controle remoto, almofada."""
from estudio.base import bevel, caixa, prim

from .materiais import garantir
from .registro import ativo


@ativo("sofa", "estar", "Sofá azul de 3 lugares com almofadas de assento, encosto e braços arredondados. "
       "Frente para -Y.", (1.9, 0.88, 0.85), ancoras={"assento": (0, -0.05, 0.45), "assento_e": (-0.55, -0.05, 0.45),
                                                       "assento_d": (0.55, -0.05, 0.45)}, params={"largura": 1.9})
def sofa(M, largura=1.9):
    garantir(M, "estofado", "plastico_preto")
    hw = largura / 2
    bevel(caixa("sofa_base", M["estofado"], -hw + 0.15, hw - 0.15, -0.4, 0.4, 0.08, 0.32), 0.04)
    n = 3
    w = (largura - 0.3) / n
    for i in range(n):
        x0 = -hw + 0.15 + i * w
        bevel(caixa(f"sofa_assento_{i}", M["estofado"], x0 + 0.01, x0 + w - 0.01, -0.42, 0.2, 0.32, 0.45), 0.05)
        bevel(caixa(f"sofa_encosto_{i}", M["estofado"], x0 + 0.01, x0 + w - 0.01, 0.18, 0.4, 0.4, 0.85), 0.06)
    for s in (-1, 1):
        x0, x1 = (hw - 0.17, hw) if s > 0 else (-hw, -hw + 0.17)
        bevel(caixa(f"sofa_braco_{s}", M["estofado"], x0, x1, -0.42, 0.4, 0.08, 0.62), 0.06)
        for k, y in enumerate((-0.34, 0.32)):
            prim("cyl", f"sofa_pe_{s}_{k}", M["plastico_preto"], ((hw - 0.08) * s, y, 0.04), (0.025, 0.025, 0.04))


@ativo("rack", "estar", "Rack baixo de madeira clara com dois nichos e portas.", (1.6, 0.42, 0.5),
       ancoras={"tampo": (0, 0, 0.5)}, params={"largura": 1.6})
def rack(M, largura=1.6):
    garantir(M, "madeira_clara", "eletro_branco", "plastico_preto")
    hw = largura / 2
    bevel(caixa("rack_corpo", M["madeira_clara"], -hw, hw, -0.21, 0.21, 0.08, 0.5), 0.008)
    for i, s in enumerate((-1, 1)):
        caixa(f"rack_porta_{i}", M["eletro_branco"], (0.02 if s > 0 else -hw + 0.03), (hw - 0.03 if s > 0 else -0.02),
              -0.23, -0.21, 0.12, 0.46, chanfro=0.005)
    for i, x in enumerate((-hw + 0.06, hw - 0.06)):
        caixa(f"rack_pe_{i}", M["plastico_preto"], x - 0.02, x + 0.02, -0.17, 0.17, 0.0, 0.08)


@ativo("tv", "estar", "TV de 50\" com moldura fina e pé central; tela ligada (azul) ou desligada.", (1.12, 0.25, 0.72),
       ancoras={"tela": (0, -0.03, 0.42)}, params={"ligada": False})
def tv(M, ligada=False):
    garantir(M, "plastico_preto", "tela_ligada", "vidro_escuro")
    caixa("tv_pe", M["plastico_preto"], -0.18, 0.18, -0.1, 0.12, 0.0, 0.015, chanfro=0.004)
    caixa("tv_haste", M["plastico_preto"], -0.03, 0.03, 0.0, 0.03, 0.0, 0.1)
    caixa("tv_moldura", M["plastico_preto"], -0.56, 0.56, -0.02, 0.025, 0.08, 0.72, chanfro=0.006)
    caixa("tv_tela", M["tela_ligada" if ligada else "vidro_escuro"], -0.545, 0.545, -0.023, -0.02, 0.095, 0.705)


@ativo("mesa_centro", "estar", "Mesa de centro baixa de madeira com tampo arredondado.", (0.9, 0.5, 0.4),
       ancoras={"tampo": (0, 0, 0.4)})
def mesa_centro(M):
    garantir(M, "madeira_clara", "plastico_preto")
    bevel(caixa("mc_tampo", M["madeira_clara"], -0.45, 0.45, -0.25, 0.25, 0.36, 0.4), 0.02)
    for i, (x, y) in enumerate(((-0.4, -0.2), (0.4, -0.2), (-0.4, 0.2), (0.4, 0.2))):
        prim("cyl", f"mc_pe_{i}", M["plastico_preto"], (x, y, 0.18), (0.018, 0.018, 0.18))


@ativo("controle_remoto", "estar", "Controle remoto preto com botões coloridos.", (0.05, 0.17, 0.02))
def controle_remoto(M):
    garantir(M, "plastico_preto", "galao_vermelho", "plastico_cinza")
    caixa("ctrl_corpo", M["plastico_preto"], -0.024, 0.024, -0.085, 0.085, 0.0, 0.018, chanfro=0.006)
    prim("cyl", "ctrl_power", M["galao_vermelho"], (0.0, -0.065, 0.019), (0.007, 0.007, 0.002))
    for r in range(3):
        for c in range(3):
            prim("cyl", f"ctrl_b_{r}_{c}", M["plastico_cinza"], (-0.012 + 0.012 * c, -0.03 + 0.02 * r, 0.019),
                 (0.004, 0.004, 0.002), vertices=10)


@ativo("almofada", "estar", "Almofada amarela fofa (encostar no sofá: rot e pos à mão).", (0.4, 0.14, 0.4))
def almofada(M):
    garantir(M, "almofada")
    o = prim("sphere", "almofada", M["almofada"], (0, 0, 0.2), (0.2, 0.07, 0.2))
    for v in o.data.vertices:
        x, z = abs(v.co.x) / 0.2, abs(v.co.z - 0.0) / 0.2
        v.co.y *= 1 - 0.35 * max(x, z) ** 4
