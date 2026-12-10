"""Cozinha: geladeira, fogão, pia com bancada, armário aéreo, micro-ondas, panela, chaleira, fruteira."""
import math

from estudio.base import apaga, bevel, caixa, peca, prim

from .materiais import garantir
from .registro import ativo


@ativo("geladeira", "cozinha", "Geladeira branca duplex (freezer em cima), puxadores de inox.", (0.7, 0.7, 1.8),
       ancoras={"topo": (0, 0, 1.8), "porta": (0, -0.35, 1.0)})
def geladeira(M):
    garantir(M, "eletro_branco", "inox", "plastico_cinza")
    caixa("gel_corpo", M["eletro_branco"], -0.35, 0.35, -0.33, 0.35, 0.03, 1.8, chanfro=0.03)
    caixa("gel_freezer", M["eletro_branco"], -0.34, 0.34, -0.36, -0.33, 1.3, 1.78, chanfro=0.015)
    caixa("gel_porta", M["eletro_branco"], -0.34, 0.34, -0.36, -0.33, 0.06, 1.28, chanfro=0.015)
    for nome, z0, z1 in (("gel_puxa_f", 1.36, 1.58), ("gel_puxa_p", 0.9, 1.22)):
        caixa(nome, M["inox"], 0.25, 0.28, -0.4, -0.37, z0, z1, chanfro=0.008)
    caixa("gel_rodape", M["plastico_cinza"], -0.33, 0.33, -0.34, 0.3, 0.0, 0.06)


@ativo("fogao", "cozinha", "Fogão branco de 4 bocas com mesa de inox, botões e forno com visor escuro.",
       (0.6, 0.62, 0.9), ancoras={"mesa": (0, 0, 0.9), "boca_fe": (-0.13, -0.12, 0.92), "boca_fd": (0.13, -0.12, 0.92),
                                  "boca_te": (-0.13, 0.13, 0.92), "boca_td": (0.13, 0.13, 0.92)})
def fogao(M):
    garantir(M, "eletro_branco", "inox", "plastico_preto", "vidro_escuro")
    caixa("fog_corpo", M["eletro_branco"], -0.3, 0.3, -0.3, 0.3, 0.0, 0.88, chanfro=0.015)
    caixa("fog_mesa", M["inox"], -0.3, 0.3, -0.3, 0.3, 0.88, 0.9, chanfro=0.005)
    for i, (x, y) in enumerate(((-0.13, -0.12), (0.13, -0.12), (-0.13, 0.13), (0.13, 0.13))):
        prim("torus", f"fog_trempe_{i}", M["plastico_preto"], (x, y, 0.91), (1, 1, 1),
             major_radius=0.075, minor_radius=0.008)
        prim("cyl", f"fog_queimador_{i}", M["plastico_preto"], (x, y, 0.905), (0.035, 0.035, 0.008))
    caixa("fog_painel", M["eletro_branco"], -0.3, 0.3, -0.33, -0.3, 0.72, 0.86, chanfro=0.008)
    for i in range(4):
        peca("cyl", f"fog_botao_{i}", M["plastico_preto"], (-0.18 + 0.12 * i, -0.345, 0.79), (0.02, 0.02, 0.012),
             rotation=(90, 0, 0), vertices=16)
    caixa("fog_visor", M["vidro_escuro"], -0.22, 0.22, -0.31, -0.3, 0.22, 0.6, chanfro=0.02)
    caixa("fog_puxador", M["inox"], -0.2, 0.2, -0.36, -0.33, 0.64, 0.66, chanfro=0.008)


@ativo("pia_bancada", "cozinha", "Bancada de pedra escura sobre armário verde-água, com cuba de inox e torneira "
       "gooseneck. A cuba fica à esquerda; a direita é tampo livre.", (1.6, 0.6, 0.9),
       ancoras={"bancada": (0.4, 0.0, 0.9), "cuba": (-0.35, 0.0, 0.9), "torneira": (-0.35, 0.22, 1.2)},
       params={"largura": 1.6})
