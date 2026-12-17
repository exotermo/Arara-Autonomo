"""Veículos: andar de bicicleta de verdade (o corpo se desloca, as pernas pedalam e a bicicleta anda pelo caminho).

    from estudio.animacao import veiculos as V
    from estudio.animacao.ciclismo import oval
    bici = V.Bicicleta(objs["bike"], p)                 # ajusta a escala ao protagonista, rodas e pedivela que giram
    t = bici.pedalar(0.3, 6.0, oval((0, 2), 3.0, 2.0), fechado=True, em_pe=[(2.0, 3.2)])   # volta no parque
    t = bici.descer(t + 0.1)                            # para, desce pela esquerda e fica de pé ao lado
    ...                                                 # (mostrar produto, reações de corpo inteiro)
    t = bici.montar(t + 0.2)
    bici.pedalar(t, T.fim, [(x0, y0), (x1, y1)])        # o trecho seguinte continua de onde parou

Enquanto pedala, as mãos ficam no guidão e os pés nos pedais: reações que mexem braço ou coluna (raiva, comemorar,
facepalm, mostrar_produto) só depois de descer; montado, use rosto e cabeça (expressão, olhar_camera, olhar_para).
O plano (ciclismo.py) é puro; aqui só se chaveia, quadro a quadro.
"""
import math

import bpy
from mathutils import Vector

from .. import estilo
from ..base import caixa, empty, loc, peca
from . import ciclismo as C
from .poses import JOELHO_PARADO, PE_PARADO, parado
from .registro import acao

q = estilo.q


def _manter_mundo(ob, pai):
    mw = ob.matrix_world.copy()
    ob.parent = pai
    ob.matrix_parent_inverse = pai.matrix_world.inverted()
    ob.matrix_world = mw


def _chave_rot(ob, fr, x=0.0, y=0.0, z=0.0):
    ob.rotation_mode = "XYZ"
    ob.rotation_euler = (x, y, z)
    ob.keyframe_insert("rotation_euler", frame=fr)


