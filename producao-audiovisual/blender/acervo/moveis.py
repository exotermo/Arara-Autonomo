"""Móveis: cama de solteiro, criado-mudo, mesa (v3)."""
from estudio.base import bevel, caixa, prim

from .materiais import garantir
from .registro import ativo


@ativo("cama_solteiro", "moveis", "Cama de solteiro de madeira com colchão, lençol, cabeceira com friso e peseira baixa.",
       (0.95, 2.07, 0.95), ancoras={"colchao": (0, 0, 0.5), "travesseiro": (0, 0.78, 0.555), "borda_esq": (-0.475, 0, 0.5),
                                    "borda_dir": (0.475, 0, 0.5)},
       params={"largura": 0.95, "comprimento": 2.0, "colchao_z": 0.5, "cabeceira_z": 0.95})
def cama_solteiro(M, largura=0.95, comprimento=2.0, colchao_z=0.5, cabeceira_z=0.95):
    garantir(M, "madeira_cama", "abajur_base", "colchao", "lencol")
    x0, x1, y0, y1, cz = -largura / 2, largura / 2, -comprimento / 2, comprimento / 2, colchao_z
    caixa("cama_base", M["madeira_cama"], x0, x1, y0, y1, 0.12, 0.3, chanfro=0.015)
    for i, (x, y) in enumerate(((x0 + 0.05, y0 + 0.05), (x1 - 0.05, y0 + 0.05), (x0 + 0.05, y1 - 0.05), (x1 - 0.05, y1 - 0.05))):
        prim("cyl", f"pe_cama_{i}", M["madeira_cama"], (x, y, 0.06), (0.03, 0.03, 0.06))
    caixa("cabeceira", M["madeira_cama"], x0, x1, y1 - 0.02, y1 + 0.05, 0.12, cabeceira_z, chanfro=0.03)
    caixa("cabeceira_friso", M["abajur_base"], x0 + 0.06, x1 - 0.06, y1 - 0.035, y1 - 0.02,
          cabeceira_z - 0.33, cabeceira_z - 0.09, chanfro=0.01)
    caixa("peseira", M["madeira_cama"], x0, x1, y0 - 0.02, y0 + 0.03, 0.12, 0.42, chanfro=0.02)
    caixa("colchao", M["colchao"], x0 + 0.02, x1 - 0.02, y0 + 0.04, y1 - 0.03, 0.3, cz - 0.01, chanfro=0.05)
    caixa("lencol", M["lencol"], x0 + 0.01, x1 - 0.01, y0 + 0.05, y1 - 0.03, cz - 0.06, cz, chanfro=0.03)
    return {"colchao": (0, 0, cz), "travesseiro": (0, y1 - 0.22, cz + 0.055), "borda_esq": (x0, 0, cz),
            "borda_dir": (x1, 0, cz)}


@ativo("criado_mudo", "moveis", "Criado-mudo de madeira com uma gaveta e puxador metálico.",
       (0.4, 0.43, 0.55), ancoras={"tampo": (0, 0, 0.55)}, params={"largura": 0.4, "prof": 0.4, "altura": 0.55})
def criado_mudo(M, largura=0.4, prof=0.4, altura=0.55):
    garantir(M, "madeira_cama", "metal")
    hw, hp = largura / 2, prof / 2
    caixa("criado", M["madeira_cama"], -hw, hw, -hp, hp, 0.0, altura, chanfro=0.015)
    caixa("criado_gaveta", M["madeira_cama"], -hw + 0.03, hw - 0.03, -hp - 0.015, -hp, altura - 0.21, altura - 0.05,
          chanfro=0.006)
    prim("sphere", "puxador", M["metal"], (0, -hp - 0.025, altura - 0.13), (0.015, 0.012, 0.015))
    return {"tampo": (0, 0, altura)}


@ativo("mesa", "moveis", "Mesa de madeira da v3 (tampo 1,32 x 0,76 m), pernas torneadas.",
       (1.32, 0.76, 0.76), ancoras={"tampo": (0, 0, 0.76)}, params={"altura": 0.76, "mx": 0.66, "my": 0.38})
def mesa(M, altura=0.76, mx=0.66, my=0.38):
    garantir(M, "mesa", "mesa_perna")
    z = altura
    bevel(prim("cube", "tampo", M["mesa"], (0, 0, z - 0.025), (mx, my, 0.025)), 0.012, 4)
    bevel(prim("cube", "saia_f", M["mesa_perna"], (0, -my + 0.05, z - 0.085), (mx - 0.06, 0.012, 0.035)), 0.005)
    bevel(prim("cube", "saia_t", M["mesa_perna"], (0, my - 0.05, z - 0.085), (mx - 0.06, 0.012, 0.035)), 0.005)
    for i, (x, y) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        px, py = x * (mx - 0.07), y * (my - 0.07)
        prim("cone", f"perna_mesa_{i}", M["mesa_perna"], (px, py, (z - 0.05) / 2), (1, 1, 1),
             radius1=0.022, radius2=0.034, depth=z - 0.05)
        prim("sphere", f"no_perna_{i}", M["mesa_perna"], (px, py, z - 0.16), (0.04, 0.04, 0.03))
    return {"tampo": (0, 0, z)}
