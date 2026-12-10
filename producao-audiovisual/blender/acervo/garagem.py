"""Garagem: carro cartoon, bancada de ferramentas, estante com caixas, bicicleta, galão."""
import math

from estudio.base import bevel, caixa, peca, prim

from .materiais import garantir
from .registro import ativo


@ativo("carro", "garagem", "Carro compacto cartoon vermelho (frente para -Y): carroceria arredondada, cabine com "
       "vidros escuros, rodas, faróis acesos e para-choques.", (1.7, 3.4, 1.45),
       ancoras={"porta_e": (-0.85, 0.1, 0.75), "porta_d": (0.85, 0.1, 0.75), "capo": (0, -1.2, 0.85),
                "porta_malas": (0, 1.65, 0.9)}, params={"faroes": True})
def carro(M, faroes=True):
    garantir(M, "carro_pintura", "vidro_escuro", "pneu", "inox", "farol", "plastico_preto", "galao_vermelho",
             "eletro_branco")
    bevel(caixa("car_baixo", M["carro_pintura"], -0.82, 0.82, -1.65, 1.65, 0.25, 0.82), 0.12, 4)
    cab = caixa("car_cabine", M["carro_pintura"], -0.72, 0.72, -0.55, 1.05, 0.8, 1.42)
    bevel(cab, 0.14, 4)
    for nome, a in (("car_parabrisa", (-0.66, 0.66, -0.58, -0.555, 0.88, 1.34)),
                    ("car_vidro_tras", (-0.66, 0.66, 1.05, 1.075, 0.9, 1.34)),
                    ("car_vidro_e1", (-0.725, -0.72, -0.45, 0.25, 0.9, 1.33)),
                    ("car_vidro_e2", (-0.725, -0.72, 0.32, 0.95, 0.9, 1.33)),
                    ("car_vidro_d1", (0.72, 0.725, -0.45, 0.25, 0.9, 1.33)),
                    ("car_vidro_d2", (0.72, 0.725, 0.32, 0.95, 0.9, 1.33))):
        caixa(nome, M["vidro_escuro"], *a, chanfro=0.02)
    for i, (x, y) in enumerate(((-0.78, -1.05), (0.78, -1.05), (-0.78, 1.05), (0.78, 1.05))):
        peca("cyl", f"car_pneu_{i}", M["pneu"], (x, y, 0.3), (0.3, 0.3, 0.11), rotation=(0, 90, 0))
        peca("cyl", f"car_calota_{i}", M["inox"], (x + 0.1 * (1 if x > 0 else -1), y, 0.3), (0.17, 0.17, 0.02),
             rotation=(0, 90, 0))
    for s in (-1, 1):
        prim("sphere", f"car_farol_{s}", M["farol" if faroes else "eletro_branco"],
             (0.55 * s, -1.66, 0.62), (0.11, 0.04, 0.08))
        prim("sphere", f"car_lanterna_{s}", M["galao_vermelho"],
             (0.6 * s, 1.66, 0.66), (0.1, 0.03, 0.06))
        caixa(f"car_retrovisor_{s}", M["carro_pintura"], 0.74 * s - 0.06, 0.74 * s + 0.06, -0.5, -0.42, 0.95, 1.02,
              chanfro=0.02)
    for nome, y0, y1 in (("car_parachoque_f", -1.75, -1.62), ("car_parachoque_t", 1.62, 1.75)):
        caixa(nome, M["plastico_preto"], -0.8, 0.8, y0, y1, 0.28, 0.42, chanfro=0.05)
    caixa("car_placa", M["eletro_branco"], -0.2, 0.2, -1.76, -1.75, 0.3, 0.4)
    for s in (-1, 1):
        caixa(f"car_macaneta_{s}", M["inox"], 0.825 * s - 0.01, 0.825 * s + 0.01, 0.05, 0.17, 0.74, 0.77)


@ativo("bancada_ferramentas", "garagem", "Bancada de madeira com painel perfurado e ferramentas penduradas "
       "(martelo, chave, serrote).", (1.5, 0.6, 1.8), ancoras={"tampo": (0.3, 0, 0.9)})
def bancada_ferramentas(M):
    garantir(M, "madeira_clara", "ferro_pintado", "papelao", "inox", "ferramenta_cabo", "galao_vermelho")
    bevel(caixa("banc_tampo", M["madeira_clara"], -0.75, 0.75, -0.3, 0.3, 0.86, 0.9), 0.006)
    for i, (x, y) in enumerate(((-0.7, -0.25), (0.7, -0.25), (-0.7, 0.25), (0.7, 0.25))):
        caixa(f"banc_pe_{i}", M["ferro_pintado"], x - 0.025, x + 0.025, y - 0.025, y + 0.025, 0.0, 0.86)
    caixa("banc_prateleira", M["madeira_clara"], -0.7, 0.7, -0.25, 0.25, 0.25, 0.28)
    caixa("banc_painel", M["papelao"], -0.75, 0.75, 0.28, 0.3, 0.9, 1.8)
    for k in range(10):
        for j in range(6):
            peca("cyl", f"banc_furo_{k}_{j}", M["ferro_pintado"], (-0.68 + 0.15 * k, 0.279, 1.0 + 0.14 * j),
                 (0.006, 0.006, 0.002), rotation=(90, 0, 0), vertices=8)
    # martelo
    caixa("banc_martelo_cabo", M["ferramenta_cabo"], -0.52, -0.5, 0.25, 0.27, 1.1, 1.38)
    caixa("banc_martelo_cabeca", M["inox"], -0.58, -0.44, 0.24, 0.27, 1.38, 1.42)
    # chave inglesa
    caixa("banc_chave", M["inox"], -0.2, -0.18, 0.25, 0.27, 1.15, 1.45)
    peca("torus", "banc_chave_boca", M["inox"], (-0.19, 0.26, 1.48), (1, 1, 1), rotation=(90, 0, 0),
         major_radius=0.03, minor_radius=0.01)
    # serrote
    caixa("banc_serrote", M["inox"], 0.15, 0.45, 0.265, 0.27, 1.25, 1.38)
    caixa("banc_serrote_cabo", M["ferramenta_cabo"], 0.45, 0.53, 0.25, 0.27, 1.28, 1.4, chanfro=0.01)
    bevel(caixa("banc_caixa", M["galao_vermelho"], 0.2, 0.55, -0.15, 0.1,
                0.9, 1.05), 0.01)


