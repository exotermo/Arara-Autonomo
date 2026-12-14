"""Personagem cartoon da v3 como componente (v3/cena.py, linhas 631–950 e 998–1200).

    from estudio import materiais, personagem
    M = materiais.paleta()
    p = personagem.Personagem(M, tempo, raiz=(0, 0.6, 0))
    p.expressao(1.2, "sorriso", (0.02, 6), p.ABERTO)
    p.alvo("d", 1.5, 0.3, -0.2, 1.0)        # alvo IK da mão direita, no espaço da raiz

Hierarquia: raiz (empty; pode transladar e girar) -> pernas/pés + quadril (pivô de
inclinação e squash) -> tronco, braços (armature com IK de 2 ossos), pescoço -> cabeça.
Alvos e polos de IK são filhos da raiz, então acompanham o corpo quando a raiz gira
(ex.: personagem deitado).
"""
import math

import bpy
from mathutils import Vector

from .base import (apaga, bevel, caixa_redonda, empty, key, lagrima, link_new, loc, prim, rot, scl,
                   smooth, subsurf)

# u em [-1, 1] -> (x, topo, base) em metros, relativos ao centro da boca
FORMAS_BASE = {
    "neutra":  lambda u: (0.042 * u, 0.006 * u * u + 0.0018, 0.006 * u * u - 0.0018),
    "sorriso": lambda u: (0.06 * u, 0.016 * u * u - 0.004, 0.016 * u * u - 0.004 - 0.03 * (1 - u * u) ** 0.8),
    "O":       lambda u: (0.026 * u, 0.02 * (1 - u * u) ** 0.5, -0.032 * (1 - u * u) ** 0.5),
    "grito":   lambda u: (0.055 * u, 0.018 * (1 - u ** 4) ** 0.5, -0.06 * (1 - u ** 4) ** 0.5),
    "malicia": lambda u: (0.045 * u, 0.012 * (u + 1) ** 2 / 4 + 0.004 * u * u + 0.0015,
                          0.012 * (u + 1) ** 2 / 4 + 0.004 * u * u - 0.004 * (1 - u * u) - 0.0015),
    "ops":     lambda u: (0.05 * u, -0.004 * u * u + 0.003 * math.sin(3 * math.pi * u) + 0.008,
                          -0.004 * u * u + 0.003 * math.sin(3 * math.pi * u) - 0.008),
    # novas (episódio 01): bocejo e careta de dor
    "bocejo":  lambda u: (0.034 * u, 0.026 * (1 - u * u) ** 0.6, -0.05 * (1 - u * u) ** 0.6),
    "dor":     lambda u: (0.058 * u, -0.006 * u * u + 0.006 + 0.004 * math.cos(4 * math.pi * u),
                          -0.006 * u * u - 0.008 - 0.004 * math.cos(4 * math.pi * u)),
}

# visemas (fala): somados à forma da emoção; nomes com prefixo "v_" (expressao() não mexe neles)
VISEMAS = {
    "v_A": lambda u: (0.044 * u, 0.012 * (1 - u * u) ** 0.5, -0.042 * (1 - u * u) ** 0.6),
    "v_E": lambda u: (0.054 * u, 0.008 * (1 - u * u) ** 0.5, -0.024 * (1 - u * u) ** 0.6),
    "v_I": lambda u: (0.058 * u, 0.005 * (1 - u * u) ** 0.5 + 0.0015, -0.012 * (1 - u * u) ** 0.6 - 0.0015),
    "v_O": lambda u: (0.028 * u, 0.017 * (1 - u * u) ** 0.5, -0.032 * (1 - u * u) ** 0.5),
    "v_U": lambda u: (0.019 * u, 0.01 * (1 - u * u) ** 0.5 + 0.001, -0.017 * (1 - u * u) ** 0.5 - 0.001),
    "v_M": lambda u: (0.04 * u, 0.004 * u * u + 0.0006, 0.004 * u * u - 0.0006),
    "v_F": lambda u: (0.046 * u, 0.004 * u * u + 0.004, 0.004 * u * u - 0.007),
}

RELAX = (35, 35, 40, 45)
GRIP = (55, 60, 65, 70)


