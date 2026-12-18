"""Cenários do 2D papel: quarto, cozinha e fachada em corte (a casa do vídeo do piolho).

Cada função desenha o cenário (camadas 0 a 15; o boneco vai na 20) e devolve:
    {"nome", "marca_x": onde o boneco fica, "fundo": cor do mundo,
     "pontos": {nome: (x, z, largura do plano)}: detalhes para os planos de corte (b-roll)}
Medidas em metros; chão em z = 0. O 3D tem mais cenários: NOMES_3D diz qual 2D usar para cada um.
"""
from . import graficos as G
from . import papel as P
from .nomes import CENARIOS, NOMES_3D, escolher  # noqa: F401


def _chao(madeira="#9c6b43", rodape="#f4efe6", largura=8.0):
    P.peca("chao", P.retangulo(largura, 1.2, 0, 0, -0.55), madeira, 0.5)
    for k in range(-6, 7):
        P.peca(f"tabua_{k}", P.retangulo(0.012, 1.15, 0, k * 0.62, -0.55), P.misturar(madeira, "#000000", 0.18), 0.6, contorno=False)
    P.peca("rodape", P.retangulo(largura, 0.09, 0, 0, 0.045), rodape, 1)


def quarto(paleta):
    P.peca("parede", P.retangulo(8.0, 2.7, 0, 0, 1.3), paleta.get("fundo", "#e8dfcb"), 0, contorno=False)
    P.peca("forro", P.retangulo(8.0, 1.2, 0, 0, 3.2), "#5a4f45", 0.2, contorno=False)
    P.peca("forro_borda", P.retangulo(8.0, 0.07, 0, 0, 2.62), "#f4efe6", 0.4)
    for k in range(-5, 6):
        P.peca(f"forro_tabua_{k}", P.retangulo(0.012, 0.07, 0, k * 0.55, 2.62), "#c9c2b6", 0.5, contorno=False)
    _chao()
    # cama
    madeira = "#8a5a34"
    P.peca("cabeceira", P.retangulo(0.09, 1.05, 0.02, 0.86, 0.52), madeira, 5)
    P.peca("pe_cama", P.retangulo(0.07, 0.62, 0.02, 2.64, 0.31), madeira, 5)
    P.peca("estrado", P.retangulo(1.82, 0.28, 0.02, 1.75, 0.32), madeira, 5.5)
    P.peca("colchao", P.retangulo(1.82, 0.18, 0.05, 1.75, 0.55), "#f7f6f2", 6)
    P.peca("travesseiro", P.elipse(0.26, 0.1, 32, 1.17, 0.72), "#fbfbf8", 7)
    P.peca("coberta", P.retangulo(1.3, 0.3, 0.08, 2.03, 0.62), "#4e78b5", 8)
    P.peca("dobra", P.retangulo(0.18, 0.3, 0.05, 1.42, 0.62), "#6f95cc", 8.5)
    # criado-mudo e abajur
    P.peca("criado", P.retangulo(0.5, 0.6, 0.02, 0.42, 0.3), "#a06a3d", 5)
    P.peca("gaveta", P.retangulo(0.42, 0.2, 0.02, 0.42, 0.4), "#b07a4b", 5.5)
    P.peca("puxador", P.circulo(0.022, 12, 0.42, 0.4), "#5a3a22", 6, contorno=False)
    P.peca("abajur_haste", P.retangulo(0.035, 0.3, 0, 0.42, 0.75), "#6b6460", 5.2)
    P.peca("abajur_base", P.retangulo(0.18, 0.04, 0.015, 0.42, 0.62), "#6b6460", 5.4)
    P.peca("cupula", [(0.27, 0.86), (0.57, 0.86), (0.51, 1.12), (0.33, 1.12)], "#f3dfa2", 5.6)
    P.peca("remedio", P.retangulo(0.1, 0.05, 0.01, 0.62, 0.625), "#f2f6fb", 5.6)
    P.peca("remedio_faixa", P.retangulo(0.1, 0.015, 0, 0.62, 0.625), "#4f7fbf", 5.7, contorno=False)
    # parede: calendário e quadro
    G.calendario(None, (-1.05, 1.75), marcados=11, camada=2)
    P.peca("quadro", P.retangulo(0.62, 0.44, 0.01, 1.85, 1.75), "#b07a4b", 2)
    P.peca("quadro_tela", P.retangulo(0.52, 0.34, 0, 1.85, 1.75), "#9fc7d8", 2.2, contorno=False)
    P.peca("quadro_morro", [(1.59, 1.58), (1.75, 1.78), (1.88, 1.66), (2.02, 1.84), (2.11, 1.58)], "#6aa56b", 2.4, contorno=False)
    return {"nome": "quarto", "marca_x": -0.3, "fundo": "#e8dfcb",
            "pontos": {"cama": (1.75, 0.65, 2.1), "calendario": (-1.05, 1.75, 1.0), "abajur": (0.42, 0.85, 1.1),
                       "forro": (0.6, 2.55, 2.2)}}


