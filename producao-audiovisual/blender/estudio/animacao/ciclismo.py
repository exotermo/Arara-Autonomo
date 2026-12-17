"""Pedalar, sem bpy (puro e testável): caminho suavizado, velocidade com arranque e parada, inclinação na curva,
giro das rodas e do pedivela e, por quadro, onde ficam a bacia (raiz), os pés (nos pedais) e as mãos (no guidão)
no espaço da raiz do protagonista. `veiculos.py` só chaveia o que sai daqui.

Convenções: bicicleta do acervo (acervo/garagem.py) com frente para -Y, rodas girando em X; rumo como em
logica.rumo_de; a raiz do boneco e a bicicleta têm a MESMA rotação (rumo e inclinação), então "espaço da raiz"
= espaço da bicicleta (em metros) menos o deslocamento da raiz no quadro da bicicleta.
"""
import math

# bicicleta do acervo, coordenadas locais SEM escala
PEDIVELA = (0.0, 0.0, 0.34)          # eixo do movimento central
BRACO_PEDIVELA = 0.17
PEDAL_X = 0.12
RODA_R = 0.342                       # aro + pneu
RODAS_Y = (-0.55, 0.55)
SELIM = (0.0, 0.255, 0.94)           # centro do topo do selim
# Guidão alto e recuado (cruiser): com o do acervo (-0,47; 1,0) o tronco curto do protagonista não alcança sem esticar
# o braço no limite (BRACO_DURO). veiculos.Bicicleta remonta o guidão da instância aqui.
GUIDAO_CENTRO = (0.0, -0.36, 1.12)
MANOPLAS = {"e": (-0.24, -0.31, 1.14), "d": (0.24, -0.31, 1.14)}

# protagonista (estudio/rig_corpo._pernas), espaço da raiz
QUADRIL_Z, QUADRIL_X = 0.72, 0.095   # cabeça das coxas
ASSENTO_Z = 0.66                     # base da bacia (o que encosta no selim)
PERNA = math.hypot(0.30, 0.012) + 0.31
TORNOZELO = (0.0, 0.08, 0.06)        # tornozelo em relação ao pedal: a planta do pé pisa o pedal
RELACAO = 2.0                        # voltas da roda por volta do pedivela (cadência visível)
G = 9.81
INCLINA_MAX = math.radians(24)
EXAGERO_CURVA = 1.3                  # cartoon: inclina um pouco mais que a física
COLUNA_SENTADO, COLUNA_EM_PE = 34.0, 40.0   # em pé o ciclista se debruça no guidão (o ombro sobe com a bacia)
EXTENSAO = 0.93                      # perna quase esticada no ponto mais baixo (como um ciclista de verdade)


def _sg(lado):
    return -1 if lado == "e" else 1


def rumo_de(dx, dy):
    return math.atan2(dx, -dy)


