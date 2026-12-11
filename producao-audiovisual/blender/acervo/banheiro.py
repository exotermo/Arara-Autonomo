"""Banheiro: gabinete com pia, espelho, vaso sanitário, box com chuveiro, toalha no toalheiro, copo com escovas."""
from estudio.base import apaga, bevel, caixa, peca, prim

from .materiais import garantir
from .registro import ativo


@ativo("gabinete_pia", "banheiro", "Gabinete branco com cuba de porcelana sobreposta e torneira de inox.",
       (0.8, 0.48, 0.95), ancoras={"bancada": (0.25, -0.05, 0.85), "cuba": (0, 0, 0.85), "torneira": (0, 0.15, 0.97)})
def gabinete_pia(M):
    garantir(M, "eletro_branco", "porcelana", "inox", "bancada_pedra")
    caixa("gab_corpo", M["eletro_branco"], -0.4, 0.4, -0.22, 0.24, 0.1, 0.82, chanfro=0.01)
    for i, s in enumerate((-1, 1)):
        caixa(f"gab_porta_{i}", M["eletro_branco"], (0.005 if s > 0 else -0.385), (0.385 if s > 0 else -0.005),
              -0.24, -0.22, 0.13, 0.79, chanfro=0.005)
        caixa(f"gab_puxa_{i}", M["inox"], 0.03 * s - 0.006, 0.03 * s + 0.006, -0.26, -0.24, 0.6, 0.75, chanfro=0.003)
    caixa("gab_tampo", M["bancada_pedra"], -0.41, 0.41, -0.24, 0.25, 0.82, 0.85)
    cuba = prim("sphere", "gab_cuba", M["porcelana"], (0, -0.02, 0.95), (0.2, 0.15, 0.1),
                pre=apaga(lambda c: c.z > 0.0))           # meia esfera aberta, apoiada no tampo
    cuba.modifiers.new("esp", "SOLIDIFY").thickness = 0.012
    prim("cyl", "gab_torneira", M["inox"], (0, 0.15, 0.91), (0.015, 0.015, 0.06))
    peca("cyl", "gab_bico", M["inox"], (0, 0.1, 0.965), (0.011, 0.011, 0.05), rotation=(90, 0, 0))
    prim("cyl", "gab_registro", M["inox"], (0, 0.16, 0.985), (0.02, 0.02, 0.008))


@ativo("espelho", "banheiro", "Espelho retangular com moldura de madeira (pendurar: pos z≈1,1, encostado à parede).",
       (0.6, 0.04, 0.8), ancoras={"centro": (0, -0.02, 0.4)})
def espelho(M):
    garantir(M, "madeira_clara", "espelho")
    bevel(caixa("esp_moldura", M["madeira_clara"], -0.3, 0.3, -0.02, 0.02, 0.0, 0.8), 0.008)
    caixa("esp_vidro", M["espelho"], -0.26, 0.26, -0.025, -0.02, 0.04, 0.76)


@ativo("vaso_sanitario", "banheiro", "Vaso sanitário branco com caixa acoplada e tampa. Frente para -Y.",
       (0.4, 0.68, 0.8), ancoras={"assento": (0, -0.12, 0.42)})
def vaso_sanitario(M):
    garantir(M, "porcelana", "eletro_branco", "inox")
    prim("cyl", "vs_pe", M["porcelana"], (0, -0.08, 0.18), (0.13, 0.17, 0.18))
    prim("sphere", "vs_bacia", M["porcelana"], (0, -0.12, 0.37), (0.19, 0.25, 0.07),
         pre=lambda o: [setattr(v.co, "z", max(v.co.z, -0.6)) for v in o.data.vertices])
    prim("cyl", "vs_assento", M["eletro_branco"], (0, -0.12, 0.43), (0.19, 0.25, 0.015))
    bevel(caixa("vs_caixa", M["porcelana"], -0.19, 0.19, 0.16, 0.34, 0.42, 0.8), 0.02)
    caixa("vs_tampa_caixa", M["porcelana"], -0.2, 0.2, 0.15, 0.35, 0.8, 0.83, chanfro=0.01)
    prim("cyl", "vs_botao", M["inox"], (0, 0.25, 0.835), (0.025, 0.025, 0.006))


@ativo("box_chuveiro", "banheiro", "Box de vidro com chuveiro de inox e piso rebaixado (0,9 x 0,9 m).",
       (0.9, 0.9, 2.1), ancoras={"piso": (0, 0, 0.03), "chuveiro": (0, 0.3, 1.95)})
def box_chuveiro(M):
    garantir(M, "porcelana", "inox", "vidro_copo")
    caixa("box_piso", M["porcelana"], -0.45, 0.45, -0.45, 0.45, 0.0, 0.03)
    caixa("box_vidro_f", M["vidro_copo"], -0.45, 0.45, -0.45, -0.44, 0.03, 2.0)
    caixa("box_perfil_f", M["inox"], -0.45, 0.45, -0.455, -0.435, 1.98, 2.0)
    caixa("box_vidro_d", M["vidro_copo"], 0.44, 0.45, -0.45, 0.45, 0.03, 2.0)
    prim("cyl", "box_cano", M["inox"], (0, 0.43, 1.6), (0.012, 0.012, 0.4))
    peca("cyl", "box_braco", M["inox"], (0, 0.36, 1.98), (0.012, 0.012, 0.08), rotation=(90, 0, 0))
    prim("cyl", "box_ducha", M["inox"], (0, 0.28, 1.95), (0.1, 0.1, 0.012))
    peca("cyl", "box_registro", M["inox"], (0, 0.44, 1.15), (0.035, 0.035, 0.012), rotation=(90, 0, 0))


@ativo("toalha", "banheiro", "Toalha rosa pendurada num toalheiro de inox (pendurar: pos z≈1,2).", (0.55, 0.08, 0.6),
       ancoras={"barra": (0, 0, 0.6)})
def toalha(M):
    garantir(M, "toalha", "inox")
    peca("cyl", "toa_barra", M["inox"], (0, 0, 0.6), (0.01, 0.01, 0.3), rotation=(0, 90, 0))
    for s in (-1, 1):
        peca("cyl", f"toa_suporte_{s}", M["inox"], (0.29 * s, 0.03, 0.6), (0.01, 0.01, 0.03), rotation=(90, 0, 0))
    bevel(caixa("toa_frente", M["toalha"], -0.22, 0.22, -0.025, -0.01, 0.12, 0.61), 0.01)
    bevel(caixa("toa_tras", M["toalha"], -0.22, 0.22, 0.01, 0.025, 0.3, 0.61), 0.01)


@ativo("escova_dentes", "banheiro", "Copo com duas escovas de dente (cabos coloridos).", (0.07, 0.07, 0.19))
def escova_dentes(M):
    garantir(M, "porcelana", "galao_vermelho", "abajur_base", "eletro_branco")
    prim("cyl", "esc_copo", M["porcelana"], (0, 0, 0.05), (0.032, 0.032, 0.05))
    for i, (mat, ang) in enumerate((("galao_vermelho", 12), ("abajur_base", -14))):
        peca("cyl", f"esc_cabo_{i}", M[mat], (0.012 * (1 if i else -1), 0, 0.12), (0.005, 0.005, 0.07),
             rotation=(0, ang, 0), vertices=10)
        caixa(f"esc_cerdas_{i}", M["eletro_branco"], 0.02 * (1 if i else -1) - 0.006, 0.02 * (1 if i else -1) + 0.006,
              -0.004, 0.008, 0.17, 0.19)
