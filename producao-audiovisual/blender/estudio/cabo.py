"""Cabo procedural entre dois objetos (Geometry Nodes) — aproximação, não simulação.

O cabo é uma curva da ponta A à ponta B. Se a distância é menor que o
comprimento, ele "barriga" para baixo (parábola com flecha proporcional à
folga); se a distância chega ao comprimento, fica reto e esticado. A altura é
limitada pelo chão, então a sobra deita no piso. Basta animar as pontas.

    c = cabo.Cabo("cabo_curto", ponta_a, ponta_b, comprimento=0.55, raio=0.004, material=M["cabo"])
    c.esticado_em(t)  # distância atual / comprimento (para checar se a cena "rompe" o cabo)
"""
import bpy

from .base import link_new


class Cabo:
    def __init__(self, nome, ponta_a, ponta_b, comprimento, raio, material, chao_z=0.0, pontos=64,
                 barriga=0.5, ondas=0.0):
        self.a, self.b, self.L = ponta_a, ponta_b, comprimento
        ng = bpy.data.node_groups.new(nome, "GeometryNodeTree")
        ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        N, Lk = ng.nodes, ng.links.new
        out = N.new("NodeGroupOutput")
        N.new("NodeGroupInput")

        def info(obj):
            oi = N.new("GeometryNodeObjectInfo")
            oi.inputs["Object"].default_value = obj
            oi.transform_space = "RELATIVE"
            return oi.outputs["Location"]

        def mt(op, a, b=None, vetor=False):
            nd = N.new("ShaderNodeVectorMath" if vetor else "ShaderNodeMath")
            nd.operation = op
            for i, v in enumerate((a, b)):
                if v is None:
                    continue
                if isinstance(v, (int, float)):
                    nd.inputs[i].default_value = v
                else:
                    Lk(v, nd.inputs[i])
            return nd.outputs["Value" if vetor and op in ("LENGTH", "DISTANCE", "DOT_PRODUCT") else 0]

        pa, pb = info(ponta_a), info(ponta_b)
        linha = N.new("GeometryNodeCurvePrimitiveLine")
        Lk(pa, linha.inputs["Start"])
        Lk(pb, linha.inputs["End"])
        res = N.new("GeometryNodeResampleCurve")
        res.inputs["Count"].default_value = pontos
        Lk(linha.outputs[0], res.inputs["Curve"])
        par = N.new("GeometryNodeSplineParameter")
        t = par.outputs["Factor"]
        d = mt("DISTANCE", pa, pb, vetor=True)
        folga = mt("MAXIMUM", mt("SUBTRACT", comprimento, d), 0.0)
        flecha = mt("MULTIPLY", mt("SQRT", mt("MULTIPLY", folga, comprimento)), barriga)
        perfil = mt("MULTIPLY", mt("MULTIPLY", t, mt("SUBTRACT", 1.0, t)), 4.0)
        dz = mt("MULTIPLY", mt("MULTIPLY", flecha, perfil), -1.0)
        pos = N.new("GeometryNodeInputPosition")
        sep = N.new("ShaderNodeSeparateXYZ")
        Lk(pos.outputs[0], sep.inputs[0])
        z = mt("MAXIMUM", mt("ADD", sep.outputs["Z"], dz), chao_z + raio)
        # ondulação lateral leve quando há folga (cabo "vivo", não uma régua)
        dy = mt("MULTIPLY", mt("MULTIPLY", mt("SINE", mt("MULTIPLY", t, 18.85)), mt("MINIMUM", folga, 0.4)), ondas)
        comb = N.new("ShaderNodeCombineXYZ")
        Lk(sep.outputs["X"], comb.inputs["X"])
        Lk(mt("ADD", sep.outputs["Y"], dy), comb.inputs["Y"])
        Lk(z, comb.inputs["Z"])
        setp = N.new("GeometryNodeSetPosition")
        Lk(res.outputs[0], setp.inputs["Geometry"])
        Lk(comb.outputs[0], setp.inputs["Position"])
        circ = N.new("GeometryNodeCurvePrimitiveCircle")
        circ.inputs["Resolution"].default_value = 12
        circ.inputs["Radius"].default_value = raio
        c2m = N.new("GeometryNodeCurveToMesh")
        c2m.inputs["Fill Caps"].default_value = True
        Lk(setp.outputs[0], c2m.inputs["Curve"])
        Lk(circ.outputs[0], c2m.inputs["Profile Curve"])
        lisa = N.new("GeometryNodeSetShadeSmooth")
        Lk(c2m.outputs[0], lisa.inputs["Geometry"])
        setm = N.new("GeometryNodeSetMaterial")
        setm.inputs["Material"].default_value = material
        Lk(lisa.outputs[0], setm.inputs["Geometry"])
        Lk(setm.outputs[0], out.inputs[0])
        self.obj = link_new(nome, bpy.data.meshes.new(nome))
        self.obj.modifiers.new("cabo", "NODES").node_group = ng

    def esticado(self):
        """Razão distância/comprimento no quadro atual (> 1 = a cena pede mais cabo do que existe)."""
        return (self.a.matrix_world.translation - self.b.matrix_world.translation).length / self.L