def suave(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


# ------------------------------------------------------------------ geometria da bicicleta e do corpo
def pedal(phi, lado, s):
    """Pedal no quadro da bicicleta (m). phi > 0 = pedalar para a frente; o pedal direito começa embaixo."""
    a = phi if lado == "d" else phi + math.pi
    return (s * PEDAL_X * _sg(lado), s * (PEDIVELA[1] + BRACO_PEDIVELA * math.sin(a)),
            s * (PEDIVELA[2] - BRACO_PEDIVELA * math.cos(a)))


def tornozelo(phi, lado, s):
    px, py, pz = pedal(phi, lado, s)
    return (px, py + TORNOZELO[1], pz + TORNOZELO[2])


def raiz_sentado(s):
    """Deslocamento da raiz no quadro da bicicleta com a bacia no selim."""
    return (0.0, s * SELIM[1] + 0.02, s * SELIM[2] - ASSENTO_Z + 0.01)


def _alcance(raiz, ponto, lado):
    hx, hy, hz = QUADRIL_X * _sg(lado) + raiz[0], raiz[1], raiz[2] + QUADRIL_Z
    return math.dist((hx, hy, hz), ponto)


def raiz_em_pe(s, phi):
    """Em pé nos pedais: bacia sobre o pedivela, na altura em que a perna de baixo fica quase esticada (o corpo
    sobe e desce com a pedalada)."""
    y = s * 0.06
    alvo = 0.96 * PERNA
    zs = []
    for lado in ("e", "d"):                  # a mais alta que as duas pernas alcançam (a de baixo quase esticada)
        ax, ay, az = tornozelo(phi, lado, s)
        dx, dy = QUADRIL_X * _sg(lado) - ax, y - ay
        zs.append(az + math.sqrt(max(0.0, alvo * alvo - dx * dx - dy * dy)) - QUADRIL_Z)
    return (0.0, y, min(zs))


def extensao_max(s, raiz_fn=None, passos=72):
    """Maior razão distância quadril-tornozelo / perna numa volta do pedivela (1.0 = perna esticada no limite)."""
    raiz_fn = raiz_fn or (lambda phi: raiz_sentado(s))
    pior = 0.0
    for i in range(passos):
        phi = 2 * math.pi * i / passos
        r = raiz_fn(phi)
        for lado in ("e", "d"):
            pior = max(pior, _alcance(r, tornozelo(phi, lado, s), lado) / PERNA)
    return pior


def escala_para(extensao=EXTENSAO):
    """Escala da bicicleta do acervo para o protagonista alcançar os pedais sentado (bisseção)."""
    lo, hi = 0.4, 1.3
    for _ in range(40):
        mid = (lo + hi) / 2
        if extensao_max(mid) > extensao:
            hi = mid
        else:
            lo = mid
    return round(lo, 4)


# ------------------------------------------------------------------ caminho
def _catmull(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return tuple(0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3)
                 for a, b, c, d in zip(p0, p1, p2, p3))


class Caminho:
    """Polilinha [(x, y), ...] suavizada (Catmull-Rom) e amostrada por distância. Fechado = dá voltas."""

    def __init__(self, pontos, fechado=False, passo=0.04):
        pts = [tuple(map(float, p[:2])) for p in pontos]
        if len(pts) < 2:
            raise ValueError("caminho precisa de pelo menos 2 pontos")
        if fechado and pts[0] == pts[-1]:
            pts = pts[:-1]
        self.fechado = fechado and len(pts) >= 3
        n = len(pts)
        amostras = []
        segs = n if self.fechado else n - 1
        for i in range(segs):
            if self.fechado:
                p0, p1, p2, p3 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
            else:
                p0, p1 = pts[max(0, i - 1)], pts[i]
                p2, p3 = pts[i + 1], pts[min(n - 1, i + 2)]
            k = max(2, int(math.dist(p1, p2) / passo))
            for j in range(k):
                amostras.append(_catmull(p0, p1, p2, p3, j / k))
        amostras.append(amostras[0] if self.fechado else pts[-1])
        self.pts = amostras
        self.acum = [0.0]
        for a, b in zip(amostras, amostras[1:]):
            self.acum.append(self.acum[-1] + math.dist(a, b))
        self.comprimento = self.acum[-1]

    def _norm(self, d):
        if self.fechado:
            return d % self.comprimento
        return max(0.0, min(self.comprimento, d))

    def ponto(self, d):
        d = self._norm(d)
        import bisect
        i = min(len(self.acum) - 2, max(0, bisect.bisect_right(self.acum, d) - 1))
        a, b = self.pts[i], self.pts[i + 1]
        seg = self.acum[i + 1] - self.acum[i] or 1e-9
        u = (d - self.acum[i]) / seg
        return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)

    def tangente(self, d, h=0.12):
        a, b = self.ponto(d - h), self.ponto(d + h)
        if not self.fechado:
            if d - h < 0:
                a = self.ponto(0)
            if d + h > self.comprimento:
                b = self.ponto(self.comprimento)
        n = math.dist(a, b) or 1e-9
        return ((b[0] - a[0]) / n, (b[1] - a[1]) / n)

    def curvatura(self, d, h=0.35):
        """Vetor dT/ds (aponta para o centro da curva; módulo = 1/raio)."""
        ta, tb = self.tangente(d - h), self.tangente(d + h)
        return ((tb[0] - ta[0]) / (2 * h), (tb[1] - ta[1]) / (2 * h))


def oval(centro, raio_x, raio_y, n=12, inicio=0.0):
    """Pontos de uma volta (anti-horária vista de cima) para usar com fechado=True: "em volta do parque"."""
    cx, cy = centro
    return [(cx + raio_x * math.cos(inicio + 2 * math.pi * i / n), cy + raio_y * math.sin(inicio + 2 * math.pi * i / n))
            for i in range(n)]


