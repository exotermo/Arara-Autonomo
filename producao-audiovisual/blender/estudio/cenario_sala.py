"""Sala diurna da v3 (parede com janela, lambri, prateleira, plantas, mesa) — v3/cena.py, linhas 345–467."""
import math

from .base import bevel, prim
from .materiais import bump_ruido, mat_assoalho, mat_ceu, mat_madeira, principled

MESA_Z = 0.76
MESA_X, MESA_Y = 0.66, 0.38
PAREDE_Y = 1.6


def materiais_sala(M):
    M.update({
        "parede": bump_ruido(principled("parede", (1.0, 0.72, 0.35), 0.9), 18, 0.08),
        "lambri": principled("lambri", (0.0, 0.38, 0.42), 0.55, coat=0.15),
        "assoalho": mat_assoalho(),
        "mesa": mat_madeira("mesa", (0.55, 0.2, 0.07), (0.3, 0.09, 0.03), 0.25, 9, coat=0.6),
        "mesa_perna": mat_madeira("mesa_perna", (0.45, 0.16, 0.05), (0.26, 0.08, 0.025), 0.4, 14, 0.2),
        "ceu": mat_ceu(),
        "morro": principled("morro", (0.25, 0.7, 0.22), 0.9),
        "vaso": principled("vaso", (0.88, 0.4, 0.25), 0.5),
        "planta": principled("planta", (0.12, 0.58, 0.25), 0.55),
        "livro_a": principled("livro_a", (0.85, 0.15, 0.25), 0.6),
        "livro_b": principled("livro_b", (0.15, 0.35, 0.85), 0.6),
        "livro_c": principled("livro_c", (0.98, 0.75, 0.1), 0.6),
        "quadro": principled("quadro", (0.2, 0.75, 0.75), 0.6),
        "sol_quadro": principled("sol_quadro", (1.0, 0.6, 0.1), 0.6),
    })
    return M


