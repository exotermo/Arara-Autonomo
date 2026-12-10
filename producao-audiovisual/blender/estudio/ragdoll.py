"""Ragdoll (física de corpo rígido do Bullet) para quedas do personagem com rig completo.

Como funciona:
- Cada segmento do corpo ganha um "proxy" invisível (malha convexa) posicionado na
  pose do personagem no instante da soltura (inicio).
- Os proxies são ligados por juntas GENERIC com limites angulares (cotovelo/joelho
  só dobram para um lado; ombro/quadril/pescoço têm folga limitada).
- A partir de `inicio`, ossos (e o empty da cabeça) copiam os proxies (Copy
  Transforms com influência animada 0 -> 1) e o IK dos braços/pernas é desligado.
- Em `fim`, a influência volta a 0 e a animação por keyframes reassume.
- A simulação é assada (cache) para render de quadros avulsos e é determinística.

Limitações: sem velocidade inicial herdada da animação (a soltura parte do
repouso; um "empurrão" opcional usa um campo de vento por alguns quadros);
colisões só com os colisores passados (caixas passivas).
"""
import math

import bpy
from mathutils import Matrix, Vector

from .base import empty, key, link_new

# nome, rig ("corpo"|"pernas"|"cabeca"), osso, comprimento, raio, massa
SEGMENTOS = [
    ("tronco", "corpo", "coluna_1", 0.52, 0.16, 18.0),
    ("cabeca", "cabeca", None, 0.0, 0.2, 5.0),
    ("braco_e", "corpo", "braco_e", 0.25, 0.055, 2.0),
    ("ante_e", "corpo", "ante_e", 0.3, 0.05, 1.5),
    ("braco_d", "corpo", "braco_d", 0.25, 0.055, 2.0),
    ("ante_d", "corpo", "ante_d", 0.3, 0.05, 1.5),
    ("coxa_e", "pernas", "coxa_e", 0.31, 0.085, 6.0),
    ("canela_e", "pernas", "canela_e", 0.31, 0.075, 4.0),
    ("coxa_d", "pernas", "coxa_d", 0.31, 0.085, 6.0),
    ("canela_d", "pernas", "canela_d", 0.31, 0.075, 4.0),
]
# pai, filho, (min, max) graus em X, Y, Z no referencial do filho
JUNTAS = [
    ("tronco", "cabeca", (-40, 40), (-45, 45), (-30, 30)),
    ("tronco", "braco_e", (-90, 90), (-60, 60), (-90, 90)),
    ("tronco", "braco_d", (-90, 90), (-60, 60), (-90, 90)),
    ("braco_e", "ante_e", (-5, 140), (0, 0), (0, 0)),
    ("braco_d", "ante_d", (-5, 140), (0, 0), (0, 0)),
    ("tronco", "coxa_e", (-100, 40), (-20, 20), (-40, 40)),
    ("tronco", "coxa_d", (-100, 40), (-20, 20), (-40, 40)),
    ("coxa_e", "canela_e", (0, 140), (0, 0), (0, 0)),
    ("coxa_d", "canela_d", (0, 140), (0, 0), (0, 0)),
]


def _malha_capsula(nome, comp, raio, n=12):
    """Cápsula FECHADA ao longo de Y local, CENTRADA na origem (o Blender usa a origem do
    objeto como centro de massa). Esfera se comp == 0.

    Precisa de faces: com só vértices, o Bullet do Blender calcula massa/inércia
    errado e o proxy "decola" na soltura (testado)."""
    import bmesh
    bm = bmesh.new()
    if comp:
        bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=raio, radius2=raio, depth=comp)
        for ponta in (0.0, comp):
            r = bmesh.ops.create_uvsphere(bm, u_segments=n, v_segments=8, radius=raio)
            bmesh.ops.translate(bm, verts=r["verts"], vec=(0, 0, ponta - comp / 2))
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-90), 3, "X"))
    else:
        bmesh.ops.create_uvsphere(bm, u_segments=n, v_segments=8, radius=raio)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    me = bpy.data.meshes.new(nome)
    bm.to_mesh(me)
    bm.free()
    return me


def _ativo(obj):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


