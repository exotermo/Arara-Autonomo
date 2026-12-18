"""Boneco recortado (2D papel): peças chapadas presas em pivôs, de frente para a câmera.

Referência (vídeo do piolho): cabeça redonda com orelha, cabelo em calota, olhos de ponto ou arco fechado, boca
de traço; membros em cápsula que giram no pivô. Aqui o boneco fica em pé, de frente, e anima por rotação de pivôs
(ombro, cotovelo, pescoço, quadril, joelho) e trocas de olho e boca, em degrau.

Ângulos em graus, sentido anti-horário na tela (o Blender gira em -Y). Braço pendurado = 0; erguer para fora = +
no braço direito da tela e − no esquerdo (`abrir()` resolve o sinal).
"""
import math

from . import papel as P

# medidas (m) a partir dos pés (raiz em z = 0)
QUADRIL_Z = 0.80
TRONCO = (0.42, 0.54)          # largura, altura
OMBRO = (0.215, 0.47)          # posição do ombro em relação ao quadril
BRACO, ANTEBRACO = 0.25, 0.23
COXA, CANELA = 0.40, 0.37
CABECA_R = 0.19
PESCOCO_Z = 0.52               # pescoço em relação ao quadril


class Boneco:
    def __init__(self, T, x=0.0, cores=None, camada=20.0, nome="boneco"):
        """cores: {pele, cabelo, roupa, calca} em hex (preset.personagem)."""
        c = {"pele": "#e0a77a", "cabelo": "#3b2a20", "roupa": "#4f7fbf", "calca": "#34405a", **(cores or {})}
        self.T, self.cores = T, c
        self.ang = {}
        self.raiz = P.vazio(nome, (x, 0.0), camada)
        self.quadril = P.vazio("quadril", (0.0, QUADRIL_Z), 0, self.raiz)
        sapato = "#2d2a2a"
        # pernas (atrás do tronco)
        self.coxa, self.joelho = {}, {}
        for lado, sx in (("e", -1), ("d", 1)):
            q = P.vazio(f"coxa_{lado}", (sx * 0.1, 0.02), 0, self.quadril)
            P.peca(f"coxa_{lado}_p", P.capsula((0, 0), (0, -COXA), 0.075), c["calca"], 1, q)
            j = P.vazio(f"joelho_{lado}", (0, -COXA), 0, q)
            P.peca(f"canela_{lado}_p", P.capsula((0, 0), (0, -CANELA + 0.04), 0.07), c["calca"], 1.2, j)
            P.peca(f"pe_{lado}", P.elipse(0.1, 0.05, cx=sx * 0.04, cz=-CANELA + 0.01), sapato, 1.4, j)
            self.coxa[lado], self.joelho[lado] = q, j
        # tronco
        P.peca("tronco", P.retangulo(TRONCO[0], TRONCO[1], 0.09, 0, TRONCO[1] / 2), c["roupa"], 3, self.quadril)
        P.peca("cinto", P.retangulo(TRONCO[0] - 0.02, 0.05, 0.02, 0, 0.03), P.misturar(c["calca"], "#000000", 0.25), 3.3,
               self.quadril, contorno=False)
        P.peca("gola", P.arco(0.07, 200, 340, 8, 0, TRONCO[1] + 0.01) + [(0.0, TRONCO[1] - 0.06)], P.misturar(c["roupa"], "#000000", 0.2),
               3.4, self.quadril, contorno=False)
        # cabeça
        self.pescoco = P.vazio("pescoco", (0.0, PESCOCO_Z), 0, self.quadril)
        h = self.pescoco
        cz = CABECA_R + 0.02
        for sx in (-1, 1):
            P.peca(f"orelha_{sx}", P.circulo(0.05, 20, sx * CABECA_R * 0.98, cz - 0.01), c["pele"], 5, h)
        self.cabeca = P.peca("cabeca", P.circulo(CABECA_R, 48, 0, cz), c["pele"], 6, h)
        # calota: arco por cima (da direita para a esquerda) e a franja de volta, da esquerda para a direita
        topo = P.arco(CABECA_R + 0.015, 12, 168, 24, 0, cz)
        franja = [(-CABECA_R * 0.9, cz + 0.07), (-0.07, cz + 0.12), (0.0, cz + 0.095), (0.06, cz + 0.13),
                  (CABECA_R * 0.92, cz + 0.07)]
        P.peca("cabelo", topo + franja, c["cabelo"], 7, h)
        self.cz = cz
        self.olhos = {}
        for nome_, desenho in (("aberto", self._olho_ponto), ("fechado", self._olho_fechado),
                               ("susto", self._olho_susto), ("feliz", self._olho_feliz)):
            g = P.vazio(f"olhos_{nome_}", (0, 0), 0, h)
            for sx in (-1, 1):
                desenho(g, sx)
            self.olhos[nome_] = g
        self.sobrancelhas = {}
        for sx in (-1, 1):
            s = P.vazio(f"sobrancelha_{sx}", (sx * 0.075, cz + 0.085), 0, h)
            P.peca(f"sobr_{sx}_p", P.traco([(-0.035, 0), (0.035, 0)], 0.02), c["cabelo"], 8.5, s, contorno=False)
            self.sobrancelhas[sx] = s
        self.bocas = {}
        for nome_, pts, cor in (
                ("neutra", P.traco([(-0.045, 0), (0.045, 0)], 0.016), "#5a2f26"),
                ("sorriso", P.traco(P.arco(0.06, 205, 335, 10, 0, 0.04), 0.018), "#5a2f26"),
                ("aberta", P.elipse(0.04, 0.035, 24), "#5a2f26"),
                ("grito", P.elipse(0.055, 0.06, 24), "#5a2f26"),
                ("triste", P.traco(P.arco(0.06, 25, 155, 10, 0, -0.05), 0.016), "#5a2f26")):
            g = P.vazio(f"boca_{nome_}", (0, cz - 0.09), 0, h)
            P.peca(f"boca_{nome_}_p", pts, cor, 8.5, g, contorno=False)
            if nome_ in ("aberta", "grito"):
                P.peca(f"lingua_{nome_}", P.elipse(0.022, 0.012, 16, 0, -0.018 if nome_ == "aberta" else -0.03), "#d9746a", 8.6, g,
                       contorno=False)
            self.bocas[nome_] = g
        P.peca("bochecha_e", P.elipse(0.028, 0.016, 16, -0.11, cz - 0.05), P.misturar(c["pele"], "#e8615a", 0.35), 8.2, h, contorno=False)
        P.peca("bochecha_d", P.elipse(0.028, 0.016, 16, 0.11, cz - 0.05), P.misturar(c["pele"], "#e8615a", 0.35), 8.2, h, contorno=False)
        # braços (na frente do tronco)
        self.ombro, self.cotovelo, self.mao = {}, {}, {}
        for lado, sx in (("e", -1), ("d", 1)):
            o = P.vazio(f"ombro_{lado}", (sx * OMBRO[0], OMBRO[1]), 0, self.quadril)
            P.peca(f"braco_{lado}_p", P.capsula((0, 0), (0, -BRACO), 0.062), c["roupa"], 10, o)
            k = P.vazio(f"cotovelo_{lado}", (0, -BRACO), 0, o)
            P.peca(f"antebraco_{lado}_p", P.capsula((0, 0), (0, -ANTEBRACO), 0.05), c["pele"], 10.6, k)
            m = P.vazio(f"mao_{lado}", (0, -ANTEBRACO - 0.02), 0, k)
            P.peca(f"mao_{lado}_p", P.circulo(0.062, 24), c["pele"], 11, m)
            self.ombro[lado], self.cotovelo[lado], self.mao[lado] = o, k, m
        self.pivos = {"quadril": self.quadril, "pescoco": self.pescoco, **{f"ombro_{l}": o for l, o in self.ombro.items()},
                      **{f"cotovelo_{l}": o for l, o in self.cotovelo.items()},
                      **{f"coxa_{l}": o for l, o in self.coxa.items()}, **{f"joelho_{l}": o for l, o in self.joelho.items()},
                      **{f"sobrancelha_{l}": o for l, o in (("e", self.sobrancelhas[-1]), ("d", self.sobrancelhas[1]))}}
        for nome_ in self.pivos:
            self.ang[nome_] = 0.0
        self.olho_atual, self.boca_atual = None, None
        self.segurando = {}
        self.pos = (x, 0.0)
        self._descanso(1)
        self.rosto(0.0, "aberto", "sorriso")
        self.base_boca = "sorriso"
        self.ocupado = []       # intervalos com o rosto controlado por uma ação (a fala não mexe na boca)

    # ------------------------------------------------------------------ desenho do rosto
    def _olho_ponto(self, g, sx):
        P.peca(f"olho_{sx}", P.elipse(0.024, 0.03, 20, sx * 0.075, self.cz + 0.025), "#231f1c", 8, g, contorno=False)
        P.peca(f"brilho_{sx}", P.circulo(0.008, 10, sx * 0.075 + 0.008, self.cz + 0.037), "#ffffff", 8.1, g, contorno=False)

    def _olho_fechado(self, g, sx):
        P.peca(f"olhof_{sx}", P.traco(P.arco(0.03, 200, 340, 8, sx * 0.075, self.cz + 0.04), 0.014), "#231f1c", 8, g, contorno=False)

    def _olho_feliz(self, g, sx):
        P.peca(f"olhoh_{sx}", P.traco(P.arco(0.03, 20, 160, 8, sx * 0.075, self.cz + 0.005), 0.014), "#231f1c", 8, g, contorno=False)

    def _olho_susto(self, g, sx):
        P.peca(f"olhos_b_{sx}", P.circulo(0.045, 24, sx * 0.078, self.cz + 0.03), "#ffffff", 7.8, g, espessura=0.008)
        P.peca(f"olhos_p_{sx}", P.circulo(0.016, 14, sx * 0.078, self.cz + 0.03), "#231f1c", 8, g, contorno=False)

    # ------------------------------------------------------------------ rosto
    def rosto(self, t, olhos=None, boca=None):
        """Troca olhos e/ou boca no instante t (degrau)."""
        f = self.T.F(max(0.0, t))
        if olhos and olhos != self.olho_atual:
            for nome_, g in self.olhos.items():
                P.visivel(g, f, nome_ == olhos)
            self.olho_atual = olhos
        if boca and boca != self.boca_atual:
            for nome_, g in self.bocas.items():
                P.visivel(g, f, nome_ == boca)
            self.boca_atual = boca

    def sobrancelha(self, t0, t1, graus):
        """Sobrancelhas inclinadas: + = brava (pontas internas para baixo), − = preocupada."""
        self.ir(t0, t1, sobrancelha_e=-graus, sobrancelha_d=graus)

    # ------------------------------------------------------------------ pose
    def _rot(self, nome_, graus, f, interp="BEZIER"):
        P.chave(self.pivos[nome_], "rotation_euler", f, -math.radians(graus), 1, interp)

    def _descanso(self, f):
        for nome_ in self.pivos:
            self._rot(nome_, 0.0, f)
        P.chave(self.raiz, "location", f, (self.pos[0], self.raiz.location.y, self.pos[1]))
        self.ang = {k: 0.0 for k in self.pivos}

    def ir(self, t0, t1, interp="BEZIER", **graus):
        """Dos ângulos atuais (segura até t0) aos novos em t1. Ex.: ir(1.0, 1.3, ombro_d=120, cotovelo_d=40)."""
        f0, f1 = self.T.F(max(0.0, t0)), self.T.F(max(0.0, t1))
        f1 = max(f1, f0 + 1)
        antes = {l: self.ang[f"ombro_{l}"] + self.ang[f"cotovelo_{l}"] for l in self.segurando}
        for nome_, g in graus.items():
            self._rot(nome_, self.ang[nome_], f0, interp)
            self._rot(nome_, g, f1, interp)
            self.ang[nome_] = g
        for l, ob in self.segurando.items():      # o que está na mão fica em pé enquanto o braço gira
            depois = self.ang[f"ombro_{l}"] + self.ang[f"cotovelo_{l}"]
            if depois != antes[l]:
                P.chave(ob, "rotation_euler", f0, math.radians(antes[l]), 1, interp)
                P.chave(ob, "rotation_euler", f1, math.radians(depois), 1, interp)
        return t1

    def mover(self, t0, t1, x=None, z=None):
        """Desliza a raiz (entrar em cena, pular)."""
        f0, f1 = self.T.F(max(0.0, t0)), self.T.F(max(0.0, t1))
        P.chave(self.raiz, "location", f0, (self.pos[0], self.raiz.location.y, self.pos[1]))
        self.pos = (self.pos[0] if x is None else x, self.pos[1] if z is None else z)
        P.chave(self.raiz, "location", max(f1, f0 + 1), (self.pos[0], self.raiz.location.y, self.pos[1]))
        return t1

    def pulo(self, t, altura=0.12, dur=0.36):
        self.mover(t, t + dur / 2, z=altura)
        return self.mover(t + dur / 2, t + dur, z=0.0)

    def repouso(self, t0, t1):
        return self.ir(t0, t1, **{k: 0.0 for k in self.pivos})

    @staticmethod
    def abrir(lado, graus):
        """Ângulo de abrir o braço para fora (direita da tela = +)."""
        return graus if lado == "d" else -graus

    def ik(self, lado, alvo):
        """Ângulos (ombro, cotovelo) para a mão chegar em `alvo` (x, z no espaço do quadril). Cotovelo para fora."""
        ox, oz = (-OMBRO[0] if lado == "e" else OMBRO[0]), OMBRO[1]
        dx, dz = alvo[0] - ox, alvo[1] - oz
        a, b = BRACO, ANTEBRACO + 0.02
        d = min(math.hypot(dx, dz), a + b - 1e-3)
        d = max(d, abs(a - b) + 1e-3)
        cos_c = (a * a + b * b - d * d) / (2 * a * b)
        cotovelo = 180 - math.degrees(math.acos(max(-1, min(1, cos_c))))
        cos_o = (a * a + d * d - b * b) / (2 * a * d)
        base = math.degrees(math.atan2(dz, dx)) + 90          # 0 = apontando para baixo
        dobra = math.degrees(math.acos(max(-1, min(1, cos_o))))
        if lado == "d":     # cotovelo para fora (direita): ombro gira a mais, cotovelo volta
            return base - dobra, cotovelo
        return base + dobra, -cotovelo

    def mao_em(self, lado, t0, t1, alvo):
        """Mão em `alvo` (x, z no espaço do quadril), por IK de dois ossos."""
        o, c = self.ik(lado, alvo)
        return self.ir(t0, t1, **{f"ombro_{lado}": o, f"cotovelo_{lado}": c})

    def segurar(self, lado, ob):
        """`ob` (filho da mão) passa a ficar sempre em pé, compensando a rotação do braço em toda pose seguinte."""
        self.segurando[lado] = ob

    def mundo_para_quadril(self, x, z):
        return (x - self.pos[0], z - QUADRIL_Z - self.pos[1])

    def centro_rosto(self):
        """(x, z) do centro do rosto no mundo, em pé e parado (para enquadrar)."""
        return (self.pos[0], QUADRIL_Z + PESCOCO_Z + self.cz)

    def objetos_rosto(self):
        return [self.cabeca]

    # ------------------------------------------------------------------ fala e vida
    def falar(self, palavras, atraso):
        """Boca abre e fecha nas palavras (fora dos trechos em que uma ação manda no rosto)."""
        livre = lambda t: not any(a <= t <= b for a, b in self.ocupado)  # noqa: E731
        for w in palavras:
            t0, t1 = w["inicio"] + atraso, w["fim"] + atraso
            if not livre(t0):
                continue
            meio = (t0 + t1) / 2
            for nome_, quando in (("aberta", t0), (self.base_boca, meio)):
                f = self.T.F(quando)
                for n_, g in self.bocas.items():
                    P.visivel(g, f, n_ == nome_)
            if t1 - t0 > 0.35:
                f = self.T.F(meio + (t1 - meio) / 2)
                for n_, g in self.bocas.items():
                    P.visivel(g, f, n_ == "aberta")
                f = self.T.F(t1)
                for n_, g in self.bocas.items():
                    P.visivel(g, f, n_ == self.base_boca)

    def piscar(self, de=1.6, ate=None, a_cada=3.1):
        livre = lambda t: not any(a - 0.1 <= t <= b + 0.1 for a, b in self.ocupado)  # noqa: E731
        t = de
        ate = ate or self.T.fim - 0.3
        while t < ate:
            if livre(t) and livre(t + 0.12):
                for nome_, quando in (("fechado", t), ("aberto", t + 0.12)):
                    f = self.T.F(quando)
                    for n_, g in self.olhos.items():
                        P.visivel(g, f, n_ == nome_)
            t += a_cada + (0.7 if int(t) % 2 else -0.4)

    def respirar(self, de=0.0, ate=None, periodo=2.6, graus=1.2):
        """Balanço leve do tronco nos trechos sem ação (o boneco não fica duro nos planos longos). Chamar por último:
        escreve chaves diretas no quadril, só nos intervalos livres (as ações terminam em repouso)."""
        ate = ate or self.T.fim
        livre = lambda t: not any(a - 0.3 <= t <= b + 0.3 for a, b in self.ocupado)  # noqa: E731
        t, s = de, 1
        while t < ate:
            if livre(t):
                self._rot("quadril", s * graus, self.T.F(t))
            t += periodo / 2
            s = -s