class Personagem:
    ABERTO, SONOLENTO, ARREGALADO, FECHADO = -62.0, -25.0, -88.0, 12.0
    RX, RY, RZ = 0.2, 0.185, 0.205
    OLHO_X, OLHO_Z, OLHO_R = 0.072, 0.035, 0.047
    BOCA_Z, BOCA_ESC = -0.1, 1.35
    OMBRO = 0.45
    L_BRACO, L_ANTE, L_MAO = 0.25, 0.24, 0.075
    QUADRIL_Z = 0.74

    def __init__(self, M, tempo, raiz=(0.0, 0.0, 0.0), nome="personagem", capuz=True, bolso=True,
                 calcados="tenis", pernas=True, rig="completo", figurino=None, avental=False):
        """rig="completo": coluna, cotovelos, punhos, joelhos e dedos com ossos (rig_corpo.py);
        rig="classico": o boneco da v3 (só braços com IK), usado na regressão.

        figurino: nome em figurinos.FIGURINOS (manga, perna, gola, calçado, extras); substitui
        capuz/bolso/calcados. Os materiais vêm de figurinos.vestir(M, nome) (chamado aqui se faltar).
        avental=True: camada por cima (só no rig completo)."""
        self.M, self.t, self.F = M, tempo, tempo.F
        self.nome = nome
        self.RAIZ0 = Vector(raiz)
        self.raiz = empty(nome, self.RAIZ0)
        if figurino:
            from . import figurinos
            fig = figurinos.ficha(figurino)
            if M.get("_figurino") != figurino:
                figurinos.vestir(M, figurino, avental)
                M["_figurino"] = figurino
            elif avental and "avental" not in M:
                figurinos.vestir(M, figurino, avental)
            capuz, calcados = fig["gola"] == "capuz", fig["calcado"]
            bolso = "bolso" in fig["extras"]
            self.gola, self.manga_tipo, self.perna_tipo = fig["gola"], fig["manga"], fig["perna"]
            self.extras = set(fig["extras"])
        else:
            self.gola = "capuz" if capuz else "redonda"
            self.manga_tipo, self.perna_tipo = "longa", "calca"
            self.extras = ({"bolso"} if bolso else set()) | (set() if capuz else {"botoes"})
        self.figurino, self.avental = figurino, avental
        self._corpo(capuz, bolso, calcados, pernas)
        self._cabeca()
        self._boca()
        self._suor()
        self._bracos()
        self.rig_tipo = rig
        if rig == "completo":
            from . import rig_corpo
            rig_corpo.aplicar(self)
        # centro da cabeça no espaço da raiz (corpo ereto)
        self.CAB = Vector((0, 0, self.QUADRIL_Z + 0.53 + 0.2))

    # ------------------------------------------------------------------ construção
    def _corpo(self, capuz, bolso, calcados, pernas):
        M, raiz = self.M, self.raiz
        self.pernas = []
        if pernas:
            for s in (-1, 1):
                self.pernas.append(prim("cone", f"perna_{s}", M["calca"], (0.095 * s, 0, 0.42), (1, 1, 1),
                                        parent=raiz, radius1=0.07, radius2=0.09, depth=0.62))
                prim("torus", f"barra_{s}", M["calca"], (0.095 * s, 0, 0.13), (1, 1, 0.8), parent=raiz,
                     major_radius=0.07, minor_radius=0.012)
                if calcados == "tenis":
                    bevel(prim("sphere", f"tenis_{s}", M["tenis"], (0.1 * s, -0.05, 0.065), (0.075, 0.14, 0.06),
                               parent=raiz), 0.01)
                    prim("sphere", f"sola_{s}", M["sola"], (0.1 * s, -0.05, 0.018), (0.08, 0.148, 0.02),
                         parent=raiz, pre=caixa_redonda(0.4, 1.0, 0.0))
                    prim("sphere", f"faixa_tenis_{s}", M["tenis_cor"], (0.1 * s + 0.07 * s, -0.04, 0.07),
                         (0.008, 0.08, 0.025), parent=raiz)
                elif calcados == "sapato":
                    bevel(prim("sphere", f"sapato_{s}", M["sapato"], (0.1 * s, -0.05, 0.06), (0.07, 0.14, 0.055),
                               parent=raiz, pre=caixa_redonda(0.6, 0.8, 0.0)), 0.008)
                    prim("sphere", f"sola_{s}", M["cabelo"], (0.1 * s, -0.05, 0.014), (0.074, 0.145, 0.016),
                         parent=raiz, pre=caixa_redonda(0.4, 1.0, 0.0))
                elif calcados == "chinelo":   # pé de pele, sola e tira em V
                    prim("sphere", f"pe_{s}", M["pele"], (0.1 * s, -0.04, 0.055), (0.062, 0.125, 0.045), parent=raiz)
                    prim("sphere", f"sola_{s}", M["chinelo"], (0.1 * s, -0.045, 0.01), (0.074, 0.15, 0.012),
                         parent=raiz, pre=caixa_redonda(0.4, 1.0, 0.0))
                    for k, sx in enumerate((-1, 1)):
                        t = prim("cyl", f"chinelo_tira_{k}_{s}", M["chinelo_tira"],
                                 (0.1 * s + 0.032 * sx, -0.075, 0.07), (0.007, 0.007, 0.055), parent=raiz,
                                 rotation=(70, 0, 40 * sx), vertices=10)
                        t.name = f"tira_{k}_{s}"
                else:   # meias (material "meia" ou calça)
                    prim("sphere", f"pe_{s}", M.get("meia", M["calca"]), (0.1 * s, -0.04, 0.06),
                         (0.068, 0.13, 0.055), parent=raiz)
            prim("sphere", "quadril_calca", M["calca"], (0, 0, 0.7), (0.175, 0.13, 0.1), parent=raiz)
        self.quadril = q = empty("quadril", (0, 0, self.QUADRIL_Z), parent=raiz)
        self.tronco = prim("sphere", "moletom", M["moletom"], (0, 0, 0.25), (0.205, 0.145, 0.29), parent=q,
                           pre=caixa_redonda())
        prim("sphere", "barra_moletom", M["moletom_escuro"], (0, 0, -0.02), (0.188, 0.135, 0.035), parent=q,
             pre=caixa_redonda(0.5, 0.9, 0.0))
        if bolso:
            bevel(prim("cube", "bolso", M["moletom_escuro"], (0, -0.142, 0.09), (0.11, 0.012, 0.06), parent=q), 0.012)
        if capuz:
            c = prim("torus", "capuz", M["moletom_escuro"], (0, 0.03, 0.5), (1.0, 0.9, 1.5), parent=q,
                     major_radius=0.105, minor_radius=0.045)
            c.rotation_euler.x = math.radians(-15)
            prim("sphere", "capuz_costas", M["moletom"], (0, 0.13, 0.46), (0.13, 0.06, 0.1), parent=q)
            for s in (-1, 1):
                prim("cyl", f"cordao_{s}", M["cordao"], (0.04 * s, -0.16, 0.38), (0.006, 0.006, 0.07), parent=q,
                     rotation=(-12, 0, 0), vertices=10)
                prim("cyl", f"ponteira_{s}", M["metal"], (0.04 * s, -0.172, 0.31), (0.008, 0.008, 0.014),
                     parent=q, vertices=10)
        elif self.gola == "colarinho":   # camisa social: colarinho em duas abas + gravata
            prim("torus", "gola", M["moletom_escuro"], (0, -0.01, 0.5), (1.0, 0.85, 1.0), parent=q,
                 major_radius=0.07, minor_radius=0.018)
            for s in (-1, 1):
                aba = prim("cube", f"colarinho_{s}", M["moletom"], (0.035 * s, -0.085, 0.475), (0.04, 0.006, 0.026),
                           parent=q, rotation=(-35, 0, -30 * s))
                bevel(aba, 0.004)
            if "gravata" in self.extras:
                prim("sphere", "gravata_no", M["gravata"], (0, -0.112, 0.47), (0.02, 0.012, 0.02), parent=q)
                prim("cone", "gravata", M["gravata"], (0, -0.148, 0.3), (1.0, 0.25, 1.0), parent=q,
                     radius1=0.04, radius2=0.012, depth=0.32, vertices=4, rotation=(-6, 0, 45))
        elif self.gola == "careca":     # camiseta: gola canelada simples
            prim("torus", "gola", M["moletom_escuro"], (0, -0.01, 0.5), (1.0, 0.85, 1.0), parent=q,
                 major_radius=0.072, minor_radius=0.014)
        else:   # gola redonda com botões (pijama)
            prim("torus", "gola", M["moletom_escuro"], (0, -0.01, 0.5), (1.0, 0.85, 1.0), parent=q,
                 major_radius=0.075, minor_radius=0.02)
        if self.gola in ("redonda", "colarinho") and "botoes" in self.extras:
            for k in range(3):
                prim("cyl", f"botao_{k}", M["cordao"], (0, -0.152 + 0.004 * k, 0.39 - 0.1 * k),
                     (0.012 if self.gola == "redonda" else 0.008,) * 2 + (0.004,), rotation=(90, 0, 0),
                     parent=q, vertices=16)
        prim("cyl", "pescoco", M["pele"], (0, 0, 0.52), (0.058, 0.058, 0.06), parent=q)

    def superficie_y(self, x, z, folga=0.0025):
        """y (negativo, frente) na superfície do crânio elipsoidal."""
        t = 1 - (x / self.RX) ** 2 - (z / self.RZ) ** 2
        return -self.RY * math.sqrt(max(t, 0.0)) - folga

    def _cabeca(self):
        M, RX, RY, RZ = self.M, self.RX, self.RY, self.RZ
        self.pescoco = empty("pescoco_pivo", (0, 0, 0.53), parent=self.quadril)
        self.cabeca = cab = empty("cabeca", (0, 0, 0.2), parent=self.pescoco)
        self.cranio = prim("sphere", "cranio", M["pele"], (0, 0, 0), (RX, RY, RZ), parent=cab, segments=48,
                           ring_count=24)
        for s in (-1, 1):
            prim("sphere", f"orelha_{s}", M["pele"], (0.195 * s, 0.01, -0.005), (0.03, 0.04, 0.055), parent=cab)
            prim("sphere", f"bochecha_{s}", M["bochecha"], (0.12 * s, -0.135, -0.07), (0.04, 0.01, 0.025),
                 parent=cab, rotation=(0, 0, 35 * s))
        prim("sphere", "nariz", M["pele"], (0, self.superficie_y(0, -0.035) + 0.005, -0.035), (0.03, 0.032, 0.027),
             parent=cab)
        cal = prim("sphere", "cabelo_calota", M["cabelo"], (0, 0.015, 0.035), (RX * 1.06, RY * 1.08, RZ * 1.02),
                   parent=cab, segments=48, ring_count=24,
                   pre=apaga(lambda c: c.z < 0.05 + 0.6 * max(0.0, -c.y) or c.z < -0.25))
        cal.modifiers.new("espessura", "SOLIDIFY").thickness = 0.015
        subsurf(cal, 1)
        for i, (x, ang, comp) in enumerate(((-0.08, -20, 0.13), (-0.02, -5, 0.16), (0.05, 12, 0.15),
                                            (0.11, 28, 0.11))):
            mecha = prim("cone", f"mecha_{i}", M["cabelo"], (x, -0.08, 0.205), (1, 1, 1), parent=cab,
                         radius1=0.055, radius2=0.004, depth=comp, vertices=24)
            mecha.rotation_euler = (math.radians(-75), math.radians(ang), 0)
            mecha.scale = (1.0, 0.6, 1.0)
        for s in (-1, 1):
            prim("sphere", f"costeleta_{s}", M["cabelo"], (0.185 * s, -0.03, 0.03), (0.025, 0.04, 0.06), parent=cab)

        self.olhos, self.olhares, self.palpebras, self.sobrancelhas = [], [], [], []
        X, Z, R = self.OLHO_X, self.OLHO_Z, self.OLHO_R
        for s in (-1, 1):
            cy = self.superficie_y(X, Z) + R * 0.55
            centro = empty(f"olho_c_{s}", (X * s, cy, Z), parent=cab)
            prim("sphere", f"esclera_{s}", M["olho"], (0, 0, 0), (R, R * 0.95, R * 1.07), parent=centro)
            olhar = empty(f"olhar_{s}", (0, 0, 0), parent=centro)
            prim("sphere", f"iris_{s}", M["iris"], (0, -R * 0.86, 0), (0.024, 0.012, 0.027), parent=olhar)
            prim("sphere", f"pupila_{s}", M["pupila"], (0, -R * 0.99, 0), (0.014, 0.0065, 0.016), parent=olhar)
            prim("sphere", f"brilho_{s}", M["brilho"], (0.009, -R * 1.13, 0.012), (0.006, 0.003, 0.006),
                 parent=centro, segments=12, ring_count=6)
            pal = prim("sphere", f"palpebra_{s}", M["pele"], (0, 0, 0), (R * 1.05, R * 1.13, R * 1.13),
                       parent=centro, segments=32, ring_count=16, pre=apaga(lambda c: c.z < -0.02))
            pal.modifiers.new("espessura", "SOLIDIFY").thickness = 0.004
            sob = prim("sphere", f"sobrancelha_{s}", M["cabelo"], (X * s, self.superficie_y(X, 0.11) + 0.002, 0.11),
                       (0.045, 0.014, 0.013), parent=cab)
            self.olhos.append(centro)
            self.olhares.append(olhar)
            self.palpebras.append(pal)
            self.sobrancelhas.append(sob)

    def _tira_boca(self, nome, mat, recorte, avanco):
        FORMAS = {k: (lambda f: (lambda u: tuple(c * self.BOCA_ESC for c in f(u))))(f)
                  for k, f in {**FORMAS_BASE, **VISEMAS}.items()}
        K = 32
        us = [-1 + 2 * i / (K - 1) for i in range(K)]

        def pontos(forma):
            pts = []
            for u in us:
                x, t, b = FORMAS[forma](u)
                t, b = recorte(t, b)
                for z in (t, b):
                    zz = self.BOCA_Z + z
                    pts.append(Vector((x, self.superficie_y(x, zz) - avanco, zz)))
            return pts

        me = bpy.data.meshes.new(nome)
        faces = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(K - 1)]
        me.from_pydata([tuple(p) for p in pontos("neutra")], [], faces)
        o = link_new(nome, me, self.cabeca)
        o.data.materials.append(mat)
        smooth(o)
        o.shape_key_add(name="Basis")
        for forma in [*FORMAS_BASE, *VISEMAS]:
            if forma == "neutra":
                continue
            sk = o.shape_key_add(name=forma)
            sk.value = 0.0          # no Blender 5.x a chave nova nasce com valor 1
            for i, p in enumerate(pontos(forma)):
                sk.data[i].co = p
        return o

    def _boca(self):
        M = self.M
        self.boca_partes = [
            self._tira_boca("boca_interior", M["boca"], lambda t, b: (t, b), 0.0),
            self._tira_boca("boca_dentes", M["dentes"], lambda t, b: (t, t - min(0.32 * (t - b), 0.011)), 0.0008),
            self._tira_boca("boca_lingua", M["lingua"], lambda t, b: (b + min(0.3 * (t - b), 0.013), b), 0.0008),
        ]

    def _suor(self):
        self.gotas = []
        for i, s in enumerate((-1, 1, -1)):
            g = prim("sphere", f"suor_{i}", self.M["agua"], (0.17 * s, -0.08, 0.12), (0.001,) * 3,
                     parent=self.cabeca, segments=16, ring_count=10, pre=lagrima, aplicar=False)
            self.gotas.append((g, s))

    def _bracos(self):
        M, q = self.M, self.quadril
        arm = bpy.data.armatures.new("rig_bracos")
        self.rig = rig = link_new("rig_bracos", arm, q)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        for lado, s in (("e", -1), ("d", 1)):
            x0 = 0.19 * s
            pts = [x0, x0 + self.L_BRACO * s, x0 + (self.L_BRACO + self.L_ANTE) * s,
                   x0 + (self.L_BRACO + self.L_ANTE + self.L_MAO) * s]
            pai = None
            for nome, a, b in (("braco", pts[0], pts[1]), ("ante", pts[1], pts[2]), ("mao", pts[2], pts[3])):
                eb = arm.edit_bones.new(f"{nome}_{lado}")
                eb.head = (a, 0, self.OMBRO)
                eb.tail = (b, 0, self.OMBRO)
                eb.roll = 0
                if pai:
                    eb.parent = pai
                    eb.use_connect = True
                pai = eb
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.context.view_layer.update()

        self.alvos, self.polos, self.dedos, self.miras = {}, {}, {}, {}
        for lado, s in (("e", -1), ("d", 1)):
            self._manga(lado, s)
            self._peca_osso("torus", f"punho_{lado}", M["moletom_escuro"], f"ante_{lado}", (0, -0.018, 0),
                            (1, 1, 1.6), (90, 0, 0), major_radius=0.043, minor_radius=0.009)
            prim("sphere", f"ombro_{lado}", M["moletom"], (0.19 * s, 0, self.OMBRO), (0.07, 0.07, 0.07), parent=q)
            self._peca_osso("sphere", f"palma_{lado}", M["pele"], f"mao_{lado}", (0, -0.035, 0), (0.042, 0.048, 0.02))
            frente = -1 if s < 0 else 1
            self.dedos[lado] = []
            for k, dx in enumerate((0.027, 0.009, -0.009, -0.027)):
                comp = (0.032, 0.036, 0.034, 0.026)[k]
                p1 = empty(f"dedo_{lado}_{k}", (0, 0, 0))
                self._no_osso(p1, f"mao_{lado}")
                p1.location = (dx * frente, -0.005, 0)
                p1.rotation_mode = "XYZ"
                prim("cyl", f"falange1_{lado}_{k}", M["pele"], (0, comp / 2, 0), (0.0115, 0.0115, comp / 2 + 0.004),
                     rotation=(-90, 0, 0), parent=p1, vertices=14)
                prim("sphere", f"junta_{lado}_{k}", M["pele"], (0, comp, 0), (0.0115,) * 3, parent=p1,
                     segments=14, ring_count=8)
                p2 = empty(f"dedo2_{lado}_{k}", (0, comp, 0), parent=p1)
                p2.rotation_mode = "XYZ"
                prim("cyl", f"falange2_{lado}_{k}", M["pele"], (0, comp * 0.4, 0), (0.011, 0.011, comp * 0.42),
                     rotation=(-90, 0, 0), parent=p2, vertices=14)
                prim("sphere", f"ponta_{lado}_{k}", M["pele"], (0, comp * 0.82, 0), (0.011,) * 3, parent=p2,
                     segments=14, ring_count=8)
                self.dedos[lado].append((p1, p2))
            pol = empty(f"polegar_{lado}", (0, 0, 0))
            self._no_osso(pol, f"mao_{lado}")
            pol.location = (0.036 * frente, -0.05, -0.006)
            pol.rotation_mode = "XYZ"
            pol.rotation_euler = (0, 0, math.radians(-35 * frente))
            prim("cyl", f"polegar_m_{lado}", M["pele"], (0, 0.02, 0), (0.013, 0.013, 0.024), rotation=(-90, 0, 0),
                 parent=pol, vertices=14)
            prim("sphere", f"polegar_p_{lado}", M["pele"], (0, 0.043, 0), (0.013,) * 3, parent=pol)
            self.dedos[lado].append((pol, None))

            alvo = empty(f"alvo_mao_{lado}", (0.3 * s, -0.05, 0.75), parent=self.raiz)
            polo = empty(f"polo_cotovelo_{lado}", (0.6 * s, 0.35, 0.45), parent=q)
            pb = rig.pose.bones[f"ante_{lado}"]
            ik = pb.constraints.new("IK")
            ik.target = alvo
            ik.pole_target = polo
            ik.pole_angle = math.radians(-90)
            ik.chain_count = 2
            self.alvos[lado], self.polos[lado] = alvo, polo
            rig.pose.bones[f"mao_{lado}"].rotation_mode = "XYZ"
            mira_e = empty(f"mira_mao_{lado}", (0.5 * s, -0.4, 0.8), parent=self.raiz)
            dt = rig.pose.bones[f"mao_{lado}"].constraints.new("DAMPED_TRACK")
            dt.target = mira_e
            dt.track_axis = "TRACK_Y"
            dt.influence = 0.0
            self.miras[lado] = (mira_e, dt)

    def _no_osso(self, obj, osso):
        obj.parent = self.rig
        obj.parent_type = "BONE"
        obj.parent_bone = osso
        return obj

    def _peca_osso(self, kind, nome, mat, osso, local, escala, rotacao=(0, 0, 0), **kw):
        o = prim(kind, nome, mat, (0, 0, 0), escala, rotacao, **kw)
        self._no_osso(o, osso)
        o.location = local
        return o

    def _manga(self, lado, s):
        """Manga única (tubo) com pesos suaves no cotovelo: dobra sem emendas."""
        x0, xc = 0.17, 0.19 + self.L_BRACO
        x1 = 0.19 + self.L_BRACO + self.L_ANTE - 0.012
        aneis, lados = 36, 24
        verts, faces, pesos = [], [], []
        for i in range(aneis):
            x = x0 + (x1 - x0) * i / (aneis - 1)
            r = 0.064 - 0.008 * (x - x0) / (xc - x0) if x < xc else 0.056 - 0.01 * (x - xc) / (x1 - xc)
            r *= 1 + 0.05 * math.exp(-((x - xc) / 0.03) ** 2)
            w = min(1.0, max(0.0, (x - (xc - 0.045)) / 0.09))
            for j in range(lados):
                a = j / lados * math.tau
                verts.append((x * s, r * math.cos(a), self.OMBRO + r * math.sin(a)))
                pesos.append(w)
        for i in range(aneis - 1):
            for j in range(lados):
                a, b = i * lados + j, i * lados + (j + 1) % lados
                faces.append((a, b, b + lados, a + lados) if s > 0 else (a + lados, b + lados, b, a))
        me = bpy.data.meshes.new(f"manga_{lado}")
        me.from_pydata(verts, [], faces)
        o = link_new(f"manga_{lado}", me, self.quadril)
        o.data.materials.append(self.M["moletom"])
        smooth(o)
        gb, ga = o.vertex_groups.new(name=f"braco_{lado}"), o.vertex_groups.new(name=f"ante_{lado}")
        for k, w in enumerate(pesos):
            if w < 1:
                gb.add([k], 1 - w, "REPLACE")
            if w > 0:
                ga.add([k], w, "REPLACE")
        o.modifiers.new("rig", "ARMATURE").object = self.rig
        subsurf(o, 1)
        return o

    # ------------------------------------------------------------------ animação (tempos em segundos)
    def expressao(self, seg, boca=None, sob=(0.0, 0.0), palp=-62.0, olho=1.0, peso=1.0):
        """boca: shape key (None = neutra); sob = (altura, inclinação°); palp = rotação da pálpebra.
        Não mexe nos visemas da fala (animacao.base.fala), que somam por cima."""
        fr = self.F(seg)
        for parte in self.boca_partes:
            for kb in parte.data.shape_keys.key_blocks[1:]:
                if kb.name.startswith("v_"):
                    continue
                kb.value = peso if kb.name == boca else 0.0
                kb.keyframe_insert("value", frame=fr)
        for so, s in zip(self.sobrancelhas, (-1, 1)):
            so.location.z = 0.11 + sob[0]
            so.location.y = self.superficie_y(self.OLHO_X, 0.11 + sob[0]) + 0.002
            so.rotation_euler = (0, math.radians(-sob[1] * s), 0)
            so.keyframe_insert("location", frame=fr)
            so.keyframe_insert("rotation_euler", frame=fr)
        for p in self.palpebras:
            rot(p, fr, palp)
        for o in self.olhos:
            scl(o, fr, olho)

    def olhar(self, seg, x=0.0, z=0.0):
        """x>0 olha para a direita da tela, z>0 para cima (graus)."""
        for o in self.olhares:
            rot(o, self.F(seg), z, 0, -x)

    def piscar(self, seg, aberta):
        fr = self.F(seg)
        for p in self.palpebras:
            rot(p, fr - 2, aberta)
            rot(p, fr, self.FECHADO)
            rot(p, fr + 3, aberta)

    def palpebra(self, seg, valor):
        for p in self.palpebras:
            rot(p, self.F(seg), valor)

    def suar(self, instantes):
        for k, (g, s) in enumerate(self.gotas):
            for t in instantes:
                a = self.F(t) + 2 * k
                scl(g, a - 1, 0.001)
                loc(g, a - 1, 0.17 * s, -0.08, 0.12)
                scl(g, a, 0.014, 0.014, 0.018)
                loc(g, a + 8, 0.34 * s, -0.12, 0.3)
                scl(g, a + 9, 0.001)

    def alvo(self, lado, seg, x, y, z, livre=False):
        """Alvo da mão no espaço da raiz. Por padrão a mão não entra no tronco nem na cabeça (ela encosta na
        superfície): sem isso o IK leva o braço para dentro do moletom. livre=True desliga (caso raro)."""
        if not livre:
            from .animacao import logica
            x, y, z, ajustado = logica.afastar_do_corpo(lado, x, y, z)
            if ajustado:
                self.ajustes_mao = getattr(self, "ajustes_mao", 0) + 1
            # Mão na frente do peito, perto do meio: o cotovelo abre para fora (senão o antebraço atravessa a barriga).
            # Quem chama p.polo() depois, no mesmo instante, decide (parado, maos(polo=...), mostrar_produto).
            auto = getattr(self, "_polo_auto", {})
            polo = logica.polo_para_mao(lado, x, y, z)
            if polo is not None or auto.get(lado):
                from .animacao.poses import POLO_PARADO
                sx = -1 if lado == "e" else 1
                self.polo(lado, seg, *(polo or (POLO_PARADO[0] * sx, POLO_PARADO[1], POLO_PARADO[2])))
                auto[lado] = polo is not None
                self._polo_auto = auto
        loc(self.alvos[lado], self.F(seg), x, y, z)

    def polo(self, lado, seg, x, y, z):
        loc(self.polos[lado], self.F(seg), x, y, z)

    def mao(self, lado, seg, rx=0.0, ry=0.0, rz=0.0):
        pb = self.rig.pose.bones[f"mao_{lado}"]
        pb.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
        pb.keyframe_insert("rotation_euler", frame=self.F(seg))

    def dedos_pose(self, lado, seg, curvas, polegar=0.0):
        """curvas: 4 ângulos (indicador..mínimo), em graus; positivos fecham a mão."""
        if self.rig_tipo == "completo":
            from . import rig_corpo
            return rig_corpo.dedos(self, lado, seg, curvas, polegar)
        fr = self.F(seg)
        for (p1, p2), c in zip(self.dedos[lado][:4], curvas):
            rot(p1, fr, -c * 0.8)
            rot(p2, fr, -c * 1.0)
        pol, _ = self.dedos[lado][4]
        frente = -1 if lado == "e" else 1
        rot(pol, fr, -polegar, 0, -35 * frente)

    # ---- só no rig completo (rig_corpo.py)
    def gesto(self, lado, seg, nome):
        """aberta, relaxada, punho, agarrar, segurar_celular, apontar, joia, garra, espalhada."""
        from . import rig_corpo
        rig_corpo.gesto(self, lado, seg, nome)

    def coluna(self, seg, flexao=0.0, lateral=0.0, torcao=0.0):
        from . import rig_corpo
        rig_corpo.coluna(self, seg, flexao, lateral, torcao)

    def punho(self, lado, seg, flexao=0.0, desvio=0.0):
        self.mao(lado, seg, flexao, 0.0, desvio)

    def borracha(self, lado, seg, curva=0.0):
        from . import rig_corpo
        rig_corpo.borracha(self, lado, seg, curva)

    def perna(self, lado, seg, pe=None, joelho=None):
        from . import rig_corpo
        rig_corpo.perna(self, lado, seg, pe, joelho)

    def atraso_secundario(self, lado, ini, fim, ganho=900.0):
        from . import rig_corpo
        rig_corpo.atraso_secundario(self, lado, ini, fim, ganho)

    def mira(self, lado, seg, influencia, ponto=None):
        m, dt = self.miras[lado]
        if ponto is not None:
            loc(m, self.F(seg), *ponto)
        key(dt, "influence", self.F(seg), influencia)

    def rel(self, p):
        """Mundo -> espaço da raiz (válido quando a raiz não está girada)."""
        return Vector(p) - self.RAIZ0

    def pose_corpo(self, seg, quadril=(0, 0, 0), pescoco=(0, 0, 0)):
        rot(self.quadril, self.F(seg), *quadril)
        rot(self.pescoco, self.F(seg), *pescoco)

    def raiz_em(self, seg, pos=None, rotacao=None):
        fr = self.F(seg)
        if pos is not None:
            loc(self.raiz, fr, *pos)
        if rotacao is not None:
            rot(self.raiz, fr, *rotacao)

    def mao_world(self, lado):
        """Posição (mundo) da ponta da mão no quadro atual (útil para prender objetos)."""
        pb = self.rig.pose.bones[f"mao_{lado}"]
        return self.rig.matrix_world @ pb.tail

    def objetos_rosto(self):
        """Objetos que formam o rosto (para zonas protegidas das legendas)."""
        return [self.cranio]