class Bicicleta:
    """Bicicleta do acervo (`ativo` "bicicleta") pronta para pedalar com o protagonista `p`."""

    def __init__(self, raiz, p, escala=None):
        self.raiz, self.p, self.T = raiz, p, p.t
        self.s = escala or C.escala_para()
        raiz.rotation_mode = "XYZ"
        raiz.scale = (self.s, self.s, self.s)
        bpy.context.view_layer.update()
        filhos = list(raiz.children)
        nome = raiz.name.removeprefix("ativo_")
        self.eixos = []
        for i, y in enumerate(C.RODAS_Y):
            e = empty(f"{nome}_eixo_{i}", (0, y, C.PEDIVELA[2]), parent=raiz)
            bpy.context.view_layer.update()
            for o in filhos:
                if o.name.startswith((f"bic_roda_{i}", f"bic_cubo_{i}", f"bic_raio_{i}_")):
                    _manter_mundo(o, e)
            self.eixos.append(e)
        self.pedivela = empty(f"{nome}_pedivela", C.PEDIVELA, parent=raiz)
        bpy.context.view_layer.update()
        mat_metal = next((o.active_material for o in filhos if o.name.startswith("bic_coroa")), None)
        mat_preto = next((o.active_material for o in filhos if o.name.startswith("bic_selim")), mat_metal)
        for o in filhos:
            if o.name.startswith("bic_coroa"):
                _manter_mundo(o, self.pedivela)
        L, self.pedais = C.BRACO_PEDIVELA, {}
        for lado, s in (("d", 1), ("e", -1)):
            z = -L if lado == "d" else L            # direito começa embaixo (ciclismo.pedal)
            caixa(f"{nome}_braco_pedivela_{lado}", mat_metal, 0.045 * s - 0.009, 0.045 * s + 0.009, -0.014, 0.014,
                  min(0, z), max(0, z), parent=self.pedivela)
            ped = empty(f"{nome}_pedal_{lado}", (C.PEDAL_X * s, 0, z), parent=self.pedivela)
            caixa(f"{nome}_pedal_{lado}_corpo", mat_preto, -0.04, 0.04, -0.05, 0.05, -0.012, 0.012, parent=ped)
            self.pedais[lado] = ped
        self._guidao(filhos, mat_metal, mat_preto, nome)
        bpy.context.view_layer.update()
        self.dist = self.roda = self.giro = 0.0
        self.rumo = None
        self.montado = True
        self.ultimo = None                             # (x, y, rumo) da bicicleta no fim do último trecho

    def _guidao(self, filhos, mat_metal, mat_preto, nome):
        """Guidão alto e recuado (cruiser) no lugar do original: o protagonista alcança sem esticar o braço."""
        for o in filhos:
            if o.name.startswith(("bic_guidao", "bic_manopla_", "bic_mesa")):
                bpy.data.objects.remove(o, do_unlink=True)
        cx, cy, cz = C.GUIDAO_CENTRO
        a, b = (0.0, -0.42, 0.85), (0.0, cy, cz)                 # mesa: tubo do topo do garfo até o guidão
        ang = math.degrees(math.atan2(b[1] - a[1], b[2] - a[2]))
        peca("cyl", f"{nome}_mesa", mat_metal, (0, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2),
             (0.014, 0.014, math.dist(a, b) / 2), rotation=(-ang, 0, 0), parent=self.raiz, vertices=12)
        mx, my, mz = C.MANOPLAS["d"]
        caixa(f"{nome}_guidao", mat_metal, -mx + 0.03, mx - 0.03, cy - 0.012, cy + 0.012, cz - 0.012, cz + 0.012,
              parent=self.raiz)
        for s in (-1, 1):                              # as pontas voltam para o ciclista
            caixa(f"{nome}_guidao_ponta_{s}", mat_metal, s * mx - 0.04, s * mx + 0.04, cy, my, mz - 0.012, mz + 0.012,
                  parent=self.raiz)
            peca("cyl", f"{nome}_manopla_{s}", mat_preto, (s * mx, my, mz), (0.02, 0.02, 0.05), rotation=(0, 90, 0),
                 parent=self.raiz)
        anc = dict(self.raiz.get("ancoras") or {})
        anc["guidao"] = list(C.GUIDAO_CENTRO)
        self.raiz["ancoras"] = anc

    # ------------------------------------------------------------------ chaves
    def _chavear(self, plano, passo_corpo=2):
        p, raiz = self.p, self.raiz
        quadros = plano["quadros"]
        ultimo = max(quadros)
        for fr, d in sorted(quadros.items()):
            x, y, rumo, incl = d["bici"]
            loc(raiz, fr, x, y, 0.0)
            _chave_rot(raiz, fr, 0.0, incl, rumo)
            for e in self.eixos:
                _chave_rot(e, fr, d["roda"])
            _chave_rot(self.pedivela, fr, d["pedivela"])
            for ped in self.pedais.values():
                _chave_rot(ped, fr, -d["pedivela"])
            p.raiz.rotation_mode = "XYZ"
            loc(p.raiz, fr, *d["raiz"])
            _chave_rot(p.raiz, fr, 0.0, incl, rumo)
            for lado in ("e", "d"):
                loc(p.alvos_pe[lado], fr, *d["pes"][lado])
                loc(p.polos_joelho[lado], fr, *d["joelhos"][lado])
            seg = self.T.S(fr)
            for lado in ("e", "d"):                     # mãos no guidão em todo quadro (a bacia sobe e desce em pé)
                p.alvo(lado, seg, *d["maos"][lado])
            if fr % passo_corpo == 0 or fr == ultimo or fr == min(quadros):
                flex, lateral = d["coluna"]
                p.coluna(seg, flex, lateral, 0)
                p.pose_corpo(seg, (0, 0, 0), (-flex * 0.55, 0, 0))      # cabeça olha para a frente, não para o chão
                for lado in ("e", "d"):
                    p.polo(lado, seg, 0.42 * (1 if lado == "d" else -1), 0.35, -0.05)
        for lado in ("e", "d"):
            p.gesto(lado, self.T.S(min(quadros)), "agarrar")
        self.dist, self.roda, self.giro, self.rumo = plano["dist"], plano["roda"], plano["pedivela"], plano["rumo"]
        x, y, rumo, _ = quadros[ultimo]["bici"]
        self.ultimo = (x, y, rumo)

    def pedalar(self, ini, fim, caminho, fechado=False, velocidade=2.2, em_pe=(), parar=True, arranque=True):
        """Pedala de `ini` a `fim` (s) pelo caminho [(x, y), ...] no chão; fechado=True dá voltas (use ciclismo.oval
        para "em volta do parque"). em_pe=[(s0, s1)]: levanta do selim e pedala em pé, balançando. Devolve `fim`."""
        if not self.montado:
            raise RuntimeError("pedalar com o protagonista fora da bicicleta: chame montar() antes")
        cam = caminho if isinstance(caminho, C.Caminho) else C.Caminho(caminho, fechado=fechado)
        f0, f1 = self.T.F(ini), self.T.F(fim)
        plano = C.planejar(cam, f0, f1, self.T.fps, self.s, velocidade=velocidade, em_pe=list(em_pe),
                           arranque=0.8 if arranque else 0.0, parar=parar, dist0=0.0,
                           roda0=self.roda, pedivela0=self.giro, rumo0=self.rumo, seg_de=self.T.S)
        self._chavear(plano)
        self.p.ultimo_rumo = plano["rumo"]
        return self.T.S(f1)

    def _ao_lado(self, lado):
        x, y, rumo = self.ultimo
        lat = -0.42 if lado == "e" else 0.42                       # x local: e = negativo
        return (x + lat * math.cos(rumo) - 0.05 * math.sin(rumo), y + lat * math.sin(rumo) + 0.05 * math.cos(rumo), rumo)

    def descer(self, seg, lado="e", duracao=0.7):
        """Bicicleta parada: desce pelo lado `lado` e fica de pé ao lado dela, virado para a mesma frente; a bicicleta
        fica apoiada no descanso. Devolve o instante em que está de pé."""
        if self.ultimo is None:
            raise RuntimeError("descer antes de pedalar")
        p, T = self.p, self.T
        f0, f1 = T.F(seg), T.F(seg + duracao)
        x, y, rumo = self.ultimo
        bx, by, r = self._ao_lado(lado)
        p.raiz.rotation_mode = "XYZ"
        p.raiz.keyframe_insert("location", frame=f0)
        p.raiz.keyframe_insert("rotation_euler", frame=f0)
        meio = (f0 + f1) // 2
        sx = -1 if lado == "e" else 1
        loc(p.raiz, meio, (p.raiz.location.x + bx) / 2, (p.raiz.location.y + by) / 2, 0.08)
        _chave_rot(p.raiz, meio, 0.0, 0.0, r)
        loc(p.raiz, f1, bx, by, 0.0)
        _chave_rot(p.raiz, f1, 0.0, 0.0, r)
        # a perna do outro lado passa por cima do quadro
        outra = "d" if lado == "e" else "e"
        loc(p.alvos_pe[outra], meio, -sx * 0.05, 0.25, 0.55)
        loc(p.alvos_pe[lado], meio, PE_PARADO[0] * sx, PE_PARADO[1], PE_PARADO[2])
        for l in ("e", "d"):
            s = -1 if l == "e" else 1
            loc(p.alvos_pe[l], f1, PE_PARADO[0] * s, PE_PARADO[1], PE_PARADO[2])
            loc(p.polos_joelho[l], f1, JOELHO_PARADO[0] * s, JOELHO_PARADO[1], JOELHO_PARADO[2])
        p.coluna(T.S(meio), 18, 0, 0)
        parado(p, T.S(f1) + q(3), bracos=True, pernas=True, corpo=True)
        _chave_rot(self.raiz, f0, 0.0, 0.0, rumo)
        _chave_rot(self.raiz, f1, 0.0, math.radians(9) * -sx, rumo)    # apoiada no descanso, do outro lado
        self.montado = False
        p.ultimo_rumo = r
        return T.S(f1) + q(3)

    def montar(self, seg, duracao=0.7):
        """Do lado da bicicleta (depois de descer) de volta ao selim, com as mãos no guidão e os pés nos pedais."""
        if self.montado or self.ultimo is None:
            raise RuntimeError("montar só depois de descer")
        p, T = self.p, self.T
        x, y, rumo = self.ultimo
        f0, f1 = T.F(seg), T.F(seg + duracao)
        p.raiz.keyframe_insert("location", frame=f0)
        p.raiz.keyframe_insert("rotation_euler", frame=f0)
        _chave_rot(self.raiz, f0, 0.0, self.raiz.rotation_euler.y, rumo)
        _chave_rot(self.raiz, f1, 0.0, 0.0, rumo)
        self.montado = True
        plano = C.planejar(C.Caminho([(x, y), (x + 0.01 * math.sin(rumo), y - 0.01 * math.cos(rumo))]), f1, f1,
                           T.fps, self.s, velocidade=0.0, roda0=self.roda, pedivela0=self.giro, rumo0=rumo,
                           seg_de=T.S)
        plano["quadros"][f1]["bici"] = (x, y, rumo, 0.0)
        meio = (f0 + f1) // 2
        loc(p.raiz, meio, (p.raiz.location.x + plano["quadros"][f1]["raiz"][0]) / 2,
            (p.raiz.location.y + plano["quadros"][f1]["raiz"][1]) / 2, 0.12)
        self._chavear(plano)
        return T.S(f1)


