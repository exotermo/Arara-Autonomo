"""Quarto à noite (episódio 01): parede do fundo com janela e lua, parede lateral com tomada,
cama de solteiro, criado-mudo com abajur, tapete, meias no chão. Tudo procedural.

Sistema de coordenadas: x para a direita da câmera, y para o fundo, z para cima.
A cama fica ao longo de Y (cabeceira no fundo, pés para a câmera); a lateral
esquerda da cama fica a ~0,7 m da parede lateral, onde está a tomada.
"""
import math

from mathutils import Vector

from .base import bevel, caixa, empty, prim, solidificar, subsurf
from .materiais import bump_ruido, emissivo, mat_assoalho, mat_madeira, mat_tecido_xadrez, principled
from .luzes import luz, mundo
from . import objetos

FUNDO_Y = 1.25            # parede do fundo
LATERAL_X = -1.75         # parede da esquerda
CAMA_X0, CAMA_X1 = -1.0, -0.05
CAMA_Y0, CAMA_Y1 = -0.85, 1.15
COLCHAO_Z = 0.5           # topo do colchão
TOMADA = Vector((LATERAL_X + 0.001, 0.55, 0.30))


def materiais_quarto(M):
    M.update({
        "parede_noite": bump_ruido(principled("parede_noite", (0.42, 0.5, 0.78), 0.9), 18, 0.06),
        "parede_lateral": bump_ruido(principled("parede_lateral", (0.36, 0.44, 0.72), 0.9), 18, 0.06),
        "assoalho": mat_assoalho("assoalho_quarto", ((0.62, 0.34, 0.14), (0.5, 0.25, 0.09), (0.2, 0.1, 0.05))),
        "madeira_cama": mat_madeira("madeira_cama", (0.62, 0.32, 0.12), (0.36, 0.16, 0.05), 0.3, 10, coat=0.5),
        "colchao": bump_ruido(principled("colchao", (0.96, 0.95, 0.92), 0.7, sheen=0.4), 90, 0.1),
        "lencol": bump_ruido(principled("lencol", (0.75, 0.88, 1.0), 0.75, sheen=0.5), 120, 0.12),
        "fronha": bump_ruido(principled("fronha", (1.0, 0.92, 0.6), 0.75, sheen=0.5), 120, 0.1),
        "cobertor": mat_tecido_xadrez("cobertor", (0.95, 0.35, 0.25), (1.0, 0.78, 0.3), 5.0),
        "tapete": mat_tecido_xadrez("tapete", (0.2, 0.7, 0.6), (0.1, 0.5, 0.45), 9.0, rough=0.95),
        "ceu_noite": emissivo("ceu_noite", (0.05, 0.1, 0.32), 1.0),
        "lua": emissivo("lua", (1.0, 0.95, 0.75), 8.0),
        "estrela": emissivo("estrela", (1.0, 1.0, 0.9), 12.0),
        "cortina": bump_ruido(principled("cortina", (0.55, 0.2, 0.55), 0.85, sheen=0.5), 60, 0.15),
        "abajur_cupula": principled("abajur_cupula", (1.0, 0.75, 0.4), 0.7, emit=2.5, emit_cor=(1.0, 0.65, 0.3)),
        "abajur_base": principled("abajur_base", (0.1, 0.55, 0.5), 0.3, coat=0.6),
        "meia": mat_tecido_xadrez("meia_chao", (0.95, 0.85, 0.2), (0.3, 0.3, 0.8), 40.0),
        "livro_q1": principled("livro_q1", (0.85, 0.15, 0.25), 0.6),
        "livro_q2": principled("livro_q2", (0.15, 0.6, 0.85), 0.6),
        "rodape": principled("rodape", (0.92, 0.9, 0.85), 0.45),
        "planta_q": principled("planta_q", (0.12, 0.58, 0.25), 0.55),
        "vaso_q": principled("vaso_q", (0.88, 0.4, 0.25), 0.5),
    })
    objetos.materiais_objetos(M)
    return M


