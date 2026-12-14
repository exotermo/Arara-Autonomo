"""Rig completo do personagem: coluna que dobra, joelhos, punhos e dedos com ossos.

Aplicado sobre o personagem "clássico" da v3 (que só tinha braços com IK):

- rig_bracos vira rig_corpo: + coluna_1, coluna_2, peito (filhos: braços, pescoço, cabeça).
  O tronco (moletom/pijama) deforma por pesos calculados pela altura.
- rig_pernas (filho da raiz): bacia -> coxa -> canela (IK, polo no joelho) -> pé.
  As pernas viram tubos contínuos com pesos suaves no joelho.
- Dedos: 3 falanges (polegar: 2) por dedo, malha contínua por dedo.
- Braço com cotovelo articulado (pré-dobra + polo), pulso de pele e punho limitado; B-bones
  (6 segmentos) retos por padrão: a curva "de borracha" só aparece com borracha().

Pose de descanso parecida com a do clássico (tronco, cabeça e pernas iguais; braço, punho e mão
refeitos no marco 033). O clássico continua idêntico à v3.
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
    _cotovelo(p)
    _bbones(p)
    _mangas(p)
    _dedos(p)
    _limites_punho(p)
    if p.pernas:
        _pernas(p)
    if getattr(p, "avental", False):
        _avental(p)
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


# ------------------------------------------------------------------ cotovelo
POLO_DESCANSO = (0.6, 0.25, 0.0)   # espaço do quadril: cotovelo para fora e um pouco para trás
PRE_DOBRA = 0.02   # m: cotovelo recuado no descanso (sem isso o IK não dobra a cadeia reta)


def _cotovelo(p):
    """Recua o cotovelo alguns cm no descanso: com a cadeia reta o IK só aponta o braço
    (o "boneco de posto"); com a pré-dobra ele dobra no cotovelo, para o lado do polo
    (pole_angle 180° no "d" e 0° no "e", espelhado: o cotovelo aponta PARA o polo)."""
    _ativar(p.rig, "EDIT")
    eb = p.rig.data.edit_bones
    for lado in ("e", "d"):
        eb[f"ante_{lado}"].head.y += PRE_DOBRA      # conectado: move junto a ponta do braço
    bpy.ops.object.mode_set(mode="OBJECT")
    for lado, s in (("e", -1), ("d", 1)):
        # Os ossos do lado "e" são espelhados: com 180° o cotovelo esquerdo apontava para LONGE do polo (para dentro e
        # para a frente: o "braço quebrado" do episódio de 14/12/2026). 0° no "e" deixa os dois cotovelos espelhados.
        p.rig.pose.bones[f"ante_{lado}"].constraints["IK"].pole_angle = math.pi if lado == "d" else 0.0
        p.polos[lado].location = POLO_DESCANSO[0] * s, POLO_DESCANSO[1], POLO_DESCANSO[2]


# ------------------------------------------------------------------ mangas, cotovelo e pulso
MISTURA_COTOVELO = 0.025   # m: faixa de transição de pesos no cotovelo (antes 0,09: "mangueira")
MISTURA_PULSO = 0.018
CORTE_MANGA_CURTA = 0.13   # m a partir do ombro


def _suave(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def _malha_braco(p, nome, lado, x0, x1, raio, mat_de, pesos_de, aneis=40, lados=24, saliencia=None):
    """Tubo ao longo do braço (espaço do rig/quadril), seguindo a linha dos ossos no descanso.

    raio(x) -> m; mat_de(x) -> índice de material; pesos_de(x) -> {osso: peso};
    saliencia(x, a) -> fator extra no raio (a = ângulo; a=pi aponta para trás, +Y)."""
    s = -1 if lado == "e" else 1
    ombro, cot, pulso = 0.19, 0.19 + p.L_BRACO, 0.19 + p.L_BRACO + p.L_ANTE
    def eixo_y(x):   # cotovelo recuado PRE_DOBRA (linha dos ossos)
        if x <= cot:
            return PRE_DOBRA * max(0.0, (x - ombro) / (cot - ombro))
        return PRE_DOBRA * max(0.0, (pulso - x) / (pulso - cot))
    verts, faces, xs = [], [], []
    for i in range(aneis):
        x = x0 + (x1 - x0) * i / (aneis - 1)
        xs.append(x)
        r = raio(x)
        for j in range(lados):
            a = j / lados * math.tau
            rr = r * (saliencia(x, a) if saliencia else 1.0)
            verts.append((x * s, eixo_y(x) - rr * math.cos(a), p.OMBRO - rr * math.sin(a)))
    for i in range(aneis - 1):
        for j in range(lados):
            a, b = i * lados + j, i * lados + (j + 1) % lados
            faces.append((a, b, b + lados, a + lados) if s > 0 else (a + lados, b + lados, b, a))
    me = bpy.data.meshes.new(nome)
    me.from_pydata(verts, [], faces)
    o = link_new(nome, me, p.quadril)
    mats = [mat_de((xs[i] + xs[i + 1]) / 2) for i in range(aneis - 1)]
    usados = []
    for k in mats:
        if k not in usados:
            usados.append(k)
    for k in usados:
        o.data.materials.append(k)
    for i in range(aneis - 1):
        for j in range(lados):
            o.data.polygons[i * lados + j].material_index = usados.index(mats[i])
    smooth(o)
    grupos = {}
    for i, x in enumerate(xs):
        for osso, w in pesos_de(x).items():
            if w <= 1e-4:
                continue
            g = grupos.get(osso) or o.vertex_groups.new(name=osso)
            grupos[osso] = g
            g.add(list(range(i * lados, (i + 1) * lados)), w, "REPLACE")
    m = o.modifiers.new("rig", "ARMATURE")
    m.object = p.rig
    m.use_deform_preserve_volume = True    # quatérnio duplo: a dobra não afina
    subsurf(o, 1)
    return o


def _mangas(p):
    """Troca a manga-mangueira por braço articulado: quina no cotovelo, volume preservado,
    saliência do cotovelo, pulso de pele visível e palma em 'luva'. Manga curta ou longa."""
    from .base import bevel, caixa_redonda, prim
    M = p.M
    curta = getattr(p, "manga_tipo", "longa") == "curta"
    ombro, cot, pulso = 0.19, 0.19 + p.L_BRACO, 0.19 + p.L_BRACO + p.L_ANTE
    corte = ombro + CORTE_MANGA_CURTA
    for lado in ("e", "d"):
        for n in (f"manga_{lado}", f"punho_{lado}", f"palma_{lado}"):
            o = bpy.data.objects.get(n)
            if o:
                bpy.data.objects.remove(o, do_unlink=True)

        def pesos(x, lado=lado):
            w = _suave((x - (cot - MISTURA_COTOVELO / 2)) / MISTURA_COTOVELO)
            v = _suave((x - (pulso - MISTURA_PULSO / 2)) / MISTURA_PULSO)
            return {f"braco_{lado}": 1 - w, f"ante_{lado}": w * (1 - v), f"mao_{lado}": v}

        def cotovelo(x, a):
            # saliência na parte de trás (olecrano) + leve vinco na frente
            g = math.exp(-((x - cot) / 0.028) ** 2)
            return 1 + g * (0.16 * max(0.0, -math.cos(a - math.pi)) ** 2 - 0.05 * max(0.0, math.cos(a - math.pi)))

        if curta:
            def raio(x):
                if x < corte:
                    return 0.063 - 0.004 * (x - ombro) / (corte - ombro)
                if x < corte + 0.004:      # degrau da barra da manga
                    return 0.044
                if x <= cot:
                    return 0.043 - 0.005 * (x - corte) / (cot - corte)
                return 0.038 - 0.012 * (x - cot) / (pulso - cot)
            mat = lambda x: M["moletom"] if x < corte + 0.002 else M["pele"]
            fim = pulso + 0.012
        else:
            def raio(x):
                if x <= cot:
                    return 0.064 - 0.008 * (x - ombro) / (cot - ombro)
                if x <= pulso - 0.02:
                    return 0.056 - 0.01 * (x - cot) / (pulso - 0.02 - cot)
                return 0.025 + 0.001 * (x - pulso + 0.02) / 0.04      # pulso de pele
            mat = lambda x: M["moletom"] if x < pulso - 0.021 else M["pele"]
            fim = pulso + 0.016
        _malha_braco(p, f"manga_{lado}", lado, 0.17, fim, raio, mat, pesos, aneis=56, saliencia=cotovelo)

        if curta:   # barra da manga curta
            p._peca_osso("torus", f"barra_manga_{lado}", M["moletom_escuro"], f"braco_{lado}",
                         (0, -(cot - corte), 0), (1, 1.4, 1), (90, 0, 0), major_radius=0.062, minor_radius=0.008)
        else:       # punho canelado da manga, antes do pulso
            p._peca_osso("torus", f"punho_{lado}", M["moletom_escuro"], f"ante_{lado}", (0, -0.026, 0),
                         (1, 1.8, 1), (90, 0, 0), major_radius=0.046, minor_radius=0.009)
        # palma em "luva" (caixa arredondada com espessura) e nós dos dedos
        palma = p._peca_osso("sphere", f"palma_{lado}", M["pele"], f"mao_{lado}", (0, -0.036, 0.0),
                             (0.045, 0.05, 0.022), pre=caixa_redonda(0.5, 0.75, 0.0))
        bevel(palma, 0.004)
        frente = -1 if lado == "e" else 1
        for k, dx in enumerate((0.027, 0.009, -0.009, -0.027)):
            p._peca_osso("sphere", f"no_dedo_{lado}_{k}", M["pele"], f"mao_{lado}", (dx * frente, -0.008, 0.011),
                         (0.012, 0.011, 0.009))


def _limites_punho(p):
    """O punho não 'quebra': flexão ±75°, desvio ±30°, giro ±25° (no espaço local do osso)."""
    for lado in ("e", "d"):
        lr = p.rig.pose.bones[f"mao_{lado}"].constraints.new("LIMIT_ROTATION")
        lr.owner_space = "LOCAL"
        for eixo, lim in (("x", 75), ("y", 25), ("z", 30)):
            setattr(lr, f"use_limit_{eixo}", True)
            setattr(lr, f"min_{eixo}", math.radians(-lim))
            setattr(lr, f"max_{eixo}", math.radians(lim))


# ------------------------------------------------------------------ braços de borracha
def _bbones(p):
    """B-bones retos por padrão (dobra no cotovelo); borracha() curva quando chamada."""
    for lado in ("e", "d"):
        for n in (f"braco_{lado}", f"ante_{lado}"):
            b = p.rig.data.bones[n]
            b.bbone_segments = 6
            b.bbone_easein = b.bbone_easeout = 0.0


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
BARRA_BERMUDA = 0.5          # altura da barra da bermuda (o joelho fica em 0,42)
CALCADOS = ("tenis_", "sola_", "faixa_tenis_", "pe_", "sapato_", "tira_")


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

    # tubos das pernas no lugar dos cones (bermuda: pano até acima do joelho, pele abaixo)
    bermuda = getattr(p, "perna_tipo", "calca") == "bermuda"
    for lado, s in (("e", -1), ("d", 1)):
        x = 0.095 * s
        cone = bpy.data.objects.get(f"perna_{s}")
        n = 40
        zs = [0.735 - (0.735 - 0.115) * i / (n - 1) for i in range(n)]
        if bermuda:
            zs = sorted(set(zs) | {BARRA_BERMUDA + 0.002, BARRA_BERMUDA - 0.002}, reverse=True)
        pontos = [Vector((x, -0.012 * (1 - abs(z - 0.42) / 0.31), z)) for z in zs]
        if bermuda:
            raios = [0.07 + 0.02 * (z - 0.115) / 0.62 if z > BARRA_BERMUDA else
                     0.047 + 0.012 * max(0.0, z - 0.2) / 0.3 - 0.006 * math.exp(-((z - 0.42) / 0.04) ** 2)
                     for z in zs]
        else:
            raios = [0.07 + 0.02 * (z - 0.115) / 0.62 for z in zs]
        me, nl = _tubo(f"perna_{lado}", pontos, raios, 24, tampa=False)
        o = link_new(f"perna_{lado}", me, raiz)
        o.data.materials.append(p.M["calca"])
        if bermuda:
            o.data.materials.append(p.M["pele"])
            for i in range(len(zs) - 1):
                if (zs[i] + zs[i + 1]) / 2 < BARRA_BERMUDA:
                    for j in range(nl):
                        o.data.polygons[i * nl + j].material_index = 1
            barra = bpy.data.objects.get(f"barra_{s}")
            if barra:
                barra.location = (x, -0.009, BARRA_BERMUDA)
                barra.scale = (1.2, 1.2, 1.0)
                barra.name = f"barra_bermuda_{s}"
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
        for ob in list(raiz.children):
            if not ob.name.endswith(f"_{s}") or ob.parent_type == "BONE":
                continue
            if ob.name.startswith("barra_bermuda_"):
                _pai_osso(ob, rig, f"coxa_{lado}")
            elif ob.name.startswith("barra_"):
                _pai_osso(ob, rig, f"canela_{lado}")
            elif ob.name.startswith(CALCADOS):
                _pai_osso(ob, rig, f"pe_{lado}")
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


# ------------------------------------------------------------------ avental (camada por cima)
def _avental(p):
    """Peitilho + saia num painel único: colado ao tronco (shrinkwrap depois do rig) e
    pendurado abaixo da cintura; alça no pescoço e faixa na cintura com laço nas costas."""
    from .base import prim
    M, q, rig, tr = p.M, p.quadril, p.rig, p.tronco
    linhas, colunas = 34, 18
    z_baixo, z_cima, z_cintura = -0.24, 0.43, 0.1
    verts, faces, cola = [], [], []
    for i in range(linhas):
        z = z_baixo + (z_cima - z_baixo) * i / (linhas - 1)
        meia = 0.115 + 0.075 * _suave((z_cintura + 0.03 - z) / 0.08)   # peitilho estreito, saia larga
        for j in range(colunas):
            u = -1 + 2 * j / (colunas - 1)
            y = -0.15 if z > -0.02 else -0.15 - 0.05 * (-0.02 - z) / 0.22
            verts.append((u * meia, y - 0.02 * (1 - u * u) * (z < -0.02), z))
            cola.append(_suave((z + 0.05) / 0.05))
    for i in range(linhas - 1):
        for j in range(colunas - 1):
            a = i * colunas + j
            faces.append((a, a + 1, a + colunas + 1, a + colunas))
    me = bpy.data.meshes.new("avental")
    me.from_pydata(verts, [], faces)
    o = link_new("avental", me, q)
    o.data.materials.append(M["avental"])
    smooth(o)
    grupos = [o.vertex_groups.new(name=n) for n, _, _ in COLUNA]
    g_cola = o.vertex_groups.new(name="colado")
    for v in o.data.vertices:
        for i, w in _pesos_lineares(max(v.co.z, -0.04), CENTROS).items():
            if w > 1e-4:
                grupos[i].add([v.index], w, "REPLACE")
        if cola[v.index] > 1e-4:
            g_cola.add([v.index], cola[v.index], "REPLACE")
    _armature_primeiro(o, rig)
    sw = o.modifiers.new("colar", "SHRINKWRAP")
    sw.target, sw.wrap_method, sw.offset, sw.vertex_group = tr, "NEAREST_SURFACEPOINT", 0.007, "colado"
    sol = o.modifiers.new("espessura", "SOLIDIFY")
    sol.thickness, sol.offset = 0.004, 1.0
    subsurf(o, 1)
    p.avental_obj = o
    # alça do pescoço, faixa da cintura e laço
    alca = prim("torus", "avental_alca", M["avental_tira"], (0, -0.04, 0.47), (1.0, 0.95, 1.0), parent=q,
                rotation=(-28, 0, 0), major_radius=0.1, minor_radius=0.007)
    _pai_osso(alca, rig, "peito")
    # a faixa acompanha a seção real do tronco na cintura (o tronco muda com o figurino)
    bpy.context.view_layer.update()
    m = q.matrix_world.inverted() @ tr.matrix_world
    sec = [m @ v.co for v in tr.data.vertices]
    sec = [c for c in sec if abs(c.z - z_cintura) < 0.03] or [Vector((0.212, 0.159, 0)), Vector((-0.212, -0.159, 0))]
    cx, cy = (max(c.x for c in sec) + min(c.x for c in sec)) / 2, (max(c.y for c in sec) + min(c.y for c in sec)) / 2
    rx = (max(c.x for c in sec) - min(c.x for c in sec)) / 2 + 0.01
    ry = (max(c.y for c in sec) - min(c.y for c in sec)) / 2 + 0.01
    faixa = prim("torus", "avental_faixa", M["avental_tira"], (cx, cy, z_cintura), (rx / 0.212, ry / 0.212, 1.0),
                 parent=q, major_radius=0.212, minor_radius=0.008)
    _pai_osso(faixa, rig, "coluna_1")
    for k, sx in enumerate((-1, 1)):
        laco = prim("sphere", f"avental_laco_{k}", M["avental_tira"], (cx + 0.035 * sx, cy + ry + 0.004, z_cintura),
                    (0.035, 0.012, 0.022), parent=q, rotation=(0, 25 * sx, 0))
        _pai_osso(laco, rig, "coluna_1")
