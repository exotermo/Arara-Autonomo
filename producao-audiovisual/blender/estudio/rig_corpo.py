"""Rig completo do personagem: coluna que dobra, joelhos, punhos e dedos com ossos.

Aplicado sobre o personagem "clássico" da v3 (que só tinha braços com IK):

- rig_bracos vira rig_corpo: + coluna_1, coluna_2, peito (filhos: braços, pescoço, cabeça).
  O tronco (moletom/pijama) deforma por pesos calculados pela altura.
- rig_pernas (filho da raiz): bacia -> coxa -> canela (IK, polo no joelho) -> pé.
  As pernas viram tubos contínuos com pesos suaves no joelho.
- Dedos: 3 falanges (polegar: 2) por dedo, malha contínua por dedo.
- Braço e antebraço com B-bones (6 segmentos): curvatura "de borracha" animável.

Pose de descanso idêntica à do clássico: sem animação nova, o boneco fica igual.
Ângulos em graus; tempos em segundos (como o resto da biblioteca).
"""
import math

import bpy
from mathutils import Matrix, Vector

from .base import fcurves, link_new, smooth, subsurf

COLUNA = (("coluna_1", -0.05, 0.13), ("coluna_2", 0.13, 0.30), ("peito", 0.30, 0.45))
CENTROS = (0.04, 0.215, 0.375)

# curvatura dos 4 dedos (indicador..mínimo) e do polegar, em graus
GESTOS = {
    "aberta": ((-5, -5, -5, -5), -10),
    "relaxada": ((25, 30, 35, 40), 10),
    "punho": ((95, 100, 100, 100), 55),
    "agarrar": ((55, 60, 65, 70), 40),
    "segurar_celular": ((50, 55, 60, 65), 35),
    "apontar": ((0, 95, 100, 100), 50),
    "joia": ((95, 100, 100, 100), -25),
    "garra": ((50, 55, 55, 50), 20),
    "espalhada": ((-20, -10, -15, -25), -30),
}


def _ativar(obj, modo=None):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    if modo:
        bpy.ops.object.mode_set(mode=modo)


def _armature_primeiro(obj, rig, nome="rig_corpo"):
    m = obj.modifiers.new(nome, "ARMATURE")
    m.object = rig
    try:
        obj.modifiers.move(len(obj.modifiers) - 1, 0)
    except (AttributeError, RuntimeError, TypeError):
        _ativar(obj)
        bpy.ops.object.modifier_move_to_index(modifier=m.name, index=0)
    return m


