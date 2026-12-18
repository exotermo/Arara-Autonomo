"""Base do motor 2D papel: formas planas de cor chapada com contorno escuro, em camadas, vistas de frente.

Convenção: X é a horizontal, Z a vertical (metros), Y a profundidade. A câmera é ortográfica e fica em -Y olhando
para +Y; camada maior = mais perto da câmera. Cada peça é um polígono preenchido (cor do material) com uma cópia
um pouco maior e escura logo atrás (o contorno). No plano não há deformação, então o contorno é exato.

Render: Workbench com luz FLAT e cor de textura/material, sem sombra nem cavidade, view transform Standard (as cores
saem iguais às da paleta). Uns 0,3 s por quadro em 720×1280. Referência visual: o vídeo do piolho de passarinho
(marco 105): vetor chapado, traço fino, paleta terrosa.
"""
import math

import bmesh
import bpy

CAMADA = 0.01           # distância em Y entre camadas
ATRAS = 0.004           # o contorno fica um pouco atrás da própria peça (menos que uma camada)
CONTORNO = 0.012        # m: espessura do traço (≈ 2,5 px num plano de 3,4 m de largura em 720 px)
COR_CONTORNO = "#2b2622"


# ------------------------------------------------------------------ cores e materiais

def linear(hexa):
    """#rrggbb (sRGB) -> RGBA linear (o Workbench com Standard devolve a cor exata)."""
    h = hexa.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]


def misturar(a, b, t):
    """Cor entre a e b (hex), t de 0 a 1."""
    ca = [int(a.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb))


_MATS = {}


def material(hexa):
    if hexa not in _MATS or _MATS[hexa].name not in bpy.data.materials:
        m = bpy.data.materials.new(f"cor_{hexa.lstrip('#')}")
        m.diffuse_color = linear(hexa)
        _MATS[hexa] = m
    return _MATS[hexa]


def material_imagem(nome, imagem):
    """Material com textura (o Workbench em modo TEXTURE mostra a imagem ativa)."""
    m = bpy.data.materials.new(nome)
    m.use_nodes = True
    nos = m.node_tree.nodes
    tex = nos.new("ShaderNodeTexImage")
    tex.image = imagem
    tex.interpolation = "Closest" if max(imagem.size) <= 64 else "Linear"
    m.node_tree.links.new(tex.outputs[0], nos["Principled BSDF"].inputs[0])
    nos.active = tex
    return m


def degrade(nome, baixo, cima, n=64):
    """Imagem 2×n com degradê vertical (céu do exemplo: azul claro embaixo, mais forte em cima)."""
    img = bpy.data.images.new(nome, 2, n)
    px = []
    for j in range(n):
        c = linear(misturar(baixo, cima, j / (n - 1)))
        px += c * 2
    img.pixels = px
    return img


# ------------------------------------------------------------------ geometria 2D (pontos em (x, z))

def area(pts):
    return 0.5 * sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                     for i in range(len(pts)))


def anti_horario(pts):
    return pts if area(pts) > 0 else list(reversed(pts))


def deslocar(pts, d):
    """Polígono expandido de d para fora (miter limitado: quinas finas não viram espinhos)."""
    pts = anti_horario(pts)
    n, out = len(pts), []
    for i in range(n):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        e1 = (p1[0] - p0[0], p1[1] - p0[1])
        e2 = (p2[0] - p1[0], p2[1] - p1[1])
        l1, l2 = math.hypot(*e1) or 1e-9, math.hypot(*e2) or 1e-9
        n1 = (e1[1] / l1, -e1[0] / l1)            # normal para fora (polígono anti-horário)
        n2 = (e2[1] / l2, -e2[0] / l2)
        m = (n1[0] + n2[0], n1[1] + n2[1])
        lm = math.hypot(*m)
        if lm < 1e-6:
            m, lm = n1, 1.0
        m = (m[0] / lm, m[1] / lm)
        cos = max(0.35, m[0] * n1[0] + m[1] * n1[1])
        out.append((p1[0] + m[0] * d / cos, p1[1] + m[1] * d / cos))
    return out


