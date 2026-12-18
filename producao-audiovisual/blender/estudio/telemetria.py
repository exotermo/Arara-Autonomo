"""Exporta, por quadro, a caixa 2D (em pixels) de objetos importantes vistos pela câmera.

Serve para a verificação automática das legendas: a esteira compara a caixa de
cada legenda com estas "zonas protegidas" (rosto, produto, ação). Não renderiza
nada — só avalia a cena quadro a quadro — e leva poucos segundos.
"""
import json
from contextlib import contextmanager

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def _caixa(sc, cam, objetos, W, H, dg):
    xs, ys = [], []
    for o in objetos:
        ev = o.evaluated_get(dg)
        mw = ev.matrix_world
        for c in ev.bound_box:
            p = world_to_camera_view(sc, cam, mw @ Vector(c))
            if p.z <= 0:
                continue
            xs.append(p.x * W)
            ys.append((1 - p.y) * H)
    if not xs:
        return None
    x0, x1 = max(0, min(xs)), min(W, max(xs))
    y0, y1 = max(0, min(ys)), min(H, max(ys))
    if x0 >= x1 or y0 >= y1:
        return None          # fora do quadro
    return [round(x0), round(y0), round(x1), round(y1)]


def _exportar(caminho, zonas, total, passo=1):
    """zonas: {"rosto": [obj, ...], "produto": [...]} -> JSON {quadro: {zona: [x0,y0,x1,y1]}}."""
    sc = bpy.context.scene
    cam = sc.camera
    W = sc.render.resolution_x
    H = sc.render.resolution_y
    saida = {"largura": W, "altura": H, "quadros": {}}
    for f in range(1, total + 1, passo):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        saida["quadros"][f] = {z: _caixa(sc, cam, objs, W, H, dg) for z, objs in zonas.items()}
    with open(caminho, "w") as fh:
        json.dump(saida, fh)
    print(f"TELEMETRIA {caminho}: {len(saida['quadros'])} quadros, zonas {list(zonas)}")


# ------------------------------------------------------------------ interpenetração (braço/mão dentro do corpo)


PROFUNDIDADE = 0.015  # m: vértice da mão mais fundo que isso dentro do corpo = atravessou (encostar não conta)
PROFUNDIDADE_MANGA = 0.025  # m: só o antebraço da manga conta (o braço encosta e afunda na lateral no descanso)