def _mundo():
    sc = bpy.context.scene
    if sc.rigidbody_world is None:
        bpy.ops.rigidbody.world_add()
    rbw = sc.rigidbody_world
    if rbw.collection is None:
        rbw.collection = bpy.data.collections.new("CorposRigidos")
    if rbw.constraints is None:
        rbw.constraints = bpy.data.collections.new("JuntasRigidas")
    rbw.substeps_per_frame = 20
    rbw.solver_iterations = 30
    return rbw


def colisor_caixa(nome, x0, x1, y0, y1, z0, z1, atrito=0.8):
    """Caixa passiva invisível para colisão."""
    # a forma BOX do Bullet fica centrada na ORIGEM do objeto (não no centro da malha):
    # a malha é centrada e o objeto vai para o centro da caixa
    cx, cy, cz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
    hx, hy, hz = (x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2
    me = bpy.data.meshes.new(nome)
    v = [(x, y, z) for x in (-hx, hx) for y in (-hy, hy) for z in (-hz, hz)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me.from_pydata(v, [], f)
    o = link_new(nome, me)
    o.location = (cx, cy, cz)
    o.hide_render = True
    o.display_type = "WIRE"
    _mundo()
    _ativo(o)
    bpy.ops.rigidbody.object_add(type="PASSIVE")
    o.rigid_body.collision_shape = "BOX"
    o.rigid_body.friction = atrito
    o.rigid_body.restitution = 0.05
    o.rigid_body.collision_collections = [True] * 20   # colide com todas as partes do corpo
    return o


class Ragdoll:
    def __init__(self, p, inicio, fim, empurrao=None, amortecimento=(0.15, 0.5), escala_raio=0.85,
                 piso_z=0.0):
        """p: Personagem com rig completo. inicio/fim em segundos.
        empurrao: (vetor direção mundo, força, duração s) — vento curto na soltura."""
        if getattr(p, "rig_tipo", "classico") != "completo":
            raise ValueError("ragdoll precisa do rig completo")
        self.p, self.F = p, p.F
        self.f0, self.f1 = p.F(inicio), p.F(fim)
        sc = bpy.context.scene
        rbw = _mundo()
        rbw.point_cache.frame_start = max(1, self.f0 - 1)
        rbw.point_cache.frame_end = self.f1 + 1

        sc.frame_set(self.f0)
        bpy.context.view_layer.update()
        self.proxies, self.ancoras = {}, {}
        for k, (nome, qual, osso, comp, raio, massa) in enumerate(SEGMENTOS):
            alvo_m = self._matriz(qual, osso)
            o = link_new(f"rd_{nome}", _malha_capsula(f"rd_{nome}", comp, raio * escala_raio))
            o.matrix_world = alvo_m @ Matrix.Translation((0, comp / 2, 0))   # centro do segmento
            # ponto de ancoragem na cabeça do osso (é ele que os ossos copiam)
            ancora = empty(f"rda_{nome}", (0, -comp / 2, 0), parent=o, tamanho=0.02)
            self.ancoras[nome] = ancora
            o.hide_render = True
            o.display_type = "WIRE"
            _ativo(o)
            bpy.ops.rigidbody.object_add(type="ACTIVE")
            rb = o.rigid_body
            rb.collision_shape = "CONVEX_HULL"
            rb.mass = massa
            rb.friction = 0.9
            rb.restitution = 0.05
            rb.linear_damping, rb.angular_damping = amortecimento
            rb.collision_margin = 0.0
            # cada parte numa camada própria: o corpo não colide consigo mesmo
            # (os proxies começam sobrepostos nas articulações); os colisores estão em todas
            rb.collision_collections = [i == k + 1 for i in range(20)]
            self.proxies[nome] = o

        # o Bullet expulsa com violência qualquer proxy que comece dentro do piso:
        # sobe o corpo inteiro o suficiente (poucos cm, some no movimento)
        menor = min((o.matrix_world @ v.co).z for o in self.proxies.values() for v in o.data.vertices)
        self.elevacao = max(0.0, piso_z + 0.01 - menor)
        if self.elevacao:
            for o in self.proxies.values():
                o.matrix_world = Matrix.Translation((0, 0, self.elevacao)) @ o.matrix_world
            bpy.context.view_layer.update()

        for pai, filho, ax, ay, az in JUNTAS:
            a, b = self.proxies[pai], self.proxies[filho]
            j = empty(f"rdj_{pai}_{filho}", (0, 0, 0))
            bpy.context.view_layer.update()
            j.matrix_world = self.ancoras[filho].matrix_world.copy()   # articulação na cabeça do osso filho
            _ativo(j)
            bpy.ops.rigidbody.constraint_add(type="GENERIC")
            c = j.rigid_body_constraint
            c.object1, c.object2 = a, b
            c.disable_collisions = True
            for eixo in "xyz":
                setattr(c, f"use_limit_lin_{eixo}", True)
                setattr(c, f"limit_lin_{eixo}_lower", 0.0)
                setattr(c, f"limit_lin_{eixo}_upper", 0.0)
            for eixo, (lo, hi) in zip("xyz", (ax, ay, az)):
                setattr(c, f"use_limit_ang_{eixo}", True)
                setattr(c, f"limit_ang_{eixo}_lower", math.radians(lo))
                setattr(c, f"limit_ang_{eixo}_upper", math.radians(hi))

        self._ligar_ossos()
        if empurrao:
            self._vento(*empurrao)

    def _matriz(self, qual, osso):
        p = self.p
        if qual == "cabeca":
            return p.cabeca.matrix_world.copy()
        rig = p.rig if qual == "corpo" else p.rig_pernas
        return rig.matrix_world @ rig.pose.bones[osso].matrix

    def _ligar_ossos(self):
        p, f0, f1 = self.p, self.f0, self.f1

        def rampa(alvo, prop="influence"):
            key(alvo, prop, f0 - 1, 0.0)
            key(alvo, prop, f0, 1.0)
            key(alvo, prop, f1, 1.0)
            key(alvo, prop, f1 + 1, 0.0)

        def rampa_inv(alvo, prop="influence"):
            key(alvo, prop, f0 - 1, alvo.influence)
            key(alvo, prop, f0, 0.0)
            key(alvo, prop, f1, 0.0)
            key(alvo, prop, f1 + 1, 1.0)

        for nome, qual, osso, *_ in SEGMENTOS:
            prox = self.ancoras[nome]
            if qual == "cabeca":
                c = p.cabeca.constraints.new("COPY_TRANSFORMS")
            else:
                rig = p.rig if qual == "corpo" else p.rig_pernas
                c = rig.pose.bones[osso].constraints.new("COPY_TRANSFORMS")
            c.target = prox
            c.name = "ragdoll"
            rampa(c)
        # desliga IK e mira durante a física
        for lado in ("e", "d"):
            for c in p.rig.pose.bones[f"ante_{lado}"].constraints:
                if c.type == "IK":
                    rampa_inv(c)
            for c in p.rig.pose.bones[f"mao_{lado}"].constraints:
                if c.type == "DAMPED_TRACK":
                    c.influence = 0.0
                    key(c, "influence", f0, 0.0)
                    key(c, "influence", f1, 0.0)
            for c in p.rig_pernas.pose.bones[f"canela_{lado}"].constraints:
                if c.type == "IK":
                    rampa_inv(c)
        # bacia (pelve) acompanha a base do tronco
        cb = p.rig_pernas.pose.bones["bacia"].constraints.new("COPY_LOCATION")
        cb.target = self.ancoras["tronco"]
        cb.name = "ragdoll"
        rampa(cb)

    def _vento(self, direcao, forca, duracao):
        d = Vector(direcao).normalized()
        bpy.ops.object.effector_add(type="WIND", location=self.proxies["tronco"].matrix_world.translation)
        v = bpy.context.active_object
        v.name = "rd_empurrao"
        v.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        fd = v.field
        fd.strength = 0.0
        fd.keyframe_insert("strength", frame=self.f0 - 1)
        fd.strength = forca
        fd.keyframe_insert("strength", frame=self.f0)
        fd.keyframe_insert("strength", frame=self.f0 + max(1, round(duracao * bpy.context.scene.render.fps)))
        fd.strength = 0.0
        fd.keyframe_insert("strength", frame=self.f0 + max(2, round(duracao * bpy.context.scene.render.fps)) + 1)

    def assar(self):
        """Assa a simulação (necessário para renderizar quadros fora de ordem)."""
        sc = bpy.context.scene
        sc.frame_set(sc.rigidbody_world.point_cache.frame_start)
        with bpy.context.temp_override(point_cache=sc.rigidbody_world.point_cache):
            bpy.ops.ptcache.bake(bake=True)
