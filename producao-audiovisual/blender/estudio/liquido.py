"""Água procedural (aproximação, NÃO simulação física) — v3/cena.py, linhas 484–630.

A v3 testou Mantaflow FLIP (res 64: 28 s, res 128: 218 s para 60 quadros) e o
resultado ficou granulado, sem poça fina nem absorção pelo pano. Aqui fica o
método usado na entrega: campo de alturas em Geometry Nodes, controlado por
empties animados (cada empty: location = centro, scale.x/y = raios,
scale.z = peso 0..1), mais jorros como curvas com bevel crescente.
"""
import bpy

from .base import empty, link_new


def poca(nome, origem, tam, passo, blobs, altura, material, ruido=0.07):
    ng = bpy.data.node_groups.new(nome, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links.new
    saida = N.new("NodeGroupOutput")
    N.new("NodeGroupInput")

    def mt(op, a, b=None):
        nd = N.new("ShaderNodeMath")
        nd.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                nd.inputs[i].default_value = v
            else:
                L(v, nd.inputs[i])
        return nd.outputs[0]

    grade = N.new("GeometryNodeMeshGrid")
    grade.inputs["Size X"].default_value = tam[0]
    grade.inputs["Size Y"].default_value = tam[1]
    grade.inputs["Vertices X"].default_value = int(tam[0] / passo) + 1
    grade.inputs["Vertices Y"].default_value = int(tam[1] / passo) + 1
    pos = N.new("GeometryNodeInputPosition")
    sp = N.new("ShaderNodeSeparateXYZ")
    L(pos.outputs[0], sp.inputs[0])
    soma = None
    for b in blobs:
        oi = N.new("GeometryNodeObjectInfo")
        oi.inputs["Object"].default_value = b
        oi.transform_space = "RELATIVE"
        lo = N.new("ShaderNodeSeparateXYZ")
        L(oi.outputs["Location"], lo.inputs[0])
        sc = N.new("ShaderNodeSeparateXYZ")
        L(oi.outputs["Scale"], sc.inputs[0])
        dx = mt("DIVIDE", mt("SUBTRACT", sp.outputs["X"], lo.outputs["X"]), mt("MAXIMUM", sc.outputs["X"], 1e-3))
        dy = mt("DIVIDE", mt("SUBTRACT", sp.outputs["Y"], lo.outputs["Y"]), mt("MAXIMUM", sc.outputs["Y"], 1e-3))
        d2 = mt("ADD", mt("MULTIPLY", dx, dx), mt("MULTIPLY", dy, dy))
        g = mt("MULTIPLY", mt("EXPONENT", mt("MULTIPLY", d2, -1.0)), sc.outputs["Z"])
        soma = g if soma is None else mt("ADD", soma, g)
    rz = N.new("ShaderNodeTexNoise")
    rz.inputs["Scale"].default_value = 9.0
    rz.inputs["Detail"].default_value = 2.0
    L(pos.outputs[0], rz.inputs["Vector"])
    campo = mt("ADD", soma, mt("MULTIPLY", mt("SUBTRACT", rz.outputs["Fac"], 0.5), ruido * 2))
    z = mt("MULTIPLY", mt("TANH", mt("DIVIDE", mt("SUBTRACT", campo, 0.5), 0.09)), altura)
    cz = N.new("ShaderNodeCombineXYZ")
    L(z, cz.inputs["Z"])
    setp = N.new("GeometryNodeSetPosition")
    L(grade.outputs["Mesh"], setp.inputs["Geometry"])
    L(cz.outputs[0], setp.inputs["Offset"])
    lisa = N.new("GeometryNodeSetShadeSmooth")
    L(setp.outputs[0], lisa.inputs["Geometry"])
    setm = N.new("GeometryNodeSetMaterial")
    setm.inputs["Material"].default_value = material
    L(lisa.outputs[0], setm.inputs["Geometry"])
    L(setm.outputs[0], saida.inputs[0])

    obj = link_new(nome, bpy.data.meshes.new(nome))
    obj.location = origem
    obj.modifiers.new("poca", "NODES").node_group = ng
    for b in blobs:
        b.parent = obj
    return obj


def blob(nome, x, y):
    e = empty(nome, (x, y, 0))
    e.scale = (0.001, 0.001, 0.0)
    return e


def jorro(nome, pontos, raio, material):
    """Curva com bevel; pontos = [(x, y, z, raio_rel)]. Anime com fator()."""
    cu = bpy.data.curves.new(nome, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = raio
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(pontos) - 1)
    for p, (x, y, z, r) in zip(sp.points, pontos):
        p.co = (x, y, z, 1)
        p.radius = r
    sp.use_smooth = True
    o = link_new(nome, cu)
    o.data.materials.append(material)
    cu.bevel_factor_start = 0
    cu.bevel_factor_end = 0
    return o


def fator(o, frame, ini, fim):
    o.data.bevel_factor_start = ini
    o.data.bevel_factor_end = fim
    o.data.keyframe_insert("bevel_factor_start", frame=frame)
    o.data.keyframe_insert("bevel_factor_end", frame=frame)