# ------------------------------------------------------------------ plano por quadro
def planejar(caminho, f0, f1, fps, s, velocidade=2.2, em_pe=(), arranque=0.8, parada=1.0, parar=True,
             dist0=0.0, roda0=0.0, pedivela0=0.0, rumo0=None, seg_de=None):
    """Plano quadro a quadro de f0 a f1 (inclusive).

    em_pe: [(s0, s1), ...] em segundos do vídeo (seg_de(f) converte quadro em segundos).
    Devolve {"quadros": {f: {...}}, "dist", "roda", "pedivela", "rumo"} para emendar o trecho seguinte.
    Por quadro: bici (x, y, rumo, inclinacao), raiz (x, y, z mundo), desloc (raiz no quadro da bicicleta),
    pes/joelhos/maos {lado: (x, y, z) no espaço da raiz}, coluna (flexão, lateral), roda, pedivela, em_pe (0..1)."""
    seg_de = seg_de or (lambda f: (f - 1) / fps)
    dt = 1.0 / fps
    dur = max(dt, (f1 - f0) / fps)
    d, th, phi = dist0, roda0, pedivela0
    rumo_ant, lean = rumo0, 0.0
    quadros = {}
    for f in range(f0, f1 + 1):
        t = (f - f0) / fps
        rampa = suave(t / arranque) if arranque > 0 else 1.0
        if parar and parada > 0:
            rampa *= suave((dur - t) / parada)
        v = velocidade * rampa
        if f > f0:
            passo = v * dt
            if not caminho.fechado and d + passo > caminho.comprimento:
                passo = max(0.0, caminho.comprimento - d)
                v = passo / dt
            d += passo
            th += passo / (s * RODA_R)
            phi += passo / (s * RODA_R) / RELACAO
        x, y = caminho.ponto(d)
        tx, ty = caminho.tangente(d)
        r = rumo_de(tx, ty)
        if rumo_ant is not None:                       # sem saltos de 2π entre quadros
            while r - rumo_ant > math.pi:
                r -= 2 * math.pi
            while r - rumo_ant < -math.pi:
                r += 2 * math.pi
        rumo_ant = r
        kx, ky = caminho.curvatura(d)
        lateral = v * v * (kx * math.cos(r) + ky * math.sin(r))   # aceleração para o lado +x da bicicleta
        alvo = max(-INCLINA_MAX, min(INCLINA_MAX, math.atan2(lateral, G) * EXAGERO_CURVA))
        lean += (alvo - lean) * 0.25                   # passa-baixa: a inclinação não treme
        seg = seg_de(f)
        b = max((suave((seg - a) / 0.25) * suave((z - seg) / 0.25) for a, z in em_pe), default=0.0)
        balanco = b * math.radians(7) * math.sin(phi) * min(1.0, v / max(velocidade, 1e-6) * 2)
        incl = lean + balanco
        rs, rp = raiz_sentado(s), raiz_em_pe(s, phi)
        desloc = tuple(a + (c - a) * b for a, c in zip(rs, rp))
        pes, joelhos, maos = {}, {}, {}
        for lado in ("e", "d"):
            ax, ay, az = tornozelo(phi, lado, s)
            pes[lado] = (ax - desloc[0], ay - desloc[1], az - desloc[2])
            joelhos[lado] = (0.13 * _sg(lado), pes[lado][1] - 0.9, QUADRIL_Z + 0.25)
            mx, my, mz = (c * s for c in MANOPLAS[lado])
            maos[lado] = (mx - desloc[0], my - desloc[1], mz - desloc[2])
        # raiz no mundo: posição da bicicleta + Rz(rumo)·Ry(inclinação)·desloc
        ox, oy, oz = desloc
        ox, oz = ox * math.cos(incl) + oz * math.sin(incl), -ox * math.sin(incl) + oz * math.cos(incl)
        wx, wy = ox * math.cos(r) - oy * math.sin(r), ox * math.sin(r) + oy * math.cos(r)
        quadros[f] = {"bici": (x, y, r, incl), "raiz": (x + wx, y + wy, oz), "desloc": desloc,
                      "pes": pes, "joelhos": joelhos, "maos": maos,
                      "coluna": (COLUNA_SENTADO + (COLUNA_EM_PE - COLUNA_SENTADO) * b,
                                 -b * 6.0 * math.sin(phi) - math.degrees(incl) * 0.3),
                      "roda": th, "pedivela": phi, "em_pe": b, "velocidade": v, "dist": d}
    return {"quadros": quadros, "dist": d, "roda": th, "pedivela": phi, "rumo": rumo_ant}
