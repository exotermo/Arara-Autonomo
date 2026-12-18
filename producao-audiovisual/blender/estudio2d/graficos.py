"""Inserções gráficas do 2D papel (vídeo de referência do piolho): lupa, ✓/✗, joinha, confete, Z de sono,
linhas de susto, objeto caindo com rastro, cartão do produto e calendário com X.

Tudo é peça chapada (papel.peca); aparece e some em degrau ou com um "pop" de escala.
"""
import math
import random

from . import papel as P

CAMADA_GRAFICO = 60.0       # na frente do cenário e do boneco


def _pop(T, ob, t, dur=0.18, fim=None, sai=0.12):
    """Escala 0 -> 1,12 -> 1 no começo; volta a 0 no fim (se houver)."""
    f0 = T.F(max(0.0, t))
    P.chave(ob, "scale", max(1, f0 - 1), (0.0, 0.0, 0.0), interp="CONSTANT")
    P.chave(ob, "scale", f0, (0.05, 0.05, 0.05))
    P.chave(ob, "scale", T.F(t + dur * 0.65), (1.12, 1.12, 1.12))
    P.chave(ob, "scale", T.F(t + dur), (1.0, 1.0, 1.0))
    if fim is not None:
        P.chave(ob, "scale", T.F(fim), (1.0, 1.0, 1.0))
        P.chave(ob, "scale", T.F(fim + sai), (0.0, 0.0, 0.0))


def icone(T, t, pos, tipo="certo", dur=1.3, raio=0.13, camada=CAMADA_GRAFICO):
    """Círculo verde com ✓ ou vermelho com ✗ (exemplo da herpes e do piolho)."""
    g = P.vazio(f"icone_{tipo}_{t:.2f}", pos, camada)
    cor = "#3bb26b" if tipo == "certo" else "#e04848"
    P.peca("disco", P.circulo(raio, 32), cor, 0, g, espessura=0.01)
    if tipo == "certo":
        P.peca("marca", P.traco([(-raio * 0.45, 0.0), (-raio * 0.1, -raio * 0.35), (raio * 0.5, raio * 0.4)], raio * 0.22),
               "#ffffff", 0.5, g, contorno=False)
    else:
        for a, b in (((-0.4, -0.4), (0.4, 0.4)), ((-0.4, 0.4), (0.4, -0.4))):
            P.peca("x", P.traco([(a[0] * raio, a[1] * raio), (b[0] * raio, b[1] * raio)], raio * 0.22), "#ffffff", 0.5, g,
                   contorno=False)
    _pop(T, g, t, fim=t + dur)
    return g


def proibido(T, t, pos, raio=0.32, dur=1.3, camada=CAMADA_GRAFICO + 2):
    """Risco vermelho em diagonal (o "nem é piolho" da referência), por cima de algo."""
    g = P.vazio(f"proibido_{t:.2f}", pos, camada)
    P.peca("risco", P.traco([(-raio * 0.7, raio * 0.7), (raio * 0.7, -raio * 0.7)], raio * 0.16), "#e04848", 0, g)
    _pop(T, g, t, fim=t + dur)
    return g


def lupa(T, t0, t1, pos, raio=0.42, desenhar=None, camada=CAMADA_GRAFICO):
    """Lupa: disco claro com pauta (fundo do exemplo), aro escuro grosso e cabo; desenhar(pai, raio) põe o
    conteúdo ampliado dentro. Entra com pop em t0 e sai em t1."""
    g = P.vazio(f"lupa_{t0:.2f}", pos, camada)
    P.peca("lente", P.circulo(raio, 48), "#f7f4ee", 0, g, contorno=False)
    for k in range(-3, 4):
        z = k * raio * 0.22
        meia = math.sqrt(max(0.0, raio * raio - z * z)) * 0.9
        P.peca(f"pauta_{k}", P.retangulo(2 * meia, 0.006, 0, 0, z), "#cfd6dc", 0.2, g, contorno=False)
    if desenhar:
        desenhar(g, raio)
    for k, (a0, a1) in enumerate(((0, 180), (180, 360))):   # anel em duas metades (polígono não tem furo)
        P.peca(f"aro_{k}", P.arco(raio * 1.1, a0, a1, 24) + P.arco(raio, a1, a0, 24), "#3a3633", 3, g, contorno=False)
    ang = math.radians(-45)
    a = (math.cos(ang) * raio * 1.08, math.sin(ang) * raio * 1.08)
    b = (math.cos(ang) * raio * 1.75, math.sin(ang) * raio * 1.75)
    P.peca("cabo", P.capsula(a, b, raio * 0.11), "#3a3633", -0.5, g)
    _pop(T, g, t0, 0.22, fim=t1)
    return g