def sala(M, mesa=True):
    materiais_sala(M)
    prim("cube", "assoalho", M["assoalho"], (0, 0.5, -0.05), (5, 5, 0.05))
    JAN_X0, JAN_X1, JAN_Z0, JAN_Z1 = -1.25, -0.45, 1.05, 2.05

    def bloco(nome, x0, x1, z0, z1, mat=M["parede"], y=PAREDE_Y, esp=0.1):
        return prim("cube", nome, mat, ((x0 + x1) / 2, y + esp / 2, (z0 + z1) / 2),
                    ((x1 - x0) / 2, esp / 2, (z1 - z0) / 2))
    bloco("parede_esq", -4, JAN_X0, 0, 4)
    bloco("parede_dir", JAN_X1, 4, 0, 4)
    bloco("parede_baixo", JAN_X0, JAN_X1, 0, JAN_Z0)
    bloco("parede_cima", JAN_X0, JAN_X1, JAN_Z1, 4)
    prim("cube", "lambri", M["lambri"], (0, PAREDE_Y - 0.012, 0.47), (4, 0.012, 0.47))
    for i in range(-20, 21):
        prim("cube", f"regua_{i}", M["lambri"], (i * 0.16, PAREDE_Y - 0.026, 0.47), (0.006, 0.004, 0.45))
    bevel(prim("cube", "roda_meio", M["branco_tinta"], (0, PAREDE_Y - 0.03, 0.95), (4, 0.03, 0.02)), 0.008)
    bevel(prim("cube", "rodape", M["branco_tinta"], (0, PAREDE_Y - 0.025, 0.06), (4, 0.025, 0.06)), 0.008)
    JX, JZ = (JAN_X0 + JAN_X1) / 2, (JAN_Z0 + JAN_Z1) / 2
    for nome, lx, lz, sx, sz in (("mold_e", JAN_X0, JZ, 0.04, 0.54), ("mold_d", JAN_X1, JZ, 0.04, 0.54),
                                 ("mold_c", JX, JAN_Z1, 0.44, 0.04), ("mold_b", JX, JAN_Z0, 0.44, 0.04),
                                 ("cruz_v", JX, JZ, 0.015, 0.5), ("cruz_h", JX, JZ + 0.1, 0.4, 0.015)):
        bevel(prim("cube", nome, M["branco_tinta"], (lx, PAREDE_Y + 0.02, lz), (sx, 0.06, sz)), 0.008)
    bevel(prim("cube", "peitoril", M["branco_tinta"], (JX, PAREDE_Y - 0.03, JAN_Z0 - 0.03), (0.5, 0.07, 0.025)), 0.01)
    ceu = prim("plane", "ceu", M["ceu"], (JX, PAREDE_Y + 1.5, 1.6), (3, 1, 2), rotation=(90, 0, 0))
    ceu.visible_shadow = False
    for i, (x, z, r) in enumerate(((-1.4, 0.6, 1.0), (-0.3, 0.5, 0.9), (0.6, 0.55, 1.2))):
        mr = prim("sphere", f"morro_{i}", M["morro"], (x + JX, PAREDE_Y + 1.3, z), (r, 0.1, r * 0.55))
        mr.visible_shadow = False
    for i in range(5):
        prim("cyl", f"cortina_{i}", M["livro_c"], (JAN_X1 + 0.05 + i * 0.025, PAREDE_Y - 0.06, 1.5),
             (0.03, 0.03, 0.62), vertices=16)
    bevel(prim("cube", "moldura_quadro", M["branco_tinta"], (0.75, PAREDE_Y - 0.02, 1.62), (0.3, 0.02, 0.22)), 0.01)
    prim("cube", "tela_quadro", M["quadro"], (0.75, PAREDE_Y - 0.042, 1.62), (0.26, 0.004, 0.18))
    prim("cyl", "sol_do_quadro", M["sol_quadro"], (0.85, PAREDE_Y - 0.05, 1.68), (0.06, 0.06, 0.004),
         rotation=(90, 0, 0))
    prim("sphere", "morro_do_quadro", M["morro"], (0.68, PAREDE_Y - 0.048, 1.46), (0.2, 0.006, 0.09))
    bevel(prim("cube", "prateleira", M["mesa_perna"], (0.95, PAREDE_Y - 0.12, 1.2), (0.38, 0.12, 0.018)), 0.006)
    for i, (dx, h, mat) in enumerate(((0.0, 0.11, "livro_a"), (0.045, 0.13, "livro_b"), (0.09, 0.1, "livro_c"),
                                       (0.13, 0.12, "livro_a"))):
        bevel(prim("cube", f"livro_{i}", M[mat], (0.62 + dx, PAREDE_Y - 0.13, 1.22 + h), (0.02, 0.08, h)), 0.004)
    prim("cone", "vaso", M["vaso"], (1.12, PAREDE_Y - 0.12, 1.28), (1, 1, 1), radius1=0.05, radius2=0.07, depth=0.12)
    for i in range(7):
        a = i / 7 * math.tau
        prim("sphere", f"folha_{i}", M["planta"], (1.12 + 0.05 * math.cos(a), PAREDE_Y - 0.12 + 0.04 * math.sin(a),
                                                   1.4 + 0.03 * (i % 2)), (0.025, 0.025, 0.08),
             rotation=(30 * math.sin(a), 30 * math.cos(a), 0), segments=16, ring_count=8)
    bevel(prim("cyl", "vaso_chao", M["vaso"], (-1.15, 1.2, 0.18), (0.16, 0.16, 0.18)), 0.02)
    for i in range(11):
        a = i / 11 * math.tau
        prim("sphere", f"folhagem_{i}", M["planta"], (-1.15 + 0.12 * math.cos(a), 1.2 + 0.1 * math.sin(a),
                                                       0.62 + 0.18 * ((i * 7) % 3) / 2),
             (0.07, 0.07, 0.24), rotation=(25 * math.sin(a), 25 * math.cos(a), 0), segments=16, ring_count=10)
    if mesa:
        mesa_v3(M)


def mesa_v3(M, z=MESA_Z, mx=MESA_X, my=MESA_Y):
    bevel(prim("cube", "tampo", M["mesa"], (0, 0, z - 0.025), (mx, my, 0.025)), 0.012, 4)
    bevel(prim("cube", "saia_f", M["mesa_perna"], (0, -my + 0.05, z - 0.085), (mx - 0.06, 0.012, 0.035)), 0.005)
    bevel(prim("cube", "saia_t", M["mesa_perna"], (0, my - 0.05, z - 0.085), (mx - 0.06, 0.012, 0.035)), 0.005)
    for i, (x, y) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        px, py = x * (mx - 0.07), y * (my - 0.07)
        prim("cone", f"perna_mesa_{i}", M["mesa_perna"], (px, py, (z - 0.05) / 2), (1, 1, 1),
             radius1=0.022, radius2=0.034, depth=z - 0.05)
        prim("sphere", f"no_perna_{i}", M["mesa_perna"], (px, py, z - 0.16), (0.04, 0.04, 0.03))
    prim("cyl", "vasinho", M["branco_tinta"], (-0.52, 0.27, z + 0.045), (0.045, 0.045, 0.045))
    for i in range(6):
        a = i / 6 * math.tau
        prim("sphere", f"suculenta_{i}", M["planta"], (-0.52 + 0.022 * math.cos(a), 0.27 + 0.022 * math.sin(a), z + 0.1),
             (0.018, 0.018, 0.035), rotation=(35 * math.sin(a), -35 * math.cos(a), 0), segments=12, ring_count=8)
