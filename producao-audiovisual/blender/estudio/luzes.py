"""Luzes e mundo (v3/cena.py, linhas 1447–1479) + presets dia/noite."""
import math

import bpy
from mathutils import Vector

from .base import link_new


def mundo(cor=(0.55, 0.68, 0.85), forca=0.3):
    w = bpy.data.worlds.new("mundo")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*cor, 1)
    bg.inputs["Strength"].default_value = forca
    bpy.context.scene.world = w
    return w


def luz(nome, tipo, energia, cor, pos, mira, tamanho=1.0, parent=None):
    ld = bpy.data.lights.new(nome, tipo)
    ld.energy = energia
    ld.color = cor
    if tipo == "AREA":
        ld.shape = "DISK"
        ld.size = tamanho
    elif tipo == "SUN":
        ld.angle = math.radians(tamanho)
    else:
        ld.shadow_soft_size = tamanho
    o = link_new(nome, ld, parent)
    o.location = pos
    d = Vector(mira) - Vector(pos)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return o


def tres_pontos_dia(foco=(0, 0.3, 0.9)):
    """Exatamente o esquema da v3: chave quente, preenchimento frio, recorte por spot."""
    mundo()
    luz("chave", "AREA", 260, (1.0, 0.9, 0.78), (-1.6, -2.2, 2.8), foco, 1.6)
    luz("preenchimento", "AREA", 70, (0.7, 0.82, 1.0), (2.2, -1.6, 1.6), foco, 2.5)
    r = luz("contra", "SPOT", 380, (1.0, 0.8, 0.55), (0.5, 1.45, 2.4), (0, 0.66, 1.25), 0.15)
    r.data.spot_size = math.radians(45)
    r.data.spot_blend = 0.6
    return r