def _malha_mundo(ob, dg):
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    mw = ev.matrix_world
    verts = [mw @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    return verts, polys


def _arvore(ob, dg):
    from mathutils.bvhtree import BVHTree
    verts, polys = _malha_mundo(ob, dg)
    return BVHTree.FromPolygons(verts, polys) if polys else None


def _dentro(arvore, v, prof):
    achado = arvore.find_nearest(v, 0.25)
    if achado is None or achado[0] is None:
        return False
    loc_, normal, _, _ = achado
    return (v - loc_).dot(normal) < -prof


def _seg(v, a, b):
    """(distância de v ao segmento ab, parâmetro t em [0, 1])."""
    ab = b - a
    t = max(0.0, min(1.0, (v - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (v - (a + ab * t)).length, t


def _antebraco(p, lado, verts):
    """Vértices da manga que pertencem ao antebraço (mais perto do segmento cotovelo-pulso que do braço,
    passado o cotovelo). O braço colado na lateral do tronco é pose normal e não aparece."""
    mw = p.rig.matrix_world
    ombro = mw @ p.rig.pose.bones[f"braco_{lado}"].head
    cotovelo = mw @ p.rig.pose.bones[f"ante_{lado}"].head
    pulso = mw @ p.rig.pose.bones[f"ante_{lado}"].tail
    out = []
    for v in verts:
        d_braco, _ = _seg(v, ombro, cotovelo)
        d_ante, t = _seg(v, cotovelo, pulso)
        if d_ante < d_braco and t > 0.15:
            out.append(v)
    return out


def _membros(p):
    """{lado: [objetos]} do braço (manga, palma, dedos) e corpo [(nome, obj)] (moletom e crânio)."""
    nomes = {o.name: o for o in p.raiz.children_recursive if o.type == "MESH"}
    membros = {}
    for lado in ("e", "d"):
        membros[lado] = [o for n, o in nomes.items()
                         if n.split(".")[0] in (f"manga_{lado}", f"palma_{lado}")
                         or n.startswith((f"dedo_{lado}_", f"polegar_{lado}_", f"no_dedo_{lado}_"))]
    corpo = [(n, nomes[n]) for n in ("moletom", "cranio") if n in nomes] or [("tronco", p.tronco), ("cranio", p.cranio)]
    return membros, corpo


def interpenetracao(personagens, total, passo=2, prof=PROFUNDIDADE):
    """Lista de {quadro, membro, corpo, vertices}: vértices do antebraço/mão mais fundo que o limite dentro do tronco
    ou da cabeça. Da manga só conta o antebraço (o braço nasce no ombro e encosta na lateral)."""
    sc = bpy.context.scene
    achados = []
    for p in personagens:
        membros, corpo = _membros(p)
        for f in range(1, total + 1, passo):
            sc.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            arvores = [(n, _arvore(o, dg)) for n, o in corpo]
            for lado, objs in membros.items():
                for o in objs:
                    verts, _ = _malha_mundo(o, dg)
                    if o.name.startswith("manga"):
                        verts = _antebraco(p, lado, verts)
                    lim = max(prof, PROFUNDIDADE_MANGA) if o.name.startswith("manga") else prof
                    for n, a in arvores:
                        if a is None:
                            continue
                        k = sum(1 for v in verts if _dentro(a, v, lim))
                        if k:
                            achados.append({"quadro": f, "membro": o.name, "corpo": n, "vertices": k})
    return achados


COTOVELO_MIN = 0.05   # m: abaixo disso o braço está quase reto e a direção do cotovelo não importa


def cotovelos(personagens, total, passo=2):
    """Quadros em que um cotovelo aponta para DENTRO (para o meio do corpo): o braço parece quebrado.
    Mede no espaço da raiz a direção do cotovelo em relação à linha ombro-pulso."""
    sc = bpy.context.scene
    achados = []
    for p in personagens:
        for f in range(1, total + 1, passo):
            sc.frame_set(f)
            inv = p.raiz.matrix_world.inverted()
            mw = p.rig.matrix_world
            for lado, s in (("e", -1), ("d", 1)):
                pb = p.rig.pose.bones
                o = inv @ (mw @ pb[f"braco_{lado}"].head)
                c = inv @ (mw @ pb[f"ante_{lado}"].head)
                w = inv @ (mw @ pb[f"ante_{lado}"].tail)
                ow = w - o
                if ow.length_squared < 1e-9:
                    continue
                e = c - (o + ow * ((c - o).dot(ow) / ow.length_squared))
                dentro = -e.x * s            # o lado "e" fica em -X: para dentro é +X; no "d", -X
                if e.length > COTOVELO_MIN and dentro > 0.5 * e.length:
                    achados.append({"quadro": f, "lado": lado, "dentro_m": round(dentro, 3)})
    return achados


def bracos(personagens, total, passo=2):
    """Pose dos braços por quadro, no espaço da raiz: ângulo do cotovelo (graus), afastamento lateral do pulso em
    relação ao ombro (m, positivo = para fora) e posição do pulso relativa ao ombro. A esteira tira daqui o BRACO_DURO (braço
    esticado no limite ou congelado no ar)."""
    import math
    sc = bpy.context.scene
    out = []
    for p in personagens:
        for f in range(1, total + 1, passo):
            sc.frame_set(f)
            inv = p.raiz.matrix_world.inverted()
            mw = p.rig.matrix_world
            pb = p.rig.pose.bones
            for lado, s in (("e", -1), ("d", 1)):
                o = inv @ (mw @ pb[f"braco_{lado}"].head)
                c = inv @ (mw @ pb[f"ante_{lado}"].head)
                w = inv @ (mw @ pb[f"ante_{lado}"].tail)
                a, b = o - c, w - c
                if a.length < 1e-6 or b.length < 1e-6:
                    continue
                out.append({"quadro": f, "lado": lado, "angulo": round(math.degrees(a.angle(b)), 1),
                            "fora_m": round((w.x - o.x) * s, 3), "pulso": [round(v, 3) for v in w - o]})
    return out


def pernas(personagens, total, passo=2):
    """Raiz no mundo e tornozelos no espaço da raiz, por quadro. A esteira tira daqui o CORPO_PARADO (beat que pede
    pedalar/andar com o boneco parado no lugar ou com as pernas duras)."""
    sc = bpy.context.scene
    out = []
    for p in personagens:
        if not getattr(p, "rig_pernas", None):
            continue
        for f in range(1, total + 1, passo):
            sc.frame_set(f)
            inv = p.raiz.matrix_world.inverted()
            mw = p.rig_pernas.matrix_world
            pes = {l: [round(v, 3) for v in inv @ (mw @ p.rig_pernas.pose.bones[f"pe_{l}"].head)] for l in ("e", "d")}
            out.append({"quadro": f, "raiz": [round(v, 3) for v in p.raiz.matrix_world.translation], "pes": pes})
    return out


@contextmanager
def sem_contorno():
    """Mede a cena sem a casca do contorno 2D (render.contornar): ela engorda as peças alguns milímetros e faria a
    manga parecer dentro do moletom e o rosto parecer maior. Volta como estava ao sair."""
    mods = [m for o in bpy.context.scene.objects for m in getattr(o, "modifiers", []) if m.name == "contorno_2d" and m.show_viewport]
    for m in mods:
        m.show_viewport = False
    try:
        yield
    finally:
        for m in mods:
            m.show_viewport = True


def exportar_com_corpo(caminho, zonas, total, personagens, passo=1, passo_corpo=2):
    """exportar() + "interpenetracao" no mesmo JSON (a esteira reprova com INTERPENETRACAO)."""
    with sem_contorno():
        _exportar_com_corpo(caminho, zonas, total, personagens, passo, passo_corpo)


def exportar(caminho, zonas, total, passo=1):
    """Caixas 2D por quadro (ver _exportar), sempre sem o contorno 2D."""
    with sem_contorno():
        _exportar(caminho, zonas, total, passo)


def _exportar_com_corpo(caminho, zonas, total, personagens, passo, passo_corpo):
    _exportar(caminho, zonas, total, passo)
    with open(caminho) as fh:
        dados = json.load(fh)
    dados["interpenetracao"] = interpenetracao(personagens, total, passo_corpo)
    dados["cotovelos"] = cotovelos(personagens, total, passo_corpo)
    dados["bracos"] = bracos(personagens, total, passo_corpo)
    dados["pernas"] = pernas(personagens, total, passo_corpo)
    dados["passo_corpo"] = passo_corpo
    with open(caminho, "w") as fh:
        json.dump(dados, fh)
    print(f"INTERPENETRACAO {len(dados['interpenetracao'])} contatos, COTOVELOS {len(dados['cotovelos'])} invertidos")