def joinha(T, t, mao, dur=1.4):
    """Polegar para cima saindo da mão (pivô da mão do boneco)."""
    g = P.vazio(f"joinha_{t:.2f}", (0.0, 0.0), 1.0, mao)
    P.peca("polegar", P.capsula((0.0, 0.02), (0.0, 0.11), 0.026), "#e0a77a", 0, g)
    _pop(T, g, t, 0.15, fim=t + dur)
    return g


def tremidas(T, t, centro, dur=0.5, raio=0.3):
    """Linhas de susto em volta da cabeça (emanata de quadrinho)."""
    g = P.vazio(f"susto_{t:.2f}", centro, CAMADA_GRAFICO - 5)
    for k, a in enumerate((25, 55, 125, 155)):
        r = math.radians(a)
        p0 = (math.cos(r) * raio, math.sin(r) * raio)
        p1 = (math.cos(r) * raio * 1.35, math.sin(r) * raio * 1.35)
        P.peca(f"linha_{k}", P.traco([p0, p1], 0.022), "#2b2622", 0, g, contorno=False)
    _pop(T, g, t, 0.1, fim=t + dur, sai=0.05)
    return g


def zzz(T, t, centro, dur=1.4):
    for k in range(3):
        z = P.texto(f"z_{t:.2f}_{k}", "Z", 0.09 + 0.03 * k, "#2b2622", (centro[0] + 0.22 + 0.07 * k, centro[1] + 0.15 + 0.08 * k),
                    CAMADA_GRAFICO)
        t0 = t + 0.3 * k
        P.chave(z, "location", T.F(t0), interp="LINEAR")
        P.chave(z, "location", T.F(t0 + dur), (z.location.x + 0.08, z.location.y, z.location.z + 0.25), interp="LINEAR")
        _pop(T, z, t0, 0.15, fim=t0 + dur - 0.2)


def confete(T, t, centro, dur=1.0, n=16, semente=3):
    rnd = random.Random(semente)
    cores = ["#ffd21f", "#e04848", "#3bb26b", "#4f7fbf", "#f28c28"]
    for k in range(n):
        x0 = centro[0] + rnd.uniform(-0.5, 0.5)
        z0 = centro[1] + rnd.uniform(0.25, 0.6)
        c = P.peca(f"confete_{t:.2f}_{k}", P.retangulo(0.035, 0.018), rnd.choice(cores), CAMADA_GRAFICO, contorno=False)
        c.location.x, c.location.z = x0, z0
        P.chave(c, "location", T.F(t), interp="LINEAR")
        P.chave(c, "rotation_euler", T.F(t), (0, 0, 0), interp="LINEAR")
        P.chave(c, "location", T.F(t + dur), (x0 + rnd.uniform(-0.2, 0.2), c.location.y, z0 - rnd.uniform(0.6, 1.0)),
                interp="LINEAR")
        P.chave(c, "rotation_euler", T.F(t + dur), (0, rnd.uniform(-6, 6), 0), interp="LINEAR")
        _pop(T, c, t, 0.05, fim=t + dur, sai=0.05)


