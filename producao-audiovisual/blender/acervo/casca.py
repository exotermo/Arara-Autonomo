"""Casca genérica de cômodo: piso, parede do fundo (com janela ou portão), parede esquerda,
faixa de azulejo opcional, rodapé e céu atrás da janela. Origem = origem do mundo; a câmera
fica do lado -Y, a parede do fundo em y = fundo_y e a lateral em x = esq_x."""
from estudio.base import bevel, caixa, prim

from .materiais import garantir


def casca(M, piso, parede, fundo_y=1.5, esq_x=-2.0, dir_x=3.0, altura=4.0, janela=None, ceu="ceu",
          rodape="branco_tinta", faixa=None, faixa_z=1.45, abertura=None, lateral=True, prefixo="c"):
    """janela/abertura = (x0, x1, z0, z1) na parede do fundo; abertura não leva caixilho (portão, passagem).
    faixa = material de azulejo até faixa_z (ou até o teto se faixa_z >= altura)."""
    garantir(M, piso, parede, *([rodape] if rodape else []))
    if faixa:
        garantir(M, faixa)
    esp = 0.1
    prim("plane", f"{prefixo}_piso", M[piso], (0.5 * (esq_x + dir_x), fundo_y - 3.0, 0), ((dir_x - esq_x) / 2 + 2, 5.0, 1))
    furo = janela or abertura

    def bloco(nome, x0, x1, z0, z1, mat=None):
        if x1 - x0 > 1e-3 and z1 - z0 > 1e-3:
            caixa(f"{prefixo}_{nome}", mat or M[parede], x0, x1, fundo_y, fundo_y + esp, z0, z1)
    if furo:
        x0, x1, z0, z1 = furo
        bloco("parede_fundo_e", esq_x, x0, 0, altura)
        bloco("parede_fundo_d", x1, dir_x, 0, altura)
        bloco("parede_fundo_b", x0, x1, 0, z0)
        bloco("parede_fundo_c", x0, x1, z1, altura)
    else:
        bloco("parede_fundo", esq_x, dir_x, 0, altura)
    if lateral:
        caixa(f"{prefixo}_parede_esq", M[parede], esq_x - esp, esq_x, fundo_y - 6.0, fundo_y + esp, 0, altura)
    # faixa de azulejo (na frente da parede), recortada na janela
    if faixa:
        zf = min(faixa_z, altura)
        e = 0.008
        if furo and furo[2] < zf:
            x0, x1, z0, z1 = furo
            caixa(f"{prefixo}_azul_fe", M[faixa], esq_x, x0, fundo_y - e, fundo_y, 0, zf)
            caixa(f"{prefixo}_azul_fd", M[faixa], x1, dir_x, fundo_y - e, fundo_y, 0, zf)
            caixa(f"{prefixo}_azul_fb", M[faixa], x0, x1, fundo_y - e, fundo_y, 0, z0)
            if zf > z1:
                caixa(f"{prefixo}_azul_fc", M[faixa], x0, x1, fundo_y - e, fundo_y, z1, zf)
        else:
            caixa(f"{prefixo}_azul_f", M[faixa], esq_x, dir_x, fundo_y - e, fundo_y, 0, zf)
        if lateral:
            caixa(f"{prefixo}_azul_l", M[faixa], esq_x, esq_x + e, fundo_y - 6.0, fundo_y, 0, zf)
    if rodape and not faixa:
        bevel(caixa(f"{prefixo}_rodape_f", M[rodape], esq_x, dir_x, fundo_y - 0.02, fundo_y, 0, 0.1), 0.006)
        if lateral:
            bevel(caixa(f"{prefixo}_rodape_l", M[rodape], esq_x, esq_x + 0.02, fundo_y - 6.0, fundo_y, 0, 0.1), 0.006)
    if janela:
        x0, x1, z0, z1 = janela
        jx, jz = (x0 + x1) / 2, (z0 + z1) / 2
        for nome, cx, cz, sx, sz in (("mold_e", x0, jz, 0.035, (z1 - z0) / 2 + 0.035),
                                     ("mold_d", x1, jz, 0.035, (z1 - z0) / 2 + 0.035),
                                     ("mold_c", jx, z1, (x1 - x0) / 2 + 0.035, 0.035),
                                     ("mold_b", jx, z0, (x1 - x0) / 2 + 0.035, 0.035),
                                     ("cruz_v", jx, jz, 0.013, (z1 - z0) / 2)):
            bevel(prim("cube", f"{prefixo}_{nome}", M[rodape], (cx, fundo_y + 0.03, cz), (sx, 0.055, sz)), 0.006)
        bevel(prim("cube", f"{prefixo}_peitoril", M[rodape], (jx, fundo_y - 0.03, z0 - 0.025),
                   ((x1 - x0) / 2 + 0.06, 0.065, 0.022)), 0.008)
    if furo and ceu:
        garantir(M, ceu)
        x0, x1, z0, z1 = furo
        c = prim("plane", f"{prefixo}_ceu", M[ceu], ((x0 + x1) / 2, fundo_y + 1.4, (z0 + z1) / 2 + 0.3),
                 (max(2.5, x1 - x0 + 1.5), 1, 2.2), rotation=(90, 0, 0))
        c.visible_shadow = False
    return {"parede_fundo": (0, fundo_y, 0), "parede_esq": (esq_x, 0, 0)}