def _pai_osso(obj, rig, osso):
    """Torna obj filho de um osso sem mudar a posição nem o significado das chaves dele.

    Vale quando o rig está na identidade em relação ao pai antigo de obj."""
    b = rig.data.bones[osso]
    obj.parent = rig
    obj.parent_type = "BONE"
    obj.parent_bone = osso
    obj.matrix_parent_inverse = (b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted()


def _pesos_lineares(z, centros):
    """Pesos 'chapéu' ao longo de z entre centros consecutivos (soma = 1)."""
    if z <= centros[0]:
        return {0: 1.0}
    if z >= centros[-1]:
        return {len(centros) - 1: 1.0}
    for i in range(len(centros) - 1):
        a, b = centros[i], centros[i + 1]
        if a <= z <= b:
            t = (z - a) / (b - a)
            t = t * t * (3 - 2 * t)
            return {i: 1 - t, i + 1: t}
    return {0: 1.0}


def _tubo(nome, pontos, raios, lados=16, tampa=True):
    """Tubo ao longo de uma polilinha reta/curva (lista de Vector) com raios por anel."""
    verts, faces = [], []
    n = len(pontos)
    for i, (p, r) in enumerate(zip(pontos, raios)):
        d = (pontos[min(i + 1, n - 1)] - pontos[max(i - 1, 0)]).normalized()
        ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
        u = d.cross(ref).normalized()
        w = d.cross(u).normalized()
        for j in range(lados):
            a = j / lados * math.tau
            verts.append(p + (u * math.cos(a) + w * math.sin(a)) * r)
    for i in range(n - 1):
        for j in range(lados):
            a, b = i * lados + j, i * lados + (j + 1) % lados
            faces.append((a, b, b + lados, a + lados))
    if tampa:
        for idx, ponta in ((0, pontos[0]), (n - 1, pontos[-1])):
            c = len(verts)
            verts.append(ponta)
            anel = [idx * lados + j for j in range(lados)]
            for j in range(lados):
                f = (anel[j], anel[(j + 1) % lados], c)
                faces.append(f if idx else f[::-1])
    me = bpy.data.meshes.new(nome)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    return me, lados


def aplicar(p):
    """Converte um Personagem clássico em rig completo (chamado no __init__)."""
    _coluna(p)
    _bbones(p)
    _dedos(p)
    if p.pernas:
        _pernas(p)
    bpy.context.view_layer.update()


# ------------------------------------------------------------------ coluna
def _coluna(p):
    rig = p.rig
    rig.name = rig.data.name = "rig_corpo"
    _ativar(rig, "EDIT")
    eb = rig.data.edit_bones
    pai = None
    for nome, z0, z1 in COLUNA:
        b = eb.new(nome)
        b.head, b.tail, b.roll = (0, 0, z0), (0, 0, z1), 0
        if pai:
            b.parent, b.use_connect = pai, True
        pai = b
    for lado in ("e", "d"):
        eb[f"braco_{lado}"].parent = eb["peito"]
        eb[f"braco_{lado}"].use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")

    # tronco: pesos pela altura (espaço do quadril)
    tr = p.tronco
    grupos = [tr.vertex_groups.new(name=n) for n, _, _ in COLUNA]
    for v in tr.data.vertices:
        z = v.co.z + tr.location.z
        for i, w in _pesos_lineares(z, CENTROS).items():
            if w > 1e-4:
                grupos[i].add([v.index], w, "REPLACE")
    _armature_primeiro(tr, rig)

    # peças rígidas presas ao quadril passam a seguir o osso mais próximo
    for o in list(p.quadril.children):
        if o in (rig, tr) or o.name.startswith("manga_") or o.parent_type == "BONE":
            continue
        z = o.location.z
        osso = "coluna_1" if z < 0.13 else ("coluna_2" if z < 0.30 else "peito")
        _pai_osso(o, rig, osso)
    p.ossos_coluna = [n for n, _, _ in COLUNA]


# ------------------------------------------------------------------ braços de borracha
def _bbones(p):
    for lado in ("e", "d"):
        for n in (f"braco_{lado}", f"ante_{lado}"):
            b = p.rig.data.bones[n]
            b.bbone_segments = 6
            b.bbone_easein = b.bbone_easeout = 1.0


# ------------------------------------------------------------------ dedos
def _dedos(p):
    rig = p.rig
    planos = {}   # lado -> lista de (nomes_ossos, matriz no espaço do rig, comprimentos, raio)
    apagar = []
    for lado in ("e", "d"):
        planos[lado] = []
        for k, (p1, p2) in enumerate(p.dedos[lado]):
            # pose de DESCANSO: osso da mão em repouso + transformação local do empty
            # (a matriz de mundo já viria dobrada pelo IK dos braços)
            mb = rig.data.bones[f"mao_{lado}"]
            m = mb.matrix_local @ Matrix.Translation((0, mb.length, 0)) @ p1.matrix_parent_inverse @ p1.matrix_basis
            if p2 is not None:
                comp = p2.location.y
                L = comp * 1.85
                partes = (0.44 * L, 0.32 * L, 0.24 * L)
                nomes = tuple(f"dedo_{lado}_{k}_{i + 1}" for i in range(3))
                raio = 0.0115
            else:
                partes = (0.026, 0.022)
                nomes = (f"polegar_{lado}_1", f"polegar_{lado}_2")
                raio = 0.0128
            planos[lado].append((nomes, m, partes, raio))
            for o in (p1, *(p1.children_recursive)):
                apagar.append(o)

    _ativar(rig, "EDIT")
    eb = rig.data.edit_bones
    for lado, lista in planos.items():
        for nomes, m, partes, _ in lista:
            origem = m.to_translation()
            eixo_y = (m.to_3x3() @ Vector((0, 1, 0))).normalized()
            eixo_z = (m.to_3x3() @ Vector((0, 0, 1))).normalized()
            pai, cab = eb[f"mao_{lado}"], origem
            for nome, comp in zip(nomes, partes):
                b = eb.new(nome)
                b.head, b.tail = cab, cab + eixo_y * comp
                b.align_roll(eixo_z)
                b.parent = pai
                b.use_connect = pai.name != f"mao_{lado}"
                pai, cab = b, b.tail
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in apagar:
        bpy.data.objects.remove(o, do_unlink=True)

    # malha contínua por dedo, pesada pelas falanges
    p.ossos_dedos = {}
    for lado, lista in planos.items():
        p.ossos_dedos[lado] = []
        for nomes, m, partes, raio in lista:
            origem = m.to_translation()
            eixo_y = (m.to_3x3() @ Vector((0, 1, 0))).normalized()
            total = sum(partes)
            n_aneis = 14
            ds = [total * i / (n_aneis - 1) for i in range(n_aneis)]
            pontos = [origem + eixo_y * d for d in ds]
            raios = []
            for d in ds:
                t = d / total
                r = raio * (1.0 - 0.12 * t)
                if t > 0.82:   # ponta arredondada
                    r *= math.sqrt(max(0.05, 1 - ((t - 0.82) / 0.18) ** 2))
                raios.append(r)
            me, lados = _tubo(nomes[0], pontos, raios, 12)
            o = link_new(nomes[0] + "_malha", me, rig)
            o.data.materials.append(p.M["pele"])
            smooth(o)
            grupos = [o.vertex_groups.new(name=n) for n in nomes]
            juntas = [sum(partes[:i + 1]) for i in range(len(partes) - 1)]
            centros = [sum(partes[:i]) + partes[i] / 2 for i in range(len(partes))]
            for v in o.data.vertices:
                d = (Vector(v.co) - origem).dot(eixo_y)
                pesos = _pesos_lineares(d, centros)
                for i, w in pesos.items():
                    grupos[i].add([v.index], w, "REPLACE")
            _armature_primeiro(o, rig)
            subsurf(o, 1)
            p.ossos_dedos[lado].append(nomes)
            del juntas


# ------------------------------------------------------------------ pernas
def _pernas(p):
    raiz = p.raiz
    arm = bpy.data.armatures.new("rig_pernas")
    rig = link_new("rig_pernas", arm, raiz)
    _ativar(rig, "EDIT")
    eb = arm.edit_bones
    bacia = eb.new("bacia")
    bacia.head, bacia.tail = (0, 0, 0.66), (0, 0, 0.76)
    for lado, s in (("e", -1), ("d", 1)):
        x = 0.095 * s
        c = eb.new(f"coxa_{lado}")
        c.head, c.tail, c.roll = (x, 0, 0.72), (x, -0.012, 0.42), 0
        c.parent = bacia
        k = eb.new(f"canela_{lado}")
        k.head, k.tail, k.roll = (x, -0.012, 0.42), (x, 0, 0.11), 0
        k.parent, k.use_connect = c, True
        pe = eb.new(f"pe_{lado}")
        pe.head, pe.tail = (x, 0, 0.11), (0.1 * s, -0.13, 0.06)
        pe.parent, pe.use_connect = k, True
    bpy.ops.object.mode_set(mode="OBJECT")
    p.rig_pernas = rig
    p.alvos_pe, p.polos_joelho = {}, {}
    from .base import empty
    for lado, s in (("e", -1), ("d", 1)):
        alvo = empty(f"alvo_pe_{lado}", (0.095 * s, 0, 0.11), parent=raiz)
        polo = empty(f"polo_joelho_{lado}", (0.095 * s, -0.6, 0.42), parent=raiz)
        ik = rig.pose.bones[f"canela_{lado}"].constraints.new("IK")
        ik.target, ik.pole_target, ik.chain_count = alvo, polo, 2
        ik.pole_angle = math.radians(-90)
        p.alvos_pe[lado], p.polos_joelho[lado] = alvo, polo

    # tubos das pernas no lugar dos cones
    for lado, s in (("e", -1), ("d", 1)):
        x = 0.095 * s
        cone = bpy.data.objects.get(f"perna_{s}")
        n = 30
        zs = [0.735 - (0.735 - 0.115) * i / (n - 1) for i in range(n)]
        pontos = [Vector((x, -0.012 * (1 - abs(z - 0.42) / 0.31), z)) for z in zs]
        raios = [0.07 + 0.02 * (z - 0.115) / 0.62 for z in zs]
        me, _ = _tubo(f"perna_{lado}", pontos, raios, 24, tampa=False)
        o = link_new(f"perna_{lado}", me, raiz)
        o.data.materials.append(p.M["calca"])
        smooth(o)
        gc, gk = o.vertex_groups.new(name=f"coxa_{lado}"), o.vertex_groups.new(name=f"canela_{lado}")
        for v in o.data.vertices:
            w = min(1.0, max(0.0, (0.47 - v.co.z) / 0.1))
            if w < 1:
                gc.add([v.index], 1 - w, "REPLACE")
            if w > 0:
                gk.add([v.index], w, "REPLACE")
        _armature_primeiro(o, rig)
        subsurf(o, 1)
        if cone:
            bpy.data.objects.remove(cone, do_unlink=True)
        for nome, osso in ((f"barra_{s}", f"canela_{lado}"), (f"tenis_{s}", f"pe_{lado}"), (f"sola_{s}", f"pe_{lado}"),
                           (f"faixa_tenis_{s}", f"pe_{lado}"), (f"pe_{s}", f"pe_{lado}")):
            ob = bpy.data.objects.get(nome)
            if ob and ob.parent == raiz:
                _pai_osso(ob, rig, osso)
    q = bpy.data.objects.get("quadril_calca")
    if q and q.parent == raiz:
        _pai_osso(q, rig, "bacia")


# ------------------------------------------------------------------ animação
def _rot_osso(rig, osso, fr, x=0.0, y=0.0, z=0.0):
    pb = rig.pose.bones[osso]
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = (math.radians(x), math.radians(y), math.radians(z))
    pb.keyframe_insert("rotation_euler", frame=fr)


def coluna(p, seg, flexao=0.0, lateral=0.0, torcao=0.0):
    """flexao > 0 dobra para a frente; lateral > 0 inclina para a direita do boneco; torcao gira."""
    fr = p.F(seg)
    for n in p.ossos_coluna:
        _rot_osso(p.rig, n, fr, flexao / 3, torcao / 3, -lateral / 3)


def dedos(p, lado, seg, curvas, polegar=0.0):
    fr = p.F(seg)
    for nomes, c in zip(p.ossos_dedos[lado][:4], curvas):
        for n, f in zip(nomes, (0.8, 0.95, 0.65)):
            _rot_osso(p.rig, n, fr, -c * f)
    pol = p.ossos_dedos[lado][4]
    for n, f in zip(pol, (1.0, 0.7)):
        _rot_osso(p.rig, n, fr, -polegar * f)


def gesto(p, lado, seg, nome):
    curvas, pol = GESTOS[nome]
    dedos(p, lado, seg, curvas, pol)


def borracha(p, lado, seg, curva=0.0):
    """Curva o braço inteiro como mangueira (m de deslocamento dos manipuladores)."""
    fr = p.F(seg)
    for n in (f"braco_{lado}", f"ante_{lado}"):
        pb = p.rig.pose.bones[n]
        for at in ("bbone_curveinz", "bbone_curveoutz"):
            setattr(pb, at, curva)
            pb.keyframe_insert(at, frame=fr)


def perna(p, lado, seg, pe=None, joelho=None):
    from .base import loc
    if pe is not None:
        loc(p.alvos_pe[lado], p.F(seg), *pe)
    if joelho is not None:
        loc(p.polos_joelho[lado], p.F(seg), *joelho)


def atraso_secundario(p, lado, ini, fim, ganho=900.0, limite=55.0, passo=2):
    """O punho 'arrasta' atrás do movimento do braço (overlap): flexiona contra a
    velocidade do alvo da mão. Lê as curvas do alvo, sem avaliar a cena."""
    alvo = p.alvos[lado]
    ad = alvo.animation_data
    if not ad or not ad.action:
        return
    curvas = {fc.array_index: fc for fc in fcurves(ad.action) if fc.data_path == "location"}
    if len(curvas) < 3:
        return

    def pos(f):
        return Vector([curvas[i].evaluate(f) for i in range(3)])
    f0, f1 = p.F(ini), p.F(fim)
    for f in range(f0, f1 + 1, passo):
        vel = (pos(f + 1) - pos(f - 1)) / 2   # m por quadro
        flex = max(-limite, min(limite, -vel.z * ganho))
        desvio = max(-limite, min(limite, vel.x * ganho * (1 if lado == "d" else -1)))
        _rot_osso(p.rig, f"mao_{lado}", f, flex, 0, desvio)
