"""Teste de viabilidade: simulação de líquido Mantaflow (FLIP) no CPU.

Reproduz só o derramamento: um "copo" de água (cilindro de 7 cm x 12 cm)
sai deitado com velocidade inicial na direção da borda da mesa, escorre e
cai no chão. Mede o tempo de bake e renderiza quadros para avaliar o visual.

  blender -b --factory-startup --python testes/teste_liquido.py -- --res 64 --out saida/teste_liquido
"""
import argparse
import math
import os
import sys
import time

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--res", type=int, default=64)
ap.add_argument("--frames", type=int, default=60)
ap.add_argument("--out", default="saida/teste_liquido")
a = ap.parse_args(argv)
out = os.path.abspath(a.out)
os.makedirs(out, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, a.frames

def cube(name, loc, dims):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = [d / 2 for d in dims]
    bpy.ops.object.transform_apply(scale=True)
    return o

MESA = 0.75
# Domínio: metade direita da mesa + chão à direita (1,3 x 0,9 x 1,0 m)
dom = cube("dominio", (0.45, 0.0, 0.5), (1.3, 0.9, 1.0))
mesa = cube("mesa", (0.0, 0.0, MESA - 0.03), (1.24, 0.72, 0.06))
chao = cube("chao", (0.45, 0.0, -0.02), (1.4, 1.0, 0.04))
bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=0.12, location=(-0.1, 0.1, MESA + 0.065),
                                    rotation=(0, math.radians(90), 0))
agua = bpy.context.active_object

for o in (mesa, chao):
    m = o.modifiers.new("fluid", "FLUID")
    m.fluid_type = "EFFECTOR"
    m.effector_settings.use_effector = True

m = agua.modifiers.new("fluid", "FLUID")
m.fluid_type = "FLOW"
fs = m.flow_settings
fs.flow_type = "LIQUID"
fs.flow_behavior = "GEOMETRY"
fs.use_initial_velocity = True
fs.velocity_coord = (1.4, -0.1, 0.0)

m = dom.modifiers.new("fluid", "FLUID")
m.fluid_type = "DOMAIN"
ds = m.domain_settings
ds.domain_type = "LIQUID"
ds.resolution_max = a.res
ds.use_mesh = True
ds.mesh_scale = 2
ds.cache_type = "ALL"
ds.cache_frame_start, ds.cache_frame_end = 1, a.frames
ds.cache_directory = os.path.join(out, "cache")
ds.use_diffusion = True  # tensão superficial / viscosidade leve

t = time.time()
bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.objects.active = dom
dom.select_set(True)
bpy.ops.fluid.bake_all()
print(f"BAKE res={a.res} quadros={a.frames}: {time.time() - t:.1f} s")

# Render rápido para inspeção
agua.hide_render = True
mat = bpy.data.materials.new("agua")
mat.diffuse_color = (0.2, 0.5, 1, 1)
dom.data.materials.append(mat)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
cam.location = (0.4, -2.4, 1.6)
cam.rotation_euler = (math.radians(62), 0, 0)
sc.camera = cam
sun = bpy.data.objects.new("sol", bpy.data.lights.new("sol", "SUN"))
sun.rotation_euler = (0.6, 0.2, 0.3)
sc.collection.objects.link(sun)
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 480, 480
for f in (10, 20, 30, 45, a.frames):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(out, f"res{a.res}_{f:03d}.png")
    bpy.ops.render.render(write_still=True)
print("FIM")