def circulo(r, n=40, cx=0.0, cz=0.0):
    return [(cx + r * math.cos(2 * math.pi * k / n), cz + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def elipse(rx, rz, n=40, cx=0.0, cz=0.0):
    return [(cx + rx * math.cos(2 * math.pi * k / n), cz + rz * math.sin(2 * math.pi * k / n)) for k in range(n)]


def retangulo(w, h, raio=0.0, cx=0.0, cz=0.0, n=6):
    """Retângulo centrado em (cx, cz), cantos arredondados."""
    raio = min(raio, w / 2, h / 2)
    if raio <= 0:
        return [(cx - w / 2, cz - h / 2), (cx + w / 2, cz - h / 2), (cx + w / 2, cz + h / 2), (cx - w / 2, cz + h / 2)]
    pts = []
    for (ox, oz, a0) in ((w / 2 - raio, -h / 2 + raio, -90), (w / 2 - raio, h / 2 - raio, 0),
                         (-w / 2 + raio, h / 2 - raio, 90), (-w / 2 + raio, -h / 2 + raio, 180)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + ox + raio * math.cos(a), cz + oz + raio * math.sin(a)))
    return pts


def capsula(a, b, r, n=12):
    """Cápsula de a até b (pontos), raio r: braço, perna, cano."""
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    pts = []
    for k in range(n + 1):
        t = ang - math.pi / 2 + math.pi * k / n
        pts.append((b[0] + r * math.cos(t), b[1] + r * math.sin(t)))
    for k in range(n + 1):
        t = ang + math.pi / 2 + math.pi * k / n
        pts.append((a[0] + r * math.cos(t), a[1] + r * math.sin(t)))
    return pts


def traco(caminho, largura):
    """Polígono de um traço (polilinha) com pontas redondas: boca, sobrancelha, olho fechado, X do calendário."""
    if len(caminho) == 2:
        return capsula(caminho[0], caminho[1], largura / 2, 6)
    esq, dir_ = [], []
    for i, p in enumerate(caminho):
        a = caminho[max(0, i - 1)]
        b = caminho[min(len(caminho) - 1, i + 1)]
        dx, dz = b[0] - a[0], b[1] - a[1]
        l = math.hypot(dx, dz) or 1e-9
        nx, nz = -dz / l * largura / 2, dx / l * largura / 2
        esq.append((p[0] + nx, p[1] + nz))
        dir_.append((p[0] - nx, p[1] - nz))
    pts = list(esq)
    a, b = caminho[-1], caminho[-2]
    ang = math.atan2(a[1] - b[1], a[0] - b[0])
    pts += [(a[0] + largura / 2 * math.cos(ang + math.pi / 2 - math.pi * k / 6),
             a[1] + largura / 2 * math.sin(ang + math.pi / 2 - math.pi * k / 6)) for k in range(1, 6)]
    pts += list(reversed(dir_))
    a, b = caminho[0], caminho[1]
    ang = math.atan2(a[1] - b[1], a[0] - b[0])
    pts += [(a[0] + largura / 2 * math.cos(ang + math.pi / 2 - math.pi * k / 6),
             a[1] + largura / 2 * math.sin(ang + math.pi / 2 - math.pi * k / 6)) for k in range(1, 6)]
    return pts


def arco(r, a0, a1, n=12, cx=0.0, cz=0.0):
    """Pontos de um arco (graus), para traço: sorriso, olho fechado, sobrancelha."""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             cz + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


# ------------------------------------------------------------------ objetos

def _malha(nome, pts, y, uv=False):
    me = bpy.data.meshes.new(nome)
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, z)) for x, z in anti_horario(pts)]
    f = bm.faces.new(vs)
    f.normal_update()
    if uv:
        lay = bm.loops.layers.uv.new()
        xs, zs = [p[0] for p in pts], [p[1] for p in pts]
        for l in f.loops:
            l[lay].uv = ((l.vert.co.x - min(xs)) / ((max(xs) - min(xs)) or 1), (l.vert.co.z - min(zs)) / ((max(zs) - min(zs)) or 1))
    bm.to_mesh(me)
    bm.free()
    return me


def vazio(nome, pos=(0.0, 0.0), camada=0.0, pai=None):
    """Pivô (Empty): o ponto em torno do qual a peça gira (ombro, pescoço, quadril)."""
    ob = bpy.data.objects.new(nome, None)
    ob.empty_display_size = 0.05
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = pai
    ob.location = (pos[0], -camada * CAMADA, pos[1])
    ob.rotation_mode = "XYZ"
    return ob


def peca(nome, pts, cor, camada=0.0, pai=None, contorno=True, espessura=CONTORNO, cor_contorno=COR_CONTORNO,
         material_=None, uv=False):
    """Peça chapada com contorno. pts no espaço do pai (ou do mundo). Devolve o objeto preenchido; o contorno é filho."""
    ob = bpy.data.objects.new(nome, _malha(nome, pts, 0.0, uv))
    ob.data.materials.append(material_ or material(cor))
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = pai
    ob.location = (0.0, -camada * CAMADA, 0.0)
    ob.rotation_mode = "XYZ"
    if contorno and espessura > 0:
        c = bpy.data.objects.new(nome + "_contorno", _malha(nome + "_contorno", deslocar(pts, espessura), 0.0))
        c.data.materials.append(material(cor_contorno))
        bpy.context.scene.collection.objects.link(c)
        c.parent = ob
        c.location = (0.0, ATRAS, 0.0)
    return ob