@ativo("estante_caixas", "garagem", "Estante de metal com 4 prateleiras e caixas de papelão.", (1.0, 0.45, 1.9),
       ancoras={"prateleira_1": (0, 0, 0.5)})
def estante_caixas(M):
    garantir(M, "ferro_pintado", "papelao", "portao")
    for i, (x, y) in enumerate(((-0.48, -0.2), (0.48, -0.2), (-0.48, 0.2), (0.48, 0.2))):
        caixa(f"est_coluna_{i}", M["ferro_pintado"], x - 0.02, x + 0.02, y - 0.02, y + 0.02, 0.0, 1.9)
    for k, z in enumerate((0.1, 0.55, 1.0, 1.45, 1.88)):
        caixa(f"est_prat_{k}", M["portao"], -0.5, 0.5, -0.22, 0.22, z, z + 0.02)
    for k, (z, cxs) in enumerate(((0.12, ((-0.4, -0.05, 0.3), (0.0, 0.4, 0.25))), (0.57, ((-0.42, 0.1, 0.35),)),
                                  (1.02, ((-0.35, -0.02, 0.2), (0.05, 0.4, 0.3))), (1.47, ((-0.2, 0.3, 0.28),)))):
        for j, (x0, x1, h) in enumerate(cxs):
            bevel(caixa(f"est_caixa_{k}_{j}", M["papelao"], x0, x1, -0.18, 0.18, z, z + h), 0.006)


@ativo("bicicleta", "garagem", "Bicicleta azul de quadro clássico (de lado: eixo das rodas em X).", (0.1, 1.7, 1.0),
       ancoras={"selim": (0, 0.25, 0.92), "guidao": (0, -0.5, 1.0)})
def bicicleta(M):
    garantir(M, "pneu", "inox", "plastico_preto", "abajur_base")
    for i, y in enumerate((-0.55, 0.55)):
        peca("torus", f"bic_roda_{i}", M["pneu"], (0, y, 0.34), (1, 1, 1), rotation=(0, 90, 0),
             major_radius=0.32, minor_radius=0.022)
        peca("cyl", f"bic_cubo_{i}", M["inox"], (0, y, 0.34), (0.025, 0.025, 0.04), rotation=(0, 90, 0))
        for k in range(8):
            a = k / 8 * math.pi
            peca("cyl", f"bic_raio_{i}_{k}", M["inox"], (0, y, 0.34), (0.002, 0.002, 0.31),
                 rotation=(math.degrees(a), 0, 0), vertices=6)

    def tubo(nome, a, b, r=0.02):
        ax, ay, az = a
        bx, by, bz = b
        comp = math.dist(a, b)
        ang = math.degrees(math.atan2(by - ay, bz - az))
        peca("cyl", nome, M["abajur_base"], (0, (ay + by) / 2, (az + bz) / 2), (r, r, comp / 2),
             rotation=(-ang, 0, 0), vertices=12)
    pedivela, selim, guidao_b = (0, 0.0, 0.34), (0, 0.25, 0.85), (0, -0.42, 0.85)
    tubo("bic_tubo_selim", pedivela, selim)
    tubo("bic_tubo_baixo", pedivela, guidao_b)
    tubo("bic_tubo_cima", (0, 0.22, 0.8), (0, -0.4, 0.82))
    tubo("bic_garfo", guidao_b, (0, -0.55, 0.34), 0.016)
    tubo("bic_traseiro_b", pedivela, (0, 0.55, 0.34), 0.014)
    tubo("bic_traseiro_c", (0, 0.24, 0.8), (0, 0.55, 0.34), 0.014)
    caixa("bic_selim", M["plastico_preto"], -0.06, 0.06, 0.15, 0.36, 0.9, 0.94, chanfro=0.015)
    peca("cyl", "bic_guidao", M["inox"], (0, -0.47, 1.0), (0.012, 0.012, 0.25), rotation=(0, 90, 0))
    tubo("bic_mesa", guidao_b, (0, -0.47, 1.0), 0.014)
    for s in (-1, 1):
        peca("cyl", f"bic_manopla_{s}", M["plastico_preto"], (0.22 * s, -0.47, 1.0), (0.018, 0.018, 0.05),
             rotation=(0, 90, 0))
    peca("cyl", "bic_coroa", M["inox"], (0.03, 0.0, 0.34), (0.09, 0.09, 0.006), rotation=(0, 90, 0))


@ativo("galao", "garagem", "Galão de combustível vermelho (20 L) com alça.", (0.18, 0.35, 0.45),
       ancoras={"alca": (0, 0, 0.45)})
def galao(M):
    garantir(M, "galao_vermelho", "plastico_preto")
    bevel(caixa("galao_corpo", M["galao_vermelho"], -0.09, 0.09, -0.17, 0.17, 0.0, 0.4), 0.03)
    caixa("galao_alca", M["galao_vermelho"], -0.02, 0.02, -0.1, 0.06, 0.4, 0.45, chanfro=0.01)
    prim("cyl", "galao_bico", M["plastico_preto"], (0, 0.13, 0.43), (0.025, 0.025, 0.03))
