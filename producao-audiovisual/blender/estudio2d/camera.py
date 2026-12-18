"""Câmera do 2D papel: ortográfica, de frente, com corte seco e zoom lento dentro de cada plano.

No vídeo de referência quase todo o movimento é de câmera: um plano a cada ~1,3 s, cada um com um zoom ou pan de
3 a 8 %. Aqui cada plano é (início, centro, largura visível); `finalizar()` grava as chaves: o plano anda devagar até
o quadro antes do próximo e o próximo começa no corte (interpolação em degrau entre eles).
"""
import math

import bpy

from . import papel as P

PROPORCAO = 16 / 9


class Camera2D:
    def __init__(self, T, zoom_lento=0.05):
        self.T, self.zoom = T, zoom_lento
        cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
        bpy.context.scene.collection.objects.link(cam)
        bpy.context.scene.camera = cam
        cam.data.type = "ORTHO"
        cam.data.clip_start, cam.data.clip_end = 0.1, 100
        cam.rotation_euler = (math.pi / 2, 0, 0)
        cam.location = (0, -20, 1)
        self.cam = cam
        self.planos = []

    def plano(self, t, centro, largura, alvo_v=0.5, deriva=None):
        """Plano a partir de t: `centro` (x, z) fica a alvo_v da altura (de cima), mostrando `largura` m.
        deriva: (dx, dz) em m que o centro anda até o fim do plano (pan); o zoom é o do preset."""
        altura = largura * PROPORCAO
        cz = centro[1] - altura / 2 + alvo_v * altura
        self.planos.append({"t": max(0.0, t), "x": centro[0], "z": cz, "escala": altura, "deriva": deriva})

    def finalizar(self):
        planos = sorted(self.planos, key=lambda p: p["t"])
        unicos = []
        for p in planos:                                 # dois planos no mesmo quadro: fica o último
            if unicos and self.T.F(unicos[-1]["t"]) == self.T.F(p["t"]):
                unicos[-1] = p
            else:
                unicos.append(p)
        cam = self.cam
        for i, p in enumerate(unicos):
            f0 = self.T.F(p["t"])
            f1 = self.T.F(unicos[i + 1]["t"]) - 1 if i + 1 < len(unicos) else self.T.total
            sentido = -1 if i % 3 != 2 else 1             # quase sempre aproxima; às vezes abre um pouco
            esc1 = p["escala"] * (1 + sentido * self.zoom)
            dx, dz = p["deriva"] or (0.0, 0.0)
            P.chave(cam, "location", f0, (p["x"], -20, p["z"]), interp="LINEAR")
            P.chave(cam.data, "ortho_scale", f0, p["escala"], interp="LINEAR")
            if f1 > f0:
                P.chave(cam, "location", f1, (p["x"] + dx, -20, p["z"] + dz), interp="CONSTANT")
                P.chave(cam.data, "ortho_scale", f1, esc1, interp="CONSTANT")
        return unicos
