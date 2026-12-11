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


# ------------------------------------------------------------------ presets dos cenários (marco 035)
def _spot(nome, energia, cor, pos, mira, abertura=45, suave=0.6, tamanho=0.15):
    s = luz(nome, "SPOT", energia, cor, pos, mira, tamanho)
    s.data.spot_size = math.radians(abertura)
    s.data.spot_blend = suave
    return s


def dia_interno(foco=(0, 0.3, 1.0), janela=None, fundo=None):
    """Interior de dia, relativo ao foco: chave quente (alta, à esquerda da câmera), preenchimento frio,
    recorte quente por trás (sempre na frente da parede do fundo `fundo` = y da parede) e, se houver
    janela (ponto na janela), sol entrando por ela."""
    mundo()
    f = Vector(foco)
    luz("chave", "AREA", 240, (1.0, 0.9, 0.78), tuple(f + Vector((-1.5, -2.4, 1.8))), foco, 1.4)
    luz("preenchimento", "AREA", 70, (0.7, 0.82, 1.0), tuple(f + Vector((2.0, -1.8, 0.6))), foco, 2.5)
    y = f.y + 0.9 if fundo is None else min(f.y + 0.9, fundo - 0.25)
    _spot("contra", 300, (1.0, 0.8, 0.55), (f.x + 0.5, y, f.z + 1.4), tuple(f + Vector((0, 0, 0.3))), 45)
    if janela is not None:
        j = Vector(janela)
        luz("sol_janela", "SUN", 2.2, (1.0, 0.88, 0.7), tuple(j + Vector((0.6, 2.0, 1.2))), tuple(j), 3.0)


def noite_interna(foco=(0, 0.3, 1.0), janela=None):
    """Interior à noite: mundo azul-violeta fraco, luar frio pela janela, chave quente baixa (luz de casa)."""
    mundo((0.12, 0.13, 0.3), 0.25)
    f = Vector(foco)
    luz("chave", "AREA", 150, (1.0, 0.78, 0.55), tuple(f + Vector((-1.4, -2.0, 1.4))), foco, 1.4)
    luz("preenchimento", "AREA", 45, (0.55, 0.6, 1.0), tuple(f + Vector((2.0, -1.8, 0.6))), foco, 2.5)
    if janela is not None:
        j = Vector(janela)
        _spot("luar", 300, (0.6, 0.7, 1.0), tuple(j + Vector((0.3, 1.2, 0.8))), tuple(f), 50)


def externo_sol(foco=(0, 0.3, 1.0), elevacao=45, azimute=-35, energia=3.5):
    """Externo de dia: céu claro no mundo (preenche as sombras), sol quente e um recorte suave."""
    mundo((0.55, 0.72, 1.0), 0.9)
    a, e = math.radians(azimute), math.radians(elevacao)
    f = Vector(foco)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    luz("sol", "SUN", energia, (1.0, 0.92, 0.78), tuple(f + d * 10), foco, 1.5)
    luz("recorte", "AREA", 120, (1.0, 0.85, 0.65), tuple(f + Vector((0.8, 2.0, 1.8))), foco, 2.0)


PRESETS = {"dia_interno": dia_interno, "noite_interna": noite_interna, "externo_sol": externo_sol,
           "tres_pontos_dia": tres_pontos_dia}