def quarto(M):
    materiais_quarto(M)
    prim("cube", "piso", M["assoalho"], (0, 0.5, -0.05), (4, 4, 0.05))
    # parede do fundo com vão de janela
    J_X0, J_X1, J_Z0, J_Z1 = -0.95, -0.1, 1.2, 2.05
    W = M["parede_noite"]
    caixa("parede_f_esq", W, -4, J_X0, FUNDO_Y, FUNDO_Y + 0.1, 0, 4)
    caixa("parede_f_dir", W, J_X1, 4, FUNDO_Y, FUNDO_Y + 0.1, 0, 4)
    caixa("parede_f_baixo", W, J_X0, J_X1, FUNDO_Y, FUNDO_Y + 0.1, 0, J_Z0)
    caixa("parede_f_cima", W, J_X0, J_X1, FUNDO_Y, FUNDO_Y + 0.1, J_Z1, 4)
    caixa("parede_lateral", M["parede_lateral"], LATERAL_X - 0.1, LATERAL_X, -3, FUNDO_Y + 0.1, 0, 4)
    caixa("rodape_f", M["rodape"], LATERAL_X, 4, FUNDO_Y - 0.02, FUNDO_Y, 0, 0.1, chanfro=0.006)
    caixa("rodape_l", M["rodape"], LATERAL_X, LATERAL_X + 0.02, -3, FUNDO_Y, 0, 0.1, chanfro=0.006)
    JX, JZ = (J_X0 + J_X1) / 2, (J_Z0 + J_Z1) / 2
    for nome, lx, lz, sx, sz in (("jm_e", J_X0, JZ, 0.035, 0.5), ("jm_d", J_X1, JZ, 0.035, 0.5),
                                 ("jm_c", JX, J_Z1, 0.48, 0.035), ("jm_b", JX, J_Z0, 0.48, 0.035),
                                 ("jm_v", JX, JZ, 0.012, 0.47), ("jm_h", JX, JZ + 0.08, 0.44, 0.012)):
        bevel(prim("cube", nome, M["rodape"], (lx, FUNDO_Y + 0.03, lz), (sx, 0.05, sz)), 0.006)
    ceu = prim("plane", "ceu_noite", M["ceu_noite"], (JX, FUNDO_Y + 1.2, 1.6), (2.5, 1, 1.6), rotation=(90, 0, 0))
    ceu.visible_shadow = False
    lua = prim("sphere", "lua", M["lua"], (JX + 0.22, FUNDO_Y + 1.0, 1.78), (0.11, 0.01, 0.11))
    lua.visible_shadow = False
    for i, (x, z) in enumerate(((-0.35, 1.3), (-0.2, 1.75), (0.05, 1.45), (0.3, 1.25), (-0.05, 1.9), (0.15, 1.65))):
        e = prim("ico", f"estrela_{i}", M["estrela"], (JX + x, FUNDO_Y + 1.05, z), (0.008,) * 3, subdivisions=1)
        e.visible_shadow = False
    for s, x in ((-1, J_X0 - 0.08), (1, J_X1 + 0.08)):
        for k in range(4):
            prim("cyl", f"cortina_{s}_{k}", M["cortina"], (x + s * k * 0.028, FUNDO_Y - 0.06, 1.45),
                 (0.032, 0.032, 0.68), vertices=16)
    # quadro sem texto acima da cama (forma abstrata)
    bevel(prim("cube", "quadro_moldura", M["madeira_cama"], (0.75, FUNDO_Y - 0.02, 1.55), (0.26, 0.02, 0.19)), 0.01)
    prim("cube", "quadro_tela", M["ceu_noite"], (0.75, FUNDO_Y - 0.042, 1.55), (0.22, 0.004, 0.15))
    prim("sphere", "quadro_lua", M["lua"], (0.82, FUNDO_Y - 0.05, 1.6), (0.05, 0.004, 0.05))
    objetos.tomada(M, TOMADA, normal=(1, 0, 0))

    # cama: estrutura, colchão, lençol, cabeceira (fundo) e peseira baixa (frente)
    caixa("cama_base", M["madeira_cama"], CAMA_X0, CAMA_X1, CAMA_Y0, CAMA_Y1, 0.12, 0.3, chanfro=0.015)
    for i, (x, y) in enumerate(((CAMA_X0 + 0.05, CAMA_Y0 + 0.05), (CAMA_X1 - 0.05, CAMA_Y0 + 0.05),
                                (CAMA_X0 + 0.05, CAMA_Y1 - 0.05), (CAMA_X1 - 0.05, CAMA_Y1 - 0.05))):
        prim("cyl", f"pe_cama_{i}", M["madeira_cama"], (x, y, 0.06), (0.03, 0.03, 0.06))
    caixa("cabeceira", M["madeira_cama"], CAMA_X0, CAMA_X1, CAMA_Y1 - 0.02, CAMA_Y1 + 0.05, 0.12, 0.95, chanfro=0.03)
    caixa("cabeceira_friso", M["abajur_base"], CAMA_X0 + 0.06, CAMA_X1 - 0.06, CAMA_Y1 - 0.035, CAMA_Y1 - 0.02,
          0.62, 0.86, chanfro=0.01)
    caixa("peseira", M["madeira_cama"], CAMA_X0, CAMA_X1, CAMA_Y0 - 0.02, CAMA_Y0 + 0.03, 0.12, 0.42, chanfro=0.02)
    caixa("colchao", M["colchao"], CAMA_X0 + 0.02, CAMA_X1 - 0.02, CAMA_Y0 + 0.04, CAMA_Y1 - 0.03, 0.3,
          COLCHAO_Z - 0.01, chanfro=0.05)
    caixa("lencol", M["lencol"], CAMA_X0 + 0.01, CAMA_X1 - 0.01, CAMA_Y0 + 0.05, CAMA_Y1 - 0.03, COLCHAO_Z - 0.06,
          COLCHAO_Z, chanfro=0.03)
    # tapete redondo e meias largadas
    prim("cyl", "tapete", M["tapete"], (-1.3, -0.15, 0.006), (0.42, 0.6, 0.006), vertices=64)
    for i, (x, y, r) in enumerate(((0.75, -0.95, 20), (0.92, -1.02, -35))):
        prim("sphere", f"meia_chao_{i}", M["meia"], (x, y, 0.02), (0.09, 0.035, 0.02), rotation=(0, 0, r))
    # criado-mudo encostado ao fundo, com abajur, livros e plantinha
    NX, NY = 0.32, 1.02
    caixa("criado", M["madeira_cama"], NX - 0.2, NX + 0.2, NY - 0.2, NY + 0.2, 0.0, 0.55, chanfro=0.015)
    caixa("criado_gaveta", M["madeira_cama"], NX - 0.17, NX + 0.17, NY - 0.215, NY - 0.2, 0.34, 0.5, chanfro=0.006)
    prim("sphere", "puxador", M["metal"], (NX, NY - 0.225, 0.42), (0.015, 0.012, 0.015))
    prim("cyl", "abajur_base", M["abajur_base"], (NX + 0.07, NY + 0.03, 0.62), (0.05, 0.05, 0.07))
    prim("cyl", "abajur_haste", M["metal"], (NX + 0.07, NY + 0.03, 0.74), (0.008, 0.008, 0.07), vertices=12)
    prim("cone", "abajur_cupula", M["abajur_cupula"], (NX + 0.07, NY + 0.03, 0.86), (1, 1, 1),
         radius1=0.12, radius2=0.07, depth=0.14, end_fill_type="NOTHING")
    for i, (dz, m) in enumerate(((0.0, "livro_q1"), (0.03, "livro_q2"))):
        bevel(prim("cube", f"livro_criado_{i}", M[m], (NX - 0.08, NY - 0.04, 0.565 + dz), (0.08, 0.06, 0.014),
                   rotation=(0, 0, 8 * i)), 0.003)
    luz("abajur_luz", "POINT", 35, (1.0, 0.62, 0.3), (NX + 0.07, NY + 0.03, 0.82), (NX, NY, 0), 0.06)
    # vaso no canto direito (profundidade)
    bevel(prim("cyl", "vaso_q", M["vaso_q"], (1.45, 0.95, 0.17), (0.14, 0.14, 0.17)), 0.02)
    for i in range(9):
        a = i / 9 * math.tau
        prim("sphere", f"folha_q_{i}", M["planta_q"], (1.45 + 0.1 * math.cos(a), 0.95 + 0.08 * math.sin(a),
                                                       0.55 + 0.12 * ((i * 5) % 3) / 2),
             (0.06, 0.06, 0.2), rotation=(25 * math.sin(a), 25 * math.cos(a), 0), segments=16, ring_count=10)