def pia_bancada(M, largura=1.6):
    garantir(M, "armario_cozinha", "bancada_pedra", "inox", "plastico_cinza")
    hw = largura / 2
    caixa("pia_armario", M["armario_cozinha"], -hw + 0.02, hw - 0.02, -0.27, 0.3, 0.1, 0.86, chanfro=0.01)
    caixa("pia_rodape", M["plastico_cinza"], -hw + 0.04, hw - 0.04, -0.24, 0.28, 0.0, 0.1)
    n = max(2, round(largura / 0.4))
    for i in range(n):
        x0 = -hw + 0.04 + i * (largura - 0.08) / n
        x1 = x0 + (largura - 0.08) / n - 0.012
        caixa(f"pia_porta_{i}", M["armario_cozinha"], x0, x1, -0.29, -0.27, 0.14, 0.82, chanfro=0.006)
        caixa(f"pia_puxa_{i}", M["inox"], x1 - 0.05, x1 - 0.035, -0.31, -0.29, 0.62, 0.78, chanfro=0.004)
    # tampo com furo da cuba (4 peças) + cuba
    cx0, cx1, cy0, cy1 = -0.6, -0.1, -0.2, 0.18
    caixa("pia_tampo_e", M["bancada_pedra"], -hw, cx0, -0.3, 0.3, 0.86, 0.9)
    caixa("pia_tampo_d", M["bancada_pedra"], cx1, hw, -0.3, 0.3, 0.86, 0.9)
    caixa("pia_tampo_f", M["bancada_pedra"], cx0, cx1, -0.3, cy0, 0.86, 0.9)
    caixa("pia_tampo_t", M["bancada_pedra"], cx0, cx1, cy1, 0.3, 0.86, 0.9)
    caixa("pia_cuba_fundo", M["inox"], cx0, cx1, cy0, cy1, 0.7, 0.71)
    for nome, a in (("pia_cuba_f", (cx0, cx1, cy0, cy0 + 0.01)), ("pia_cuba_t", (cx0, cx1, cy1 - 0.01, cy1)),
                    ("pia_cuba_e", (cx0, cx0 + 0.01, cy0, cy1)), ("pia_cuba_d", (cx1 - 0.01, cx1, cy0, cy1))):
        caixa(nome, M["inox"], *a, 0.7, 0.88)
    prim("cyl", "pia_torneira_base", M["inox"], (-0.35, 0.24, 0.94), (0.022, 0.022, 0.04))
    prim("cyl", "pia_torneira_haste", M["inox"], (-0.35, 0.24, 1.08), (0.012, 0.012, 0.14))
    peca("torus", "pia_torneira_curva", M["inox"], (-0.35, 0.17, 1.22), (1, 1, 1), rotation=(0, 90, 0),
         major_radius=0.07, minor_radius=0.012)
    prim("cyl", "pia_torneira_bico", M["inox"], (-0.35, 0.1, 1.17), (0.012, 0.012, 0.05))
    caixa("pia_tampo_rodabanca", M["bancada_pedra"], -hw, hw, 0.28, 0.3, 0.9, 1.0)


@ativo("armario_aereo", "cozinha", "Armário aéreo verde-água de 2 portas (pendurar com pos z≈1,5).", (1.2, 0.35, 0.7),
       ancoras={"embaixo": (0, 0, 0)}, params={"largura": 1.2})
def armario_aereo(M, largura=1.2):
    garantir(M, "armario_cozinha", "inox")
    hw = largura / 2
    caixa("aereo_corpo", M["armario_cozinha"], -hw, hw, -0.17, 0.18, 0.0, 0.7, chanfro=0.01)
    for i, s in enumerate((-1, 1)):
        x0, x1 = (-hw + 0.02, -0.006) if s < 0 else (0.006, hw - 0.02)
        caixa(f"aereo_porta_{i}", M["armario_cozinha"], x0, x1, -0.19, -0.17, 0.02, 0.68, chanfro=0.006)
        caixa(f"aereo_puxa_{i}", M["inox"], 0.03 * s - 0.0075, 0.03 * s + 0.0075, -0.21, -0.19, 0.03, 0.16, chanfro=0.004)


@ativo("micro_ondas", "cozinha", "Micro-ondas branco com visor escuro e painel de botões.", (0.5, 0.38, 0.3),
       ancoras={"topo": (0, 0, 0.3)})