@acao("pedalar", "veiculos", "Anda de bicicleta de verdade: a bicicleta percorre o caminho (rodas e pedivela girando, "
      "inclina na curva), o corpo vai junto sentado no selim, pés nos pedais, mãos no guidão; em_pe = pedala em pé "
      "balançando. Use V.Bicicleta(objs['bike'], p).pedalar(...); descer/montar para mostrar o produto.", None,
      {"ini": "s", "fim": "s", "caminho": "[(x, y), ...] mundo ou ciclismo.oval(centro, rx, ry)", "fechado": False,
       "velocidade": 2.2, "em_pe": "[(s0, s1)]", "parar": True},
      partes=("raiz", "pernas", "bracos", "coluna"), desloca=True,
      sinonimos=("pedal", "pedala", "pedalando", "pedalar", "bicicleta", "bike", "bici", "ciclista", "pedalada"))
def pedalar(bicicleta, ini, fim, caminho, **kw):
    return bicicleta.pedalar(ini, fim, caminho, **kw)


@acao("descer_da_bicicleta", "veiculos", "Para a bicicleta e desce pelo lado; fica de pé ao lado dela.", 0.7,
      {"seg": "s", "lado": "e"}, partes=("raiz", "pernas"), sinonimos=("desce da bicicleta", "desmonta"))
def descer_da_bicicleta(bicicleta, seg, lado="e"):
    return bicicleta.descer(seg, lado)


@acao("montar_na_bicicleta", "veiculos", "Volta para o selim com mãos no guidão e pés nos pedais (depois de descer).", 0.7,
      {"seg": "s"}, partes=("raiz", "pernas"), sinonimos=("monta na bicicleta", "sobe na bicicleta"))
def montar_na_bicicleta(bicicleta, seg):
    return bicicleta.montar(seg)