def travesseiro(M, centro, nome="travesseiro", escala=(0.3, 0.19, 0.06)):
    t = prim("sphere", nome, M["fronha"], centro, escala, segments=48, ring_count=24)
    return t


def cobertor_sobre(M, nome, x0, x1, y0, y1, z_topo, corpo=None, sobra=0.16):
    """Cobertor como grade deformada: cai pelas bordas da cama e sobe sobre o 'volume' do corpo.

    corpo: função (x, y) -> altura extra (ex.: pernas sob o cobertor)."""
    import bpy
    nx, ny = 60, 36
    verts, faces = [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            x = x0 - sobra + (x1 - x0 + 2 * sobra) * u
            y = y0 - sobra + (y1 - y0 + 2 * sobra) * v
            dx = max(x0 - x, 0, x - x1)
            dy = max(y0 - y, 0, y - y1)
            fora = max(dx, dy)
            z = z_topo - fora * 2.2 if fora > 0 else z_topo
            if corpo and fora == 0:
                z += corpo(x, y)
            # dobras suaves
            z += 0.008 * math.sin(x * 23 + y * 7) * math.sin(y * 17)
            verts.append((x, y, z))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new(nome)
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(nome, me)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(M["cobertor"])
    for p in o.data.polygons:
        p.use_smooth = True
    solidificar(o, 0.025, 1.0)
    subsurf(o, 1)
    return o


def luzes_noite():
    """Lua fria pela janela, abajur quente (no cenário) e recorte; mundo azul-escuro."""
    mundo((0.06, 0.09, 0.22), 0.6)
    luz("lua_janela", "AREA", 220, (0.55, 0.68, 1.0), (-0.5, 2.4, 2.4), (-0.6, 0.6, 0.5), 1.2)
    luz("preench_noite", "AREA", 90, (0.55, 0.6, 1.0), (1.2, -1.8, 2.0), (-0.6, 0.6, 0.6), 2.5)
    luz("chave_suave", "AREA", 140, (1.0, 0.82, 0.65), (0.2, -1.2, 2.2), (-0.6, 0.6, 0.55), 1.4)
    r = luz("recorte_noite", "SPOT", 220, (0.6, 0.7, 1.0), (-1.5, 1.1, 1.9), (-0.7, 0.5, 0.5), 0.1)
    r.data.spot_size = math.radians(55)
    r.data.spot_blend = 0.7
    return r