def cozinha(paleta):
    P.peca("parede", P.retangulo(8.0, 2.8, 0, 0, 1.35), "#d6e6e0", 0, contorno=False)
    for k in range(6):
        P.peca(f"azulejo_{k}", P.retangulo(8.0, 0.012, 0, 0, 1.0 + k * 0.15), "#c3d8d1", 0.2, contorno=False)
    P.peca("forro", P.retangulo(8.0, 1.2, 0, 0, 3.3), "#5a4f45", 0.3, contorno=False)
    _chao("#c9b79c", "#efe9df")
    # armários de baixo e bancada
    P.peca("armario", P.retangulo(2.9, 0.86, 0.02, -1.15, 0.47), "#a7744a", 5)
    for k, x in enumerate((-2.3, -1.6, -0.9, -0.2)):
        P.peca(f"porta_{k}", P.retangulo(0.6, 0.7, 0.02, x + 0.05, 0.47), "#b98656", 5.3)
        P.peca(f"puxador_{k}", P.retangulo(0.03, 0.14, 0.01, x + 0.27, 0.6), "#4a3826", 5.6, contorno=False)
    P.peca("bancada", P.retangulo(3.0, 0.08, 0.02, -1.15, 0.93), "#ebe6dc", 6)
    P.peca("panela", P.retangulo(0.42, 0.22, 0.04, -1.75, 1.08), "#4a4a52", 6.5)
    P.peca("panela_cabo", P.capsula((-1.96, 1.15), (-2.25, 1.2), 0.025), "#2d2d33", 6.4)
    P.peca("fruteira", P.elipse(0.26, 0.08, 24, -0.85, 1.0), "#e0a35a", 6.5)
    for k, (x, c) in enumerate(((-0.95, "#e04848"), (-0.8, "#f2b632"), (-0.88, "#7cbf5a"))):
        P.peca(f"fruta_{k}", P.circulo(0.07, 20, x, 1.1 + 0.03 * (k == 2)), c, 6.3 + 0.1 * k)
    # armário de cima
    P.peca("armario_cima", P.retangulo(2.1, 0.66, 0.02, -1.3, 2.05), "#a7744a", 4)
    for k, x in enumerate((-1.82, -0.8)):
        P.peca(f"porta_cima_{k}", P.retangulo(0.92, 0.56, 0.02, x, 2.05), "#b98656", 4.3)
    # geladeira
    P.peca("geladeira", P.retangulo(0.82, 1.92, 0.07, 0.98, 0.98), "#f1f3f4", 5)
    P.peca("geladeira_linha", P.retangulo(0.82, 0.014, 0, 0.98, 1.38), "#9aa3a8", 5.2, contorno=False)
    for z0, z1 in ((1.48, 1.7), (0.9, 1.25)):
        P.peca(f"alca_{z0}", P.retangulo(0.035, z1 - z0, 0.015, 0.66, (z0 + z1) / 2), "#9aa3a8", 5.3)
    P.peca("ima", P.retangulo(0.12, 0.08, 0.01, 1.16, 1.6), "#f2b632", 5.3)
    return {"nome": "cozinha", "marca_x": -0.15, "fundo": "#d6e6e0",
            "pontos": {"geladeira": (0.98, 1.1, 1.6), "bancada": (-1.25, 1.05, 1.6), "panela": (-1.75, 1.1, 1.0)}}


def fachada(paleta):
    ceu = P.material_imagem("ceu", P.degrade("ceu_degrade", "#bcdcf0", "#6fb1e3"))
    P.peca("ceu", P.retangulo(9.0, 7.0, 0, 0, 2.5), "#8fc3e8", -2, contorno=False, material_=ceu, uv=True)
    P.peca("grama", P.retangulo(9.0, 1.0, 0, 0, -0.5), "#7cae5b", 0.5, contorno=False)
    P.peca("calcada", P.retangulo(9.0, 0.12, 0, 0, -0.06), "#c9c4bb", 0.7)
    P.peca("parede", P.retangulo(4.4, 2.35, 0, 0.5, 1.17), "#ecd9a6", 1)
    P.peca("rodape", P.retangulo(4.4, 0.1, 0, 0.5, 0.05), "#c9b07a", 1.2)
    P.peca("telhado", [(-2.0, 2.28), (0.5, 3.55), (3.0, 2.28)], "#5a4f45", 2)
    for k, (a, b) in enumerate((((-2.08, 2.3), (0.5, 3.62)), ((0.5, 3.62), (3.08, 2.3)))):
        P.peca(f"telha_{k}", P.traco([a, b], 0.13), "#d0663a", 2.5)
    P.peca("porta", P.retangulo(0.66, 1.42, 0.02, 1.75, 0.76), "#a06a3d", 3)
    P.peca("porta_almofada", P.retangulo(0.48, 0.5, 0.02, 1.75, 1.1), "#b07a4b", 3.2)
    P.peca("porta_almofada2", P.retangulo(0.48, 0.5, 0.02, 1.75, 0.45), "#b07a4b", 3.2)
    P.peca("macaneta", P.circulo(0.025, 12, 1.5, 0.78), "#e0b64a", 3.4, contorno=False)
    P.peca("janela", P.retangulo(0.82, 0.72, 0.02, 0.45, 1.45), "#f4efe6", 3)
    P.peca("vidro", P.retangulo(0.7, 0.6, 0, 0.45, 1.45), "#a9d4ea", 3.2, contorno=False)
    P.peca("janela_cruz_v", P.retangulo(0.03, 0.6, 0, 0.45, 1.45), "#f4efe6", 3.4, contorno=False)
    P.peca("janela_cruz_h", P.retangulo(0.7, 0.03, 0, 0.45, 1.45), "#f4efe6", 3.4, contorno=False)
    P.peca("ninho", P.elipse(0.24, 0.07, 24, 2.62, 2.48), "#c9a35a", 2.8)
    return {"nome": "fachada", "marca_x": -0.85, "fundo": "#8fc3e8",
            "pontos": {"telhado": (0.6, 3.0, 2.6), "janela": (0.45, 1.45, 1.2), "porta": (1.75, 0.9, 1.4),
                       "ninho": (2.6, 2.5, 1.1)}}


def montar(nome, paleta=None):
    return {"quarto": quarto, "cozinha": cozinha, "fachada": fachada}[escolher(nome)](paleta or {})