def micro_ondas(M):
    garantir(M, "eletro_branco", "vidro_escuro", "plastico_preto", "tela_ligada")
    caixa("mo_corpo", M["eletro_branco"], -0.25, 0.25, -0.19, 0.19, 0.0, 0.3, chanfro=0.015)
    caixa("mo_visor", M["vidro_escuro"], -0.22, 0.08, -0.2, -0.19, 0.04, 0.26, chanfro=0.01)
    caixa("mo_display", M["tela_ligada"], 0.11, 0.22, -0.2, -0.19, 0.22, 0.26)
    for i in range(6):
        peca("cyl", f"mo_botao_{i}", M["plastico_preto"], (0.135 + 0.06 * (i % 2), -0.2, 0.17 - 0.045 * (i // 2)),
             (0.011, 0.011, 0.004), rotation=(90, 0, 0), vertices=12)


@ativo("panela", "cozinha", "Panela de inox com tampa e duas alças.", (0.3, 0.24, 0.16),
       ancoras={"tampa": (0, 0, 0.15)})
def panela(M):
    garantir(M, "inox", "plastico_preto")
    prim("cyl", "panela_corpo", M["inox"], (0, 0, 0.065), (0.11, 0.11, 0.065))
    prim("cyl", "panela_tampa", M["inox"], (0, 0, 0.135), (0.115, 0.115, 0.006))
    prim("sphere", "panela_pegador", M["plastico_preto"], (0, 0, 0.15), (0.02, 0.02, 0.014))
    for s in (-1, 1):
        peca("torus", f"panela_alca_{s}", M["plastico_preto"], (0.125 * s, 0, 0.1), (1, 1, 1), rotation=(90, 0, 0),
             major_radius=0.022, minor_radius=0.006)


@ativo("chaleira", "cozinha", "Chaleira vermelha arredondada com bico e alça preta.", (0.26, 0.18, 0.24),
       ancoras={"alca": (0, 0, 0.22)})
def chaleira(M):
    garantir(M, "galao_vermelho", "plastico_preto")
    prim("sphere", "chal_corpo", M["galao_vermelho"], (0, 0, 0.09), (0.09, 0.09, 0.085))
    bico = peca("cone", "chal_bico", M["galao_vermelho"], (0.1, 0, 0.12), (1, 1, 1), rotation=(0, 55, 0),
                radius1=0.02, radius2=0.008, depth=0.1)
    bico.name = "chal_bico"
    peca("torus", "chal_alca", M["plastico_preto"], (0, 0, 0.18), (1, 1, 1), rotation=(90, 0, 0),
         major_radius=0.055, minor_radius=0.009)
    prim("sphere", "chal_tampa", M["plastico_preto"], (0, 0, 0.17), (0.025, 0.025, 0.012))


@ativo("fruteira", "cozinha", "Fruteira de madeira com maçãs, laranjas e banana.", (0.3, 0.3, 0.14))
def fruteira(M):
    garantir(M, "madeira_clara", "fruta_vermelha", "fruta_laranja", "fruta_amarela")
    tig = prim("sphere", "frut_tigela", M["madeira_clara"], (0, 0, 0.06), (0.14, 0.14, 0.06),
               pre=apaga(lambda c: c.z > 0.4))
    tig.modifiers.new("esp", "SOLIDIFY").thickness = 0.01
    for i, (mat, a, r) in enumerate((("fruta_vermelha", 0, 0.05), ("fruta_laranja", 2.1, 0.05),
                                     ("fruta_vermelha", 4.2, 0.05), ("fruta_laranja", 1.0, 0.0))):
        prim("sphere", f"frut_{i}", M[mat], (r * math.cos(a), r * math.sin(a), 0.1 + (0.04 if r == 0 else 0)),
             (0.04, 0.04, 0.038), segments=20, ring_count=12)
    peca("torus", "frut_banana", M["fruta_amarela"], (0.0, -0.02, 0.12), (1, 1, 1), rotation=(0, -20, 30),
         major_radius=0.07, minor_radius=0.018, pre=apaga(lambda c: c.y > 0.025))   # arco: meia-lua