def queda(T, t0, t1, criar, x, z0, z1, rastro=True):
    """Objeto que cai de z0 a z1 com rastro (linha de velocidade acima dele), como os ácaros da referência.
    criar(pai) desenha o objeto em volta de (0, 0)."""
    g = P.vazio(f"queda_{t0:.2f}_{x:.2f}", (x, z0), CAMADA_GRAFICO - 10)
    criar(g)
    if rastro:
        P.peca("rastro", P.retangulo(0.012, 0.14, 0, 0, 0.11), "#b8aea0", -0.5, g, contorno=False)
    P.chave(g, "location", T.F(t0), interp="LINEAR")
    P.chave(g, "location", T.F(t1), (x, g.location.y, z1), interp="LINEAR")
    _pop(T, g, t0, 0.05, fim=t1 + 0.4, sai=0.05)
    return g


def produto_cartao(nome, rotulo, cor="#4f7fbf", destaque="#ffd21f", largura=0.36, altura=0.44, camada=0.0, pai=None):
    """Produto genérico: caixa com faixa, selo e o nome (não há foto do produto no pacote). Pivô no centro."""
    g = P.vazio(nome, (0.0, 0.0), camada, pai)
    P.peca("caixa", P.retangulo(largura, altura, 0.04), cor, 0, g, espessura=0.014)
    P.peca("faixa", P.retangulo(largura, altura * 0.22, 0, 0, -altura * 0.12), P.misturar(cor, "#ffffff", 0.75), 0.3, g,
           contorno=False)
    P.peca("selo", P.circulo(altura * 0.12, 24, largura * 0.26, altura * 0.3), destaque, 0.4, g, espessura=0.008)
    P.peca("brilho", P.retangulo(largura * 0.08, altura * 0.62, 0.02, -largura * 0.36, altura * 0.08),
           P.misturar(cor, "#ffffff", 0.35), 0.35, g, contorno=False)
    palavras = rotulo.upper().split()
    linhas = [" ".join(palavras[:2])] + ([" ".join(palavras[2:4])] if len(palavras) > 2 else [])
    for k, ln in enumerate(linhas):
        P.texto(f"rotulo_{k}", ln[:14], altura * 0.075, "#2b2622", (0.0, -altura * 0.08 - k * altura * 0.09), 0.5, g)
    return g


def calendario(pai, pos, marcados=9, cor="#e04848", largura=0.42, camada=0.0, nome="calendario"):
    """Calendário de parede com X vermelhos (o tempo passando, no exemplo)."""
    g = P.vazio(nome, pos, camada, pai)
    altura = largura * 1.15
    P.peca("folha", P.retangulo(largura, altura, 0.01), "#fbfaf7", 0, g, espessura=0.008)
    P.peca("topo", P.retangulo(largura, altura * 0.2, 0.01, 0, altura * 0.4), cor, 0.2, g, espessura=0.008)
    P.peca("prego", P.circulo(0.012, 10, 0, altura / 2 + 0.05), "#2b2622", 0.3, g, contorno=False)
    P.peca("fio", P.traco([(-largura * 0.3, altura / 2), (0, altura / 2 + 0.05), (largura * 0.3, altura / 2)], 0.006), "#2b2622",
           -0.2, g, contorno=False)
    cel = largura / 7
    for k in range(5 * 7):
        i, j = k % 7, k // 7
        cx = -largura / 2 + cel * (i + 0.5)
        cz = altura * 0.25 - cel * (j + 0.6)
        if k < marcados:
            s = cel * 0.28
            for a, b in (((-s, -s), (s, s)), ((-s, s), (s, -s))):
                P.peca(f"x_{k}_{a[1]}", P.traco([(cx + a[0], cz + a[1]), (cx + b[0], cz + b[1])], 0.007), "#d23c3c", 0.4, g,
                       contorno=False)
        else:
            P.peca(f"cel_{k}", P.retangulo(cel * 0.8, 0.004, 0, cx, cz - cel * 0.4), "#d9d4cc", 0.3, g, contorno=False)
    return g
