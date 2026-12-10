"""Mãos e objetos (generalizado do episódio 01): segurar o celular, pegar/soltar, apontar e
mostrar o produto para a câmera.

    from estudio.animacao import maos as H
    H.celular_na_mao(p, cel.raiz, seg)                  # celular filho da raiz do personagem
    H.pegar(p, copo, "d", 2.0); H.soltar(p, copo, "d", 3.5)
    H.mostrar_produto(p, rolo, 4.0, cam.obj.location)
"""
import math

import bpy
from mathutils import Matrix, Vector

from .registro import acao


def _avaliar(p, seg):
    sc = bpy.context.scene
    sc.frame_set(p.t.F(seg))
    bpy.context.view_layer.update()


def euler_de(eixo_z, frente):
    """Rotação da raiz: eixo_z = direção da cabeça (+Z local); frente = para onde o rosto olha (-Y local)."""
    z = Vector(eixo_z).normalized()
    y = -Vector(frente).normalized()
    x = y.cross(z)
    return Matrix((x, y, z)).transposed().to_euler("XYZ")


def raiz(p, seg, pos, eul):
    """Chaveia posição e rotação da raiz."""
    fr = p.t.F(seg)
    p.raiz.location = pos
    p.raiz.rotation_euler = eul
    p.raiz.keyframe_insert("location", frame=fr)
    p.raiz.keyframe_insert("rotation_euler", frame=fr)


def mundo_para_raiz(p, seg, ponto):
    _avaliar(p, seg)
    return p.raiz.matrix_world.inverted() @ Vector(ponto)


def no_rosto(p, seg, dist=0.33, dz=-0.04, dx=0.0):
    """Avalia a cabeça no instante e devolve (ponto à frente do rosto, cima, centro da cabeça, esquerda),
    tudo no espaço da raiz."""
    _avaliar(p, seg)
    mh = p.cabeca.matrix_world
    inv = p.raiz.matrix_world.inverted()
    frente = inv @ (mh @ Vector((dx, -dist, dz)))
    cima = (inv.to_3x3() @ (mh.to_3x3() @ Vector((0, 0, 1)))).normalized()
    centro = inv @ (mh @ Vector((0, -0.05, 0.03)))
    esquerda = (inv.to_3x3() @ (mh.to_3x3() @ Vector((-1, 0, 0)))).normalized()
    return frente, cima, centro, esquerda


def pose_objeto(p, obj, seg, pos_local, cima_local, alvo_local=None, rolagem=0.0):
    """Objeto filho da raiz: posição e orientação no espaço da raiz; a face -Y do objeto (tela,
    frente do produto) aponta para alvo_local."""
    fr = p.t.F(seg)
    pos = Vector(pos_local)
    cima = Vector(cima_local).normalized()
    y = -(Vector(alvo_local) - pos).normalized() if alvo_local is not None else Vector((0, 1, 0))
    z = (cima - y * cima.dot(y)).normalized()
    x = y.cross(z)
    m = Matrix((x, y, z)).transposed()
    if rolagem:
        m = m @ Matrix.Rotation(math.radians(rolagem), 3, "Y")
    obj.location = pos
    obj.rotation_euler = m.to_euler("XYZ", obj.rotation_euler)
    obj.keyframe_insert("location", frame=fr)
    obj.keyframe_insert("rotation_euler", frame=fr)


@acao("segurar", "maos", "Mão segura um objeto plano (celular) por baixo ou pela borda (lateral).", None,
      {"seg": "s", "lado": "e|d", "pos/cima/alvo": "espaço da raiz", "grip": "(4 curvas)", "lateral": None})
def segurar(p, seg, lado, pos, cima, alvo, grip=(40, 45, 50, 55), lateral=None):
    pos, cima = Vector(pos), Vector(cima).normalized()
    costas = -(Vector(alvo) - pos).normalized()
    if lateral is None:
        p.alvo(lado, seg, *(pos - cima * 0.075 + costas * 0.025))
        p.mira(lado, seg, 1.0, pos + cima * 0.3 + costas * 0.03)
    else:
        lat = Vector(lateral).normalized()
        p.alvo(lado, seg, *(pos + lat * 0.085 - cima * 0.02 + costas * 0.03))
        p.mira(lado, seg, 1.0, pos - lat * 0.3 + costas * 0.02)
    p.dedos_pose(lado, seg, grip, 40)


@acao("celular_na_mao", "maos", "Celular diante do rosto, tela para ele, seguro pela borda (capinha visível).", None,
      {"seg": "s", "lado": "e", "dist": 0.27, "dz": -0.17, "dx": -0.15, "rolagem": 0.0})
def celular_na_mao(p, cel_raiz, seg, lado="e", dist=0.27, dz=-0.17, dx=-0.15, rolagem=0.0):
    f, cima, centro, esq = no_rosto(p, seg, dist, dz, dx)
    pose_objeto(p, cel_raiz, seg, f, cima, centro, rolagem)
    segurar(p, seg, lado, f, cima, centro, lateral=esq if lado == "e" else -esq)
    return f, cima, centro


def _osso_mao(p, lado):
    return f"mao_{lado}"


@acao("pegar", "maos", "Prende o objeto na mão a partir do instante (Child Of com inversa calculada: sem salto).",
      None, {"obj": "objeto", "lado": "e|d", "seg": "s"})
