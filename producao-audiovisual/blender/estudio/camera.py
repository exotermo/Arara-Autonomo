"""Câmera com alvo, foco (DOF) e tremor reproduzível (v3/cena.py, linhas 1402–1446 + tremor novo).

O tremor usa modificadores de ruído nas curvas de um empty-pai ("tremor"), com
faixa de quadros restrita e rampa de entrada/saída: é determinístico (semente
fixa), não depende de simulação e vale tanto no render quanto no .blend.
"""
import bpy
from mathutils import Vector

from .base import empty, fcurves, link_new, loc


class Camera:
    def __init__(self, tempo, lente=40, fstop=4.0, nome="camera", planos=None):
        self.F = tempo.F
        self.alvo_cam = empty("alvo_camera")
        self.data = bpy.data.cameras.new(nome)
        self.data.lens = lente
        self.data.dof.use_dof = True
        self.data.dof.aperture_fstop = fstop
        self.tremor_obj = empty("tremor")
        self.obj = link_new(nome, self.data, self.tremor_obj)
        bpy.context.scene.camera = self.obj
        tc = self.obj.constraints.new("TRACK_TO")
        tc.target = self.alvo_cam
        tc.track_axis = "TRACK_NEGATIVE_Z"
        tc.up_axis = "UP_Y"
        self.foco = empty("foco_camera")
        self.data.dof.focus_object = self.foco
        self._tremores = []
        self.planos = dict(planos or {})

    def pose(self, seg, posicao, alvo, foco=None):
        fr = self.F(seg)
        loc(self.obj, fr, *posicao)
        loc(self.alvo_cam, fr, *alvo)
        loc(self.foco, fr, *(foco if foco is not None else alvo))

    def corte(self, seg, posicao, alvo, foco=None):
        """Corte seco: repete a pose anterior um quadro antes e salta para a nova."""
        fr = self.F(seg)
        for o in (self.obj, self.alvo_cam, self.foco):
            o.keyframe_insert("location", frame=fr - 1)
        self.pose(seg, posicao, alvo, foco)
        for o in (self.obj, self.alvo_cam, self.foco):
            for fc in fcurves(o.animation_data.action):
                for kp in fc.keyframe_points:
                    if int(round(kp.co.x)) == fr - 1:
                        kp.interpolation = "CONSTANT"

    def lente(self, seg, mm):
        self.data.lens = mm
        self.data.keyframe_insert("lens", frame=self.F(seg))

    def tremor(self, ini, fim, intensidade=0.03, velocidade=1.5, rotacao=0.0, semente=1):
        """Tremor entre ini e fim (s). intensidade em metros; rotacao em radianos (balanço)."""
        o = self.tremor_obj
        for path, n in (("location", 3), ("rotation_euler", 3)):
            for i in range(n):
                o.keyframe_insert(path, index=i, frame=1)
        a, b = self.F(ini), self.F(fim)
        rampa = max(1, min(4, (b - a) // 4))
        for fc in fcurves(o.animation_data.action):
            forca = intensidade if fc.data_path == "location" else rotacao
            if forca <= 0:
                continue
            md = fc.modifiers.new("NOISE")
            md.scale = max(0.5, 3.0 / velocidade)
            md.strength = forca * 2
            md.phase = semente * 7.3 + fc.array_index * 13.1 + len(self._tremores) * 3.7
            md.use_restricted_range = True
            md.frame_start, md.frame_end = a, b
            md.blend_in, md.blend_out = rampa, rampa
        self._tremores.append((ini, fim, intensidade))

    def solavanco(self, seg, deslocamentos=(0.0, 0.012, -0.01, 0.007, -0.004, 0.0)):
        """Tremidinha curta (impacto), como na v3."""
        for k, d in enumerate(deslocamentos):
            loc(self.tremor_obj, self.F(seg) + k, 0, 0, d)

    def close_produto(self, seg, pontos, direcao=None, ocupacao=0.42, centro_v=0.33, corte=True, lente=35):
        """Close que enquadra rosto e produto juntos no terço de cima do quadro (a legenda fica embaixo, na faixa
        de 58% a 88% da altura). pontos: posições (mundo) a caber, ex. [cabeça, produto]. direcao: de onde a câmera
        olha (padrão: a direção atual, para o corte não pular de lado). ocupacao: fração da altura do quadro que
        os pontos ocupam; centro_v: altura do centro deles no quadro (0 = topo). Devolve o plano (dict).
        Com H.usar_produto/mostrar_produto, passe direcao = camera - cabeça (a mesma `camera` dada a eles): o produto
        foi posto ao lado do rosto visto DAQUELA direção; outra direção pode pôr o produto na frente do rosto."""
        import math
        pts = [Vector(q) for q in pontos]
        centro = sum(pts, Vector()) / len(pts)
        if direcao is None:
            bpy.context.scene.frame_set(self.F(seg))
            direcao = self.obj.matrix_world.translation - self.alvo_cam.matrix_world.translation
        d = Vector(direcao)
        d.z *= 0.4
        d.normalize()
        vfov = 2 * math.atan(18.0 / lente)           # sensor 36 mm, encaixe automático: 9:16 usa a altura
        alcance = max(0.35, max((q - centro).length for q in pts) * 2 + 0.22)   # + cabeça e produto inteiros
        dist = alcance / (ocupacao * 2 * math.tan(vfov / 2))
        altura_quadro = 2 * dist * math.tan(vfov / 2)
        alvo = centro - Vector((0, 0, (0.5 - centro_v) * altura_quadro))   # mira abaixo: os pontos sobem no quadro
        plano = {"posicao": tuple(alvo + d * dist + Vector((0, 0, (0.5 - centro_v) * altura_quadro))),
                 "alvo": tuple(alvo), "foco": tuple(centro), "lente": lente}
        self.plano(seg, plano, corte=corte)
        return plano

    def plano(self, seg, plano, corte=True):
        """Aplica um plano com nome (de `self.planos`, vindo do preset do cenário) ou um dict
        {"posicao", "alvo", "lente", "foco"?}. corte=True faz corte seco (a partir do 2º plano)."""
        if isinstance(plano, str):
            if plano not in self.planos:
                raise KeyError(f"plano '{plano}' inexistente; há {sorted(self.planos)}")
            plano = self.planos[plano]
        anim = self.obj.animation_data is not None and self.obj.animation_data.action is not None
        (self.corte if corte and anim else self.pose)(seg, plano["posicao"], plano["alvo"], plano.get("foco"))
        if "lente" in plano:
            if anim and corte:
                self.data.keyframe_insert("lens", frame=self.F(seg) - 1)
            self.lente(seg, plano["lente"])


def mirar(obj, alvo):
    d = Vector(alvo) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
