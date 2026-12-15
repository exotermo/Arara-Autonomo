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


def _meio_z(obj):
    """Meia altura do objeto (com os filhos) no espaço dele: o ativo tem origem na base."""
    inv = obj.matrix_world.inverted()
    zs = [(inv @ (o.matrix_world @ Vector(c))).z for o in [obj, *obj.children_recursive] if o.type == "MESH"
          for c in o.bound_box]
    return (min(zs) + max(zs)) / 2 if zs else 0.0


def _centro_mundo(obj):
    pts = [o.matrix_world @ Vector(c) for o in [obj, *obj.children_recursive] if o.type == "MESH" for c in o.bound_box]
    return sum(pts, Vector()) / len(pts) if pts else obj.matrix_world.translation.copy()


def _pegada(obj, lado, fr):
    """Constraint de pegar ativa nesse quadro (influência 1), ou None."""
    for c in reversed([c for c in obj.constraints if c.type == "CHILD_OF" and c.name.startswith(f"pegar_{lado}_")]):
        if int(c.name.rsplit("_", 1)[1]) <= fr:
            ad = obj.animation_data
            fc = next((f for f in fcurves_de(ad.action) if f.data_path == f'constraints["{c.name}"].influence'), None) \
                if ad and ad.action else None
            if fc is None or fc.evaluate(fr) > 0.5:
                return c
            return None
    return None


def fcurves_de(action):
    from ..base import fcurves
    return fcurves(action)


POLO_APRESENTAR = {"d": (0.75, 0.25, 0.0), "e": (-0.75, 0.25, 0.0)}   # espaço do quadril
ALCANCE = 0.62   # m do ombro até onde a mão chega sem esticar o braço de forma estranha
ALCANCE_APRESENTAR = 0.40   # m do ombro até o produto apresentado (o braço inteiro tem ~0,49 m): cotovelo ~110°


@acao("mostrar_produto", "maos", "Pega o produto (se ainda não estiver na mão) e o apresenta diante do peito, preso à "
      "mão, com a frente (-Y do objeto) virada para a câmera.", None,
      {"obj": "objeto (raiz do produto)", "seg": "s", "camera": "posição (mundo)", "lado": "d",
       "distancia": 0.42, "altura": 1.12, "lateral": "0.0 (positivo = lado da mão)", "antecedencia": 0.5})
def mostrar_produto(p, obj, seg, camera, lado="d", distancia=0.42, altura=1.12, antecedencia=0.5, lateral=0.0):
    """O produto fica PRESO na mão (Child Of): a mão e ele nunca se separam.

    Se o produto ainda não está na mão, a mão vai até ele `antecedencia` segundos antes, pega e traz até o peito;
    o produto precisa estar ao alcance (ValueError se não: aproxime o personagem ou chame pegar() antes).
    altura (m, na raiz) e lateral (m, POSITIVO = para o lado da mão que segura) tiram o produto da faixa da legenda e
    de cima da boca. Até 14/12/2026 o sinal era invertido (positivo cruzava o corpo); cenas antigas usavam negativo.
    Depois de apresentar, para tremer ou balançar, anime só p.alvo(): o produto acompanha. Não chame
    mostrar_produto de novo a cada poucos quadros."""
    T = p.t
    fr = T.F(seg)
    inv_raiz = lambda: p.raiz.matrix_world.inverted()  # noqa: E731
    c = _pegada(obj, lado, fr)
    if c is None:
        t_pega = seg - antecedencia
        _avaliar(p, t_pega)
        ponto = _centro_mundo(obj)
        ombro = p.rig.matrix_world @ p.rig.pose.bones[f"braco_{lado}"].head
        if (ponto - ombro).length > ALCANCE:
            raise ValueError(f"mostrar_produto: {obj.name} está a {(ponto - ombro).length:.2f} m do ombro em "
                             f"{t_pega:.2f}s (alcance {ALCANCE} m); aproxime o personagem ou use pegar() antes")
        p.alvo(lado, t_pega, *(inv_raiz() @ ponto))
        p.gesto(lado, t_pega, "agarrar")
        c = pegar(p, obj, lado, t_pega)
    # pose de apresentação: diante do peito, virado para a câmera
    _avaliar(p, seg)
    peito = p.raiz.matrix_world @ Vector((0, 0, altura))
    para_cam = (Vector(camera) - peito)
    para_cam.z *= 0.3
    para_cam.normalize()
    pos = peito + para_cam * distancia
    s = 1 if lado == "d" else -1
    if lateral:
        # para o lado da mão NA IMAGEM: ao longo da direita da câmera, no sentido em que fica o lado da mão do
        # personagem (+X da raiz é o lado "d"). Assim o produto sai de cima do rosto em qualquer ângulo de câmera e
        # nunca cruza o corpo; com a câmera de lado (lado da mão para a frente/trás) vale o lado do personagem.
        lado_mao = p.raiz.matrix_world.to_3x3() @ Vector((s, 0, 0))
        lado_mao.z = 0
        lado_mao.normalize()
        direita_cam = Vector((-para_cam.y, para_cam.x, 0)).normalized()
        k = direita_cam.dot(lado_mao)
        de_lado = direita_cam * (1 if k >= 0 else -1) if abs(k) > 0.35 else lado_mao
        pos = pos + de_lado * lateral          # positivo: para o lado da mão que segura
    # dentro do alcance com o cotovelo dobrado: distância + lateral + altura somadas (câmera em diagonal) passavam do
    # comprimento do braço e ele ficava reto (BRACO_DURO)
    ombro = p.rig.matrix_world @ p.rig.pose.bones[f"braco_{lado}"].head
    if (pos - ombro).length > ALCANCE_APRESENTAR:
        pos = ombro + (pos - ombro).normalized() * ALCANCE_APRESENTAR
    y = -(Vector(camera) - pos).normalized()
    z = Vector((0, 0, 1))
    z = (z - y * z.dot(y)).normalized()
    x = y.cross(z)
    rot = Matrix((x, y, z)).transposed()
    borda = pos + x * (0.07 * s) - z * 0.03
    p.alvo(lado, seg, *(inv_raiz() @ borda))
    polo = p.polos[lado]
    _avaliar(p, seg - antecedencia)
    polo.keyframe_insert("location", frame=T.F(seg - antecedencia))   # até aqui o cotovelo segue como estava
    _avaliar(p, seg)
    p.polo(lado, seg, *POLO_APRESENTAR[lado])      # cotovelo para fora: não afunda na lateral do tronco
    p.mira(lado, seg, 1.0, inv_raiz() @ (pos + z * 0.4))
    p.gesto(lado, seg, "agarrar")
    # com a mão já no lugar, corrige a base do objeto DENTRO da pegada para ele ficar de frente para a câmera
    _avaliar(p, seg)
    desejada = Matrix.Translation(pos - rot @ Vector((0, 0, _meio_z(obj)))) @ rot.to_4x4()
    osso = p.rig.matrix_world @ p.rig.pose.bones[c.subtarget].matrix
    base = (osso @ c.inverse_matrix).inverted() @ desejada
    loc_, rot_, _ = base.decompose()
    obj.location = loc_
    obj.rotation_euler = rot_.to_euler("XYZ", obj.rotation_euler)
    obj.keyframe_insert("location", frame=fr)
    obj.keyframe_insert("rotation_euler", frame=fr)
    return pos


