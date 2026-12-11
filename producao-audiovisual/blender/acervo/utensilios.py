"""Utensílios: copo de vidro, xícara."""
from estudio.base import prim, smooth, solidificar

from .materiais import garantir
from .registro import ativo


@ativo("copo", "utensilios", "Copo de vidro liso, aberto em cima.", (0.075, 0.075, 0.12),
       ancoras={"boca": (0, 0, 0.12)}, params={"raio": 0.035, "altura": 0.12})
def copo(M, raio=0.035, altura=0.12):
    garantir(M, "vidro_copo")
    o = prim("cone", "copo", M["vidro_copo"], (0, 0, altura / 2), (1, 1, 1), radius1=raio * 0.85, radius2=raio,
             depth=altura, end_fill_type="NGON", vertices=48)
    _abrir_topo(o, altura / 2)
    solidificar(o, 0.0025)
    smooth(o)


def _abrir_topo(o, z_topo):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    topo = [f for f in bm.faces if f.calc_center_median().z > z_topo - 1e-4 and len(f.verts) > 4]
    bmesh.ops.delete(bm, geom=topo, context="FACES_ONLY")
    bm.to_mesh(o.data)
    bm.free()


@ativo("xicara", "utensilios", "Xícara de cerâmica com alça, sobre pires branco.", (0.15, 0.15, 0.08),
       ancoras={"boca": (0, 0, 0.078)}, params={"cor": "ceramica_cor"})
def xicara(M, cor="ceramica_cor"):
    garantir(M, "ceramica", cor)
    prim("cyl", "pires", M["ceramica"], (0, 0, 0.004), (0.075, 0.075, 0.004))
    x = prim("cone", "xicara", M[cor], (0, 0, 0.008), (1, 1, 1), radius1=0.03, radius2=0.042, depth=0.07,
             end_fill_type="NGON", vertices=40)
    for v in x.data.vertices:          # cone centrado -> base no z=0 local
        v.co.z += 0.035
    _abrir_topo(x, 0.07)
    solidificar(x, 0.004)
    smooth(x)
    prim("torus", "xicara_alca", M[cor], (0.046, 0, 0.045), (1, 1, 1), rotation=(90, 0, 0),
         major_radius=0.018, minor_radius=0.005)
