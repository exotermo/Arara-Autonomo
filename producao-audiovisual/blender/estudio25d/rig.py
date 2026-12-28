"""Rig do ator 2.5D, comum à prévia (ator25d/profundidade_blender.py) e ao motor de cena (estudio25d/ator.py).

Cada camada do ator25d.json vira um plano com a textura PNG, preso a um vazio posto no pivô (para girar em torno dele). O rosto
(olhos, boca, acessório) fica filho do vazio da cabeça, que gira no pescoço. Convenção do motor 2D: X horizontal, Z vertical, Y
profundidade; a câmera olha para +Y e os planos olham para -Y (menor Y = mais perto da câmera).
"""
import math
from pathlib import Path

import bpy

TELA = 1024   # lado da tela das camadas, em pixels (o mesmo de ator25d/contrato.py)
ROSTO = ("olhos", "olhos_fechados", "boca", "boca_aberta", "acessorio")


class Rig:
    def __init__(self, nome, k, vazios, planos, camadas):
        self.nome, self.k, self.vazios, self.planos, self.camadas = nome, k, vazios, planos, camadas

    @property
    def cabeca(self):
        return self.vazios["cabeca"]

    def objetos(self):
        return list(self.planos.values()) + list(self.vazios.values())


def _plano(nome, material, lado):
    bpy.ops.mesh.primitive_plane_add(size=lado)
    o = bpy.context.active_object
    o.name = nome
    o.rotation_euler = (math.radians(90), 0, 0)
    o.data.materials.append(material)
    return o


def montar(spec, pasta, fazer_material, k, origem=(0.0, 0.0), ref=(TELA / 2, TELA / 2), y_base=0.0, y_por_z=1.0, nome="ator"):
    """Monta as camadas. `k`: metros por pixel da tela. `ref` (px, py) da tela vai para `origem` (x, z) do mundo. A profundidade z do
    papel vira Y = y_base - z * y_por_z. `fazer_material(nome, caminho_png)` devolve o material da camada."""
    tela = spec["tela"]
    sc = bpy.context.scene

    def mundo(px, py):
        return origem[0] + (px - ref[0]) * k, origem[1] + (ref[1] - py) * k

    vazios, planos = {}, {}
    for c in spec["camadas"]:
        papel = c["papel"]
        px, pz = mundo(c["pivo"][0], c["pivo"][1])
        v = bpy.data.objects.new(f"{nome}.pivo-{papel}", None)
        sc.collection.objects.link(v)
        v.location = (px, y_base - c["z"] * y_por_z, pz)
        p = _plano(f"{nome}.{papel}", fazer_material(f"{nome}-{papel}", Path(pasta) / c["arquivo"]), tela * k)
        p.parent = v
        cx, cz = mundo(tela / 2, tela / 2)   # o plano cobre a tela inteira; fica preso ao pivô sem sair do lugar
        p.location = (cx - px, 0, cz - pz)
        vazios[papel], planos[papel] = v, p
    cab = vazios["cabeca"]
    for papel in ROSTO:
        if papel in vazios:   # o rosto acompanha a cabeça, mantendo a posição
            m = vazios[papel].matrix_world.copy()
            vazios[papel].parent = cab
            vazios[papel].matrix_world = m
    return Rig(nome, k, vazios, planos, spec["camadas"])