@acao("baixar_produto", "maos", "Depois de mostrar_produto, desce o produto (ainda preso na mão) para o lado do peito: "
      "o braço não fica erguido o vídeo todo e o rosto fica livre.", None,
      {"seg": "s (início da descida)", "lado": "d", "altura": 0.98, "lateral": 0.22, "frente": 0.32, "dur": 0.45})
def baixar_produto(p, seg, lado="d", altura=0.98, lateral=0.22, frente=0.32, dur=0.45):
    """altura/lateral/frente no espaço da raiz (lateral positivo = lado da mão). Chame ~2 s depois de
    mostrar_produto. Os padrões deixam o cotovelo dobrado (mão perto do quadril, à frente): lateral acima de ~0,35
    estica o braço para o lado e a esteira reprova com BRACO_DURO. Depois, use segurar_vivo para a mão não
    congelar. Para mostrar de novo, anime p.alvo() (o produto acompanha); não chame mostrar_produto de novo."""
    s = 1 if lado == "d" else -1
    _avaliar(p, seg)
    atual = p.alvos[lado].location.copy()
    p.alvo(lado, seg, *atual, livre=True)                      # segura onde está até começar a descer
    p.polos[lado].keyframe_insert("location", frame=p.t.F(seg))
    m, _ = p.miras[lado]
    m.keyframe_insert("location", frame=p.t.F(seg))
    fim = seg + dur
    p.alvo(lado, fim, lateral * s, -frente, altura)
    p.polo(lado, fim, *POLO_APRESENTAR[lado])
    p.mira(lado, fim, 1.0, (lateral * s, -frente - 0.15, altura + 0.45))
    return fim


@acao("usar_produto", "maos", "Mostra o produto EM USO (ex.: o pedaço de fita fechado no feixe de cabos) em close, "
      "preso à mão, ao lado da cabeça: acima da faixa da legenda e longe da boca. Use com cam.close_produto().", None,
      {"obj": "objeto do uso (raiz)", "seg": "s", "camera": "posição (mundo)", "lado": "d", "altura": 1.25,
       "lateral": 0.4, "distancia": 0.22})
def usar_produto(p, obj, seg, camera, lado="d", altura=1.25, lateral=0.4, distancia=0.22, antecedencia=0.5):
    """mostrar_produto com a pose do close de uso: na altura do ombro (altura ~1,25 m na raiz, logo abaixo do queixo:
    mais alto, com a câmera em diagonal, ele cobre o rosto) e para o lado da mão
    (lateral positivo), para caber no terço de cima do quadro junto com o rosto. Baixe com baixar_produto ~2 s
    depois. Devolve a posição (mundo) do objeto."""
    return mostrar_produto(p, obj, seg, camera, lado=lado, distancia=distancia, altura=altura,
                           antecedencia=antecedencia, lateral=lateral)


@acao("segurar_vivo", "maos", "Mão que segura algo (produto baixado) balança de leve até o fim do trecho: sem isso o "
      "braço fica congelado no ar e a esteira reprova com BRACO_DURO.", None,
      {"lado": "d", "ini": "s", "fim": "s", "amplitude": 0.025, "periodo": 1.6})
def segurar_vivo(p, lado, ini, fim, amplitude=0.025, periodo=1.6):
    """Balanço suave do alvo da mão em torno de onde ela está em `ini` (sobe e desce + leve vai e vem)."""
    import math
    _avaliar(p, ini)
    a = p.alvos[lado].location.copy()
    t, k = ini, 0
    while t <= fim:
        fase = k * math.pi / 2
        p.alvo(lado, t, a.x + amplitude * 0.5 * math.sin(fase), a.y + amplitude * 0.3 * math.cos(fase),
               a.z + amplitude * math.sin(fase))
        t += periodo / 4
        k += 1
    return t