def pegar(p, obj, lado, seg):
    T = p.t
    fr = T.F(seg)
    _avaliar(p, seg)
    mundo = obj.matrix_world.copy()
    c = obj.constraints.new("CHILD_OF")
    c.name = f"pegar_{lado}_{fr}"
    c.target = p.rig
    c.subtarget = _osso_mao(p, lado)
    bpy.context.view_layer.update()
    osso = p.rig.matrix_world @ p.rig.pose.bones[c.subtarget].matrix
    c.inverse_matrix = osso.inverted()          # como o "Set Inverse": nesse quadro nada se move
    del mundo
    c.influence = 0.0
    c.keyframe_insert("influence", frame=fr - 1)
    c.influence = 1.0
    c.keyframe_insert("influence", frame=fr)
    # o objeto para de se mover sozinho enquanto está na mão
    for caminho in ("location", "rotation_euler"):
        obj.keyframe_insert(caminho, frame=fr)
    return c


@acao("soltar", "maos", "Solta o objeto: ele fica exatamente onde estava naquele quadro (depois anime a queda).",
      None, {"obj": "objeto", "lado": "e|d", "seg": "s"})
def soltar(p, obj, lado, seg):
    T = p.t
    fr = T.F(seg)
    cs = [c for c in obj.constraints if c.type == "CHILD_OF" and c.name.startswith(f"pegar_{lado}_")]
    if not cs:
        raise ValueError(f"{obj.name} não está na mão {lado}")
    c = cs[-1]
    _avaliar(p, seg)
    mundo = obj.matrix_world.copy()
    pai = obj.parent.matrix_world @ obj.matrix_parent_inverse if obj.parent else Matrix.Identity(4)
    basis = pai.inverted() @ mundo
    c.keyframe_insert("influence", frame=fr - 1)
    c.influence = 0.0
    c.keyframe_insert("influence", frame=fr)
    obj.keyframe_insert("location", frame=fr - 1)       # segura a base enquanto ainda está na mão
    obj.keyframe_insert("rotation_euler", frame=fr - 1)
    loc_, rot_, _ = basis.decompose()
    obj.location = loc_
    obj.rotation_euler = rot_.to_euler("XYZ", obj.rotation_euler)
    obj.keyframe_insert("location", frame=fr)
    obj.keyframe_insert("rotation_euler", frame=fr)
    return mundo


@acao("apontar_para", "maos", "Estica o braço e aponta o indicador para um ponto do mundo.", None,
      {"lado": "e|d", "seg": "s", "ponto": "(x, y, z) mundo", "alcance": 0.44})
def apontar_para(p, lado, seg, ponto, alcance=0.44):
    _avaliar(p, seg)
    ombro = p.rig.matrix_world @ p.rig.pose.bones[f"braco_{lado}"].head
    d = (Vector(ponto) - ombro).normalized()
    alvo_mundo = ombro + d * alcance
    inv = p.raiz.matrix_world.inverted()
    p.alvo(lado, seg, *(inv @ alvo_mundo))
    p.mira(lado, seg, 1.0, inv @ Vector(ponto))
    p.gesto(lado, seg, "apontar")
    return alvo_mundo


@acao("mostrar_produto", "maos", "Segura o produto diante do peito com a frente (-Y do objeto) virada para a câmera.",
      None, {"obj": "objeto (raiz do produto)", "seg": "s", "camera": "posição (mundo)", "lado": "d",
             "distancia": 0.34})
def _meio_z(obj):
    """Meia altura do objeto (com os filhos) no espaço dele: o ativo tem origem na base."""
    inv = obj.matrix_world.inverted()
    zs = [(inv @ (o.matrix_world @ Vector(c))).z for o in [obj, *obj.children_recursive] if o.type == "MESH"
          for c in o.bound_box]
    return (min(zs) + max(zs)) / 2 if zs else 0.0


def mostrar_produto(p, obj, seg, camera, lado="d", distancia=0.34, altura=1.12):
    """O objeto é posicionado no MUNDO (sem pai) e a mão vai até a borda dele. A pose atual do
    objeto é chaveada 8 quadros antes (ele sai de onde estava, sem 'vazar' para trás)."""
    fr0 = p.t.F(seg) - 8
    _avaliar(p, p.t.S(fr0))
    obj.keyframe_insert("location", frame=fr0)
    obj.keyframe_insert("rotation_euler", frame=fr0)
    _avaliar(p, seg)
    peito = p.raiz.matrix_world @ Vector((0, 0, altura))
    para_cam = (Vector(camera) - peito)
    para_cam.z *= 0.3
    para_cam.normalize()
    pos = peito + para_cam * distancia
    y = -(Vector(camera) - pos).normalized()
    z = Vector((0, 0, 1))
    z = (z - y * z.dot(y)).normalized()
    x = y.cross(z)
    fr = p.t.F(seg)
    rot = Matrix((x, y, z)).transposed()
    obj.location = pos - rot @ Vector((0, 0, _meio_z(obj)))     # o MEIO do objeto fica diante do peito
    obj.rotation_euler = rot.to_euler("XYZ")
    obj.keyframe_insert("location", frame=fr)
    obj.keyframe_insert("rotation_euler", frame=fr)
    inv = p.raiz.matrix_world.inverted()
    s = 1 if lado == "d" else -1
    borda = pos + x * (0.07 * s) - z * 0.03
    p.alvo(lado, seg, *(inv @ borda))
    p.mira(lado, seg, 1.0, inv @ (pos + z * 0.4))
    p.gesto(lado, seg, "agarrar")
    return pos
