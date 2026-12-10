"""Cômodos (casca do cenário: piso, paredes, janela, céu, rodapé). Origem = origem do mundo."""
from .registro import ativo


@ativo("quarto_noite", "comodo", "Quarto à noite: piso de tacos, parede do fundo (y=1,25) com janela, céu, lua e "
       "estrelas, cortinas roxas, parede lateral esquerda (x=-1,75) com tomada a 0,30 m, rodapés. Sem móveis.",
       (8.0, 4.0, 4.0), ancoras={"tomada": (-1.749, 0.55, 0.30), "parede_fundo": (0, 1.25, 0), "parede_esq": (-1.75, 0, 0)})
def quarto_noite(M):
    from estudio import cenario_quarto as Q
    Q.materiais_quarto(M)
    Q.casca_quarto(M)


@ativo("sala_dia", "comodo", "Sala diurna da v3: parede laranja (y=1,6) com lambri, janela com morros, prateleira com "
       "livros e vasinho, quadro, vaso de chão. Sem mesa (use o ativo 'mesa').", (10.0, 5.0, 4.0),
       ancoras={"parede_fundo": (0, 1.6, 0)})
def sala_dia(M):
    from estudio import cenario_sala
    from .materiais import garantir
    garantir(M, "branco_tinta")
    cenario_sala.sala(M, mesa=False)


# ------------------------------------------------------------------ marco 035
@ativo("cozinha", "comodo", "Cozinha: piso cerâmico, parede amarela com faixa de azulejo branco até 1,45 m, janela "
       "sobre a pia (x -0,6..0,4), céu de dia ou noite. Fundo em y=1,5; lateral em x=-2,0.", (6.0, 4.0, 4.0),
       ancoras={"parede_fundo": (0, 1.5, 0), "parede_esq": (-2.0, 0, 0), "janela": (-0.1, 1.5, 1.55)},
       params={"noite": False})
def cozinha(M, noite=False):
    from .casca import casca
    casca(M, "piso_ceramica", "parede_cozinha", janela=(-0.6, 0.4, 1.15, 1.95), faixa="azulejo_cozinha",
          ceu="ceu_noite" if noite else "ceu", prefixo="coz")


@ativo("escritorio", "comodo", "Home office: assoalho, parede verde-clara com janela à esquerda (x -1,6..-0,7) e "
       "prateleira com livros e vasinho na parede do fundo. Fundo em y=1,5.", (6.0, 4.0, 4.0),
       ancoras={"parede_fundo": (0, 1.5, 0), "parede_esq": (-2.0, 0, 0), "prateleira": (0.5, 1.37, 1.62)},
       params={"noite": False})
def escritorio(M, noite=False):
    from estudio.base import bevel, caixa, prim
    from .casca import casca
    from .materiais import garantir
    casca(M, "assoalho", "parede_escritorio", janela=(-1.6, -0.7, 1.0, 2.0), ceu="ceu_noite" if noite else "ceu",
          prefixo="esc")
    garantir(M, "madeira_clara", "livro_q1", "livro_q2", "planta", "branco_tinta")
    bevel(caixa("esc_prateleira", M["madeira_clara"], 0.0, 1.0, 1.25, 1.5, 1.58, 1.62), 0.005)
    x = 0.05
    for i, (w, h, mat) in enumerate(((0.04, 0.24, "livro_q1"), (0.05, 0.27, "livro_q2"), (0.035, 0.22, "livro_q1"),
                                     (0.045, 0.25, "livro_q2"))):
        caixa(f"esc_livro_{i}", M[mat], x, x + w, 1.3, 1.48, 1.62, 1.62 + h, chanfro=0.003)
        x += w + 0.005
    prim("cyl", "esc_vasinho", M["branco_tinta"], (0.8, 1.38, 1.67), (0.045, 0.045, 0.05))
    for i in range(5):
        prim("sphere", f"esc_folha_{i}", M["planta"], (0.8 + 0.02 * ((i % 3) - 1), 1.38 + 0.015 * (i % 2), 1.75 + 0.02 * i),
             (0.03, 0.03, 0.05), segments=12, ring_count=8)


@ativo("banheiro", "comodo", "Banheiro: azulejo azul-claro até 2,6 m, piso cerâmico, janela basculante alta "
       "(x 0,8..1,4, z 1,8..2,3). Fundo em y=1,3.", (5.0, 3.5, 4.0),
       ancoras={"parede_fundo": (0, 1.3, 0), "parede_esq": (-1.6, 0, 0)}, params={})
def banheiro(M):
    from .casca import casca
    casca(M, "piso_ceramica", "parede_banheiro", fundo_y=1.3, esq_x=-1.6, dir_x=2.6,
          janela=(0.8, 1.4, 1.8, 2.3), faixa="azulejo_banheiro", faixa_z=2.6, prefixo="ban")


@ativo("garagem", "comodo", "Garagem: piso de cimento, paredes de bloco, portão basculante de metal no fundo "
       "(x -0,5..2,7, z 0..2,3; a parte esquerda do fundo fica livre para bancada) com a rua clara atrás. "
       "Fundo em y=2,2; lateral em x=-2,6.", (7.0, 5.0, 4.0),
       ancoras={"parede_fundo": (0, 2.2, 0), "parede_esq": (-2.6, 0, 0)}, params={"aberto": False})
def garagem(M, aberto=False):
    from estudio.base import caixa
    from .casca import casca
    casca(M, "cimento", "bloco_parede", fundo_y=2.2, esq_x=-2.6, dir_x=3.6, altura=5.0,
          abertura=(-0.5, 2.7, 0.0, 2.3), rodape=None, ceu="ceu", prefixo="gar")
    from .materiais import garantir
    garantir(M, "portao")
    z0 = 1.95 if aberto else 0.0                  # aberto: gomos enrolados no alto
    for i in range(int(round((2.3 - z0) / 0.12))):  # gomos do portão
        z = z0 + i * 0.12
        caixa(f"gar_gomo_{i}", M["portao"], -0.5, 2.7, 2.2, 2.26, z + 0.005, z + 0.115, chanfro=0.01)


@ativo("parque", "comodo", "Parque de dia (externo): gramado amplo, caminho de terra em curva leve, morros ao longe "
       "e céu. Sem paredes; o caminho passa por y=0 entre x=-3 e x=3.", (30.0, 30.0, 0.0),
       ancoras={"caminho_centro": (0, 0, 0)}, params={})
def parque(M):
    import math
    from estudio.base import prim
    from .materiais import garantir
    garantir(M, "grama", "caminho", "morro_longe", "ceu")
    prim("plane", "pq_grama", M["grama"], (0, 5, 0), (30, 30, 1))
    for i in range(13):                          # caminho: discos achatados em curva
        x = -6 + i
        prim("cyl", f"pq_caminho_{i}", M["caminho"], (x, 0.15 * math.sin(x * 0.5), 0.002), (0.75, 0.6, 0.002),
             vertices=24)
    for i, (x, y, r) in enumerate(((-9, 16, 6), (0, 19, 8), (10, 17, 7), (-16, 13, 5))):
        m = prim("sphere", f"pq_morro_{i}", M["morro_longe"], (x, y, -r * 0.35), (r, r * 0.4, r * 0.6))
        m.visible_shadow = False
    c = prim("plane", "pq_ceu", M["ceu"], (0, 26, 6), (40, 1, 12), rotation=(90, 0, 0))
    c.visible_shadow = False