def texto(nome, conteudo, tamanho, cor, pos=(0.0, 0.0), camada=0.0, pai=None, alinhar="CENTER", negrito=True):
    """Texto plano (convertido em malha) na cor dada, sem contorno: rótulos, números, placas."""
    cu = bpy.data.curves.new(nome, "FONT")
    cu.body = conteudo
    cu.size = tamanho
    cu.align_x = alinhar
    cu.align_y = "CENTER"
    fonte = "/usr/share/fonts/google-noto/NotoSans-Black.ttf" if negrito else "/usr/share/fonts/google-noto/NotoSans-Regular.ttf"
    try:
        cu.font = bpy.data.fonts.load(fonte, check_existing=True)
    except (RuntimeError, OSError):
        pass
    ob = bpy.data.objects.new(nome, cu)
    bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = (math.pi / 2, 0, 0)          # texto nasce no plano XY; aqui de pé, de frente para a câmera
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob)
    me.transform(__import__("mathutils").Matrix.Rotation(math.pi / 2, 4, "X"))
    me.materials.clear()
    me.materials.append(material(cor))
    t = bpy.data.objects.new(nome, me)
    bpy.context.scene.collection.objects.link(t)
    t.parent = pai
    t.location = (pos[0], -camada * CAMADA, pos[1])
    return t


def objetos_de(raiz):
    """A peça e todos os filhos (para telemetria e visibilidade)."""
    out, pilha = [], [raiz]
    while pilha:
        o = pilha.pop()
        out.append(o)
        pilha.extend(o.children)
    return out


# ------------------------------------------------------------------ animação

def chave(ob, caminho, quadro, valor=None, indice=-1, interp="BEZIER"):
    """Keyframe em `caminho` (location, rotation_euler, scale, hide_render…) no quadro, com interpolação."""
    if valor is not None:
        alvo = getattr(ob, caminho)
        if indice >= 0:
            alvo[indice] = valor
        elif isinstance(valor, (tuple, list)):
            for i, v in enumerate(valor):
                alvo[i] = v
        else:
            setattr(ob, caminho, valor)
    ob.keyframe_insert(caminho, index=indice, frame=quadro)
    ad = ob.animation_data
    if ad and ad.action:
        for fc in _fcurves(ad.action):
            if fc.data_path == caminho and (indice < 0 or fc.array_index == indice):
                for kp in fc.keyframe_points:
                    if abs(kp.co.x - quadro) < 0.5:
                        kp.interpolation = interp


def _fcurves(action):
    if hasattr(action, "fcurves"):
        return action.fcurves
    out = []                                         # Blender 5: ações em camadas
    for camada in action.layers:
        for faixa in camada.strips:
            for cb in faixa.channelbags:
                out.extend(cb.fcurves)
    return out


def visivel(ob, quadro, sim):
    """Liga/desliga a peça (e filhos) no quadro, em degrau: troca de olho, boca, ícone que aparece."""
    for o in objetos_de(ob):
        o.hide_render = not sim
        o.keyframe_insert("hide_render", frame=quadro)
        o.hide_viewport = not sim
        o.keyframe_insert("hide_viewport", frame=quadro)


# ------------------------------------------------------------------ render

def configurar(args, total, fundo="#e9e0cc", fps=24):
    """Workbench chapado (substitui render.configurar do 3D)."""
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, total
    sc.render.fps = fps
    sc.render.resolution_x = args.res
    sc.render.resolution_y = round(args.res * 16 / 9 / 2) * 2
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = args.formato
    sc.render.image_settings.color_mode = "RGB"
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "FLAT"
    sh.color_type = "TEXTURE"
    sh.show_object_outline = False
    sh.show_cavity = False
    sh.show_shadows = False
    sh.show_specular_highlight = False
    sh.show_backface_culling = False
    sh.show_xray = False
    sc.display.render_aa = "8"
    sc.render.film_transparent = False
    try:
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
    except TypeError:
        print("AVISO: OCIO indisponível; cores podem variar (use blender/ocio.sh via BLENDER_OCIO)")
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0
    w = sc.world or bpy.data.worlds.new("mundo")
    sc.world = w
    w.color = linear(fundo)[:3]
    return sc
