"""Objetos de cena genéricos e sem marca: celular, plugue, tomada, carregador, cabo enrolado, rolo e tira de fita."""
import math

import bpy
from mathutils import Matrix, Vector

from .base import bevel, empty, key, link_new, prim
from .materiais import emissivo, principled


def materiais_objetos(M):
    M.setdefault("celular", principled("celular", (1.0, 0.32, 0.22), 0.35, coat=0.6))   # capinha coral
    M.setdefault("tela_fundo", emissivo("tela_fundo", (0.12, 0.22, 0.6), 1.6))
    M.setdefault("icone_branco", emissivo("icone_branco", (1, 1, 1), 3.0))
    M.setdefault("icone_vermelho", emissivo("icone_vermelho", (1.0, 0.05, 0.03), 6.0))
    M.setdefault("icone_verde", emissivo("icone_verde", (0.1, 1.0, 0.25), 5.0))
    M.setdefault("icone_raio", emissivo("icone_raio", (1.0, 0.85, 0.1), 6.0))
    M.setdefault("plastico_branco", principled("plastico_branco", (0.92, 0.92, 0.9), 0.35, coat=0.3))
    M.setdefault("metal", principled("metal", (0.85, 0.85, 0.88), 0.25, metal=1.0))
    M.setdefault("furo", principled("furo", (0.02, 0.02, 0.02), 0.6))
    return M


class Celular:
    """Celular de 7,5 x 15,5 cm. Origem no centro; tela virada para -Y local (como o rosto
    do personagem); topo em +Z local. Estados da tela: 'baixa' (bateria vermelha piscando)
    e 'carregando' (verde com raio)."""
    W, H, E = 0.085, 0.17, 0.012   # um pouco maior que o real, para ler bem em 720p

    def __init__(self, M, tempo, nome="celular", luz_tela=True):
        materiais_objetos(M)
        self.F = tempo.F
        self.raiz = empty(nome)
        self.raiz.rotation_mode = "XYZ"
        W, H, E = self.W, self.H, self.E
        self.corpo = bevel(prim("cube", f"{nome}_corpo", M["celular"], (0, 0, 0), (W / 2, E / 2, H / 2),
                                parent=self.raiz), 0.008, 4)
        self.tela = prim("cube", f"{nome}_tela", M["tela_fundo"], (0, -E / 2 - 0.0004, 0),
                         (W / 2 - 0.004, 0.0004, H / 2 - 0.006), parent=self.raiz)
        # ícone de bateria (contorno + nível) desenhado com geometria, sem texto
        frente = -E / 2 - 0.0012
        bw, bh = 0.026, 0.05
        for nome_p, loc_, esc in (("b_esq", (-bw / 2, frente, 0), (0.0016, 0.0005, bh / 2)),
                                  ("b_dir", (bw / 2, frente, 0), (0.0016, 0.0005, bh / 2)),
                                  ("b_baixo", (0, frente, -bh / 2), (bw / 2 + 0.0016, 0.0005, 0.0016)),
                                  ("b_cima", (0, frente, bh / 2), (bw / 2 + 0.0016, 0.0005, 0.0016)),
                                  ("b_polo", (0, frente, bh / 2 + 0.004), (0.006, 0.0005, 0.0025))):
            prim("cube", f"{nome}_{nome_p}", M["icone_branco"], loc_, esc, parent=self.raiz)
        self.nivel_baixo = prim("cube", f"{nome}_nivel_baixo", M["icone_vermelho"], (0, frente, -bh / 2 + 0.0045),
                                (bw / 2 - 0.003, 0.0005, 0.0025), parent=self.raiz)
        self.nivel_cheio = prim("cube", f"{nome}_nivel_cheio", M["icone_verde"], (0, frente, -0.006),
                                (bw / 2 - 0.003, 0.0005, bh / 2 - 0.009), parent=self.raiz)
        # raio (dois triângulos)
        raio_me = bpy.data.meshes.new(f"{nome}_raio")
        pts = [(0.004, 0, 0.018), (-0.008, 0, -0.002), (0.0, 0, -0.002), (-0.004, 0, -0.022), (0.008, 0, 0.002),
               (0.0, 0, 0.002)]
        raio_me.from_pydata(pts, [], [(0, 1, 2), (2, 1, 5), (3, 4, 5), (5, 2, 3)])
        self.raio = link_new(f"{nome}_raio", raio_me, self.raiz)
        self.raio.location = (0, frente - 0.0008, -0.004)
        self.raio.data.materials.append(M["icone_raio"])
        # conector na base (onde o cabo entra)
        self.conector = empty(f"{nome}_conector", (0, 0, -H / 2 - 0.006), parent=self.raiz)
        prim("cube", f"{nome}_ponta_cabo", M["plastico_branco"], (0, 0, -H / 2 - 0.006), (0.006, 0.003, 0.007),
             parent=self.raiz)
        self.luz = None
        if luz_tela:
            ld = bpy.data.lights.new(f"{nome}_luz", "AREA")
            ld.energy = 2.5
            ld.color = (0.6, 0.75, 1.0)
            ld.shape = "RECTANGLE"
            ld.size, ld.size_y = W, H
            self.luz = link_new(f"{nome}_luz", ld, self.raiz)
            self.luz.location = (0, -E / 2 - 0.01, 0)
            self.luz.rotation_euler = (math.radians(-90), 0, 0)   # emite para -Y local
        self.estado(1, "baixa")

    def estado(self, quadro, qual):
        baixa = qual == "baixa"
        for o, oculto in ((self.nivel_baixo, not baixa), (self.nivel_cheio, baixa), (self.raio, baixa)):
            o.hide_render = oculto
            o.hide_viewport = oculto
            o.keyframe_insert("hide_render", frame=quadro)
            o.keyframe_insert("hide_viewport", frame=quadro)

    def piscar_bateria(self, ini, fim, periodo=0.5):
        """Pisca o nível vermelho entre ini e fim (s)."""
        f, liga = self.F(ini), True
        passo = max(1, round(periodo * 24 / 2))
        while f <= self.F(fim):
            self.nivel_baixo.hide_render = not liga
            self.nivel_baixo.keyframe_insert("hide_render", frame=f)
            liga = not liga
            f += passo

    def objetos(self):
        return [self.corpo]


def tomada(M, pos, normal=(1, 0, 0), nome="tomada"):
    """Tomada de parede genérica (espelho branco + dois furos). normal = para onde a face aponta."""
    materiais_objetos(M)
    raiz = empty(nome, pos)
    raiz.rotation_euler = Vector(normal).to_track_quat("-Y", "Z").to_euler()
    bevel(prim("cube", f"{nome}_espelho", M["plastico_branco"], (0, 0.004, 0), (0.04, 0.004, 0.06), parent=raiz), 0.004)
    bevel(prim("cube", f"{nome}_modulo", M["plastico_branco"], (0, -0.002, 0), (0.024, 0.003, 0.024), parent=raiz), 0.003)
    for dx in (-0.0095, 0.0095):
        prim("cyl", f"{nome}_furo_{dx > 0}", M["furo"], (dx, -0.005, 0), (0.0032, 0.0032, 0.002), rotation=(90, 0, 0),
             parent=raiz, vertices=16)
    return raiz


def carregador(M, nome="carregador"):
    """Fonte de tomada (cubo branco) com pinos; a origem fica na face dos pinos.
    Frente (-Y local) = lado que encosta na tomada; o cabo sai por +Y local."""
    materiais_objetos(M)
    raiz = empty(nome)
    raiz.rotation_mode = "XYZ"
    bevel(prim("cube", f"{nome}_corpo", M["plastico_branco"], (0, 0.022, 0), (0.021, 0.021, 0.021), parent=raiz), 0.006, 4)
    for dx in (-0.0095, 0.0095):
        prim("cyl", f"{nome}_pino_{dx > 0}", M["metal"], (dx, -0.007, 0), (0.0022, 0.0022, 0.008), rotation=(90, 0, 0),
             parent=raiz, vertices=12)
    saida = empty(f"{nome}_saida", (0, 0.046, 0), parent=raiz)
    return raiz, saida


def cabo_enrolado(M, material, centro, raio=0.07, voltas=6, passo=0.006, espessura=0.0045, nome="cabo_enrolado",
                  plana=False):
    """Rolo de cabo para plano de produto; plana=True faz espiral deitada (voltas concêntricas)."""
    cu = bpy.data.curves.new(nome, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = espessura
    cu.bevel_resolution = 3
    sp = cu.splines.new("POLY")
    n = voltas * 48
    sp.points.add(n - 1)
    for i, p in enumerate(sp.points):
        a = i / 48 * math.tau
        if plana:
            r = raio * (0.45 + 0.55 * i / n) * (1 + 0.02 * math.sin(a * 3))
            z = espessura + 0.0015 * math.sin(a * 2 + i * 0.05)
        else:
            r = raio * (1 + 0.015 * math.sin(a * 3))
            z = (i / n) * voltas * passo + espessura
        p.co = (r * math.cos(a), r * math.sin(a) * 0.98, z, 1)
    sp.use_smooth = True
    o = link_new(nome, cu)
    o.location = centro
    o.data.materials.append(material)
    return o


def mat_trancado(nome="cabo_trancado", cor=(0.0, 0.62, 0.62), cor2=(0.0, 0.35, 0.4)):
    """Nylon trançado: listras diagonais finas + relevo."""
    m = principled(nome, cor, 0.55, sheen=0.4)
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    wv = n.new("ShaderNodeTexWave")
    wv.bands_direction = "DIAGONAL"
    wv.inputs["Scale"].default_value = 900.0
    l.new(tc.outputs["Object"], wv.inputs["Vector"])
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (*cor, 1)
    mix.inputs["B"].default_value = (*cor2, 1)
    l.new(wv.outputs["Fac"], mix.inputs["Factor"])
    l.new(mix.outputs["Result"], b.inputs["Base Color"])
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.4
    l.new(wv.outputs["Fac"], bp.inputs["Height"])
    l.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def visivel(obj, quadro, sim=True, filhos=True):
    """Liga/desliga a visibilidade de render (e de filhos) a partir de um quadro."""
    alvos = [obj] + (list(obj.children_recursive) if filhos else [])
    for o in alvos:
        o.hide_render = not sim
        o.keyframe_insert("hide_render", frame=quadro)


# ------------------------------------------------------------------ fita (velcro, organizador de cabos)
def _fita_malha(nome, caminho, largura, espessura, mats, fechada=False):
    """Fita de seção retangular ao longo de um caminho [(x, z)] no plano XZ, com largura em Y.
    Material 0 na face de fora (lado da normal), 1 na de dentro e nas bordas. Devolve o objeto (malha)."""
    import bmesh
    bm = bmesh.new()
    n = len(caminho)
    aneis = []
    for i, (x, z) in enumerate(caminho):
        a = caminho[(i - 1) % n] if (fechada or i > 0) else caminho[i]
        b = caminho[(i + 1) % n] if (fechada or i < n - 1) else caminho[i]
        tx, tz = b[0] - a[0], b[1] - a[1]
        c = math.hypot(tx, tz) or 1.0
        nx, nz = tz / c, -tx / c                      # normal à direita do sentido do caminho
        h = espessura / 2
        aneis.append([bm.verts.new((x + nx * h * s, y, z + nz * h * s))
                      for s, y in ((1, -largura / 2), (1, largura / 2), (-1, largura / 2), (-1, -largura / 2))])
    pares = list(zip(aneis, aneis[1:])) + ([(aneis[-1], aneis[0])] if fechada else [])
    for r0, r1 in pares:
        for k in range(4):
            f = bm.faces.new((r0[k], r0[(k + 1) % 4], r1[(k + 1) % 4], r1[k]))
            f.material_index = 0 if k == 0 else 1
            f.smooth = True
    if not fechada:
        for r in (aneis[0], aneis[-1]):
            bm.faces.new(r).material_index = 1
    bm.normal_update()
    me = bpy.data.meshes.new(nome)
    bm.to_mesh(me)
    bm.free()
    me.validate()
    for m in mats:
        me.materials.append(m)
    o = link_new(nome, me)
    return o


def rolo_fita(raio=0.11, largura=0.034, cor=(0.92, 0.92, 0.9), nucleo=0.042, voltas=12, ponta_solta=True,
              inclinacao=28.0, cor_nucleo=(0.2, 0.45, 0.85), nome="produto"):
    """Rolo de fita de velcro (organizador de cabos): a fita é uma espiral de verdade, com as camadas visíveis
    na face, núcleo plástico fino e a ponta solta saindo pela borda e caindo em curva.

    Eixo do rolo em Y local (a face -Y é a que mostrar_produto vira para a câmera), girado `inclinacao` graus em
    Z para aparecer também a borda (sem isso parece um disco; de lado, um rolo de papel toalha). Fita estreita
    (largura bem menor que o raio) é o que diferencia fita de papel. Origem no centro do rolo."""
    from .materiais import velcro
    passo = (raio - nucleo) / voltas
    pts = []
    por_volta = 72
    for i in range(voltas * por_volta + 1):      # horária vista de -Y: a ponta sai pela direita, para baixo
        a = -i / por_volta * math.tau
        r = nucleo + passo * 0.5 + passo * i / por_volta
        pts.append((r * math.cos(a), r * math.sin(a)))
    if ponta_solta:                               # desce tangente e pende um pouco para fora: ponta bem visível
        x, z = pts[-1]
        for k in range(1, 19):
            pts.append((x + 0.00035 * k * k, z - 0.013 * k))
    mats = [velcro(f"{nome}_gancho", cor, "gancho"), velcro(f"{nome}_felpa", cor, "felpa")]
    o = _fita_malha(nome, pts, largura, passo * 0.82, mats)
    # núcleo: anel plástico colorido (não marrom: papelão marrom + branco = papel toalha)
    nuc = prim("cyl", f"{nome}_nucleo", principled(f"{nome}_nucleo", cor_nucleo, 0.4, coat=0.3), (0, 0, 0),
               (nucleo, largura / 2 + 0.002, nucleo), rotation=(90, 0, 0), vertices=48)
    furo = prim("cyl", f"{nome}_furo", principled(f"{nome}_furo", (0.04, 0.04, 0.05), 0.8), (0, 0, 0),
                (nucleo * 0.8, largura / 2 + 0.004, nucleo * 0.8), rotation=(90, 0, 0), vertices=48)
    pecas = [o, nuc, furo]
    for p_ in pecas:
        p_.select_set(True)
    with bpy.context.temp_override(active_object=o, selected_editable_objects=pecas, selected_objects=pecas):
        bpy.ops.object.join()
    o.name = nome
    o.data.transform(Matrix.Rotation(math.radians(inclinacao), 4, "Z"))
    bpy.ops.object.select_all(action="DESELECT")
    return o


def tira_fita(raio=0.03, largura=0.022, cor=(0.92, 0.92, 0.9), espessura=0.003, aba=0.03, nome="tira_fita"):
    """Pedaço de fita fechado em volta de um feixe de cabos (o uso do produto): anel achatado com a ponta
    sobreposta formando uma aba. O feixe corre em X; o anel fica no plano YZ. Origem no centro do feixe."""
    from .materiais import velcro
    pts = []
    n = 64
    for i in range(n + 6):                         # um pouco mais de uma volta: a ponta sobrepõe
        a = i / n * math.tau
        r = raio + espessura * (1.2 if i >= n else 0.0)
        pts.append((r * math.cos(a), r * math.sin(a)))
    x, z = pts[-1]
    ang = math.atan2(z, x) + math.pi / 2
    for k in range(1, 4):                           # aba levantada
        d = aba / 3 * k
        pts.append((x + math.cos(ang) * d + 0.002 * k, z + math.sin(ang) * d))
    mats = [velcro(f"{nome}_gancho", cor, "gancho"), velcro(f"{nome}_felpa", cor, "felpa")]
    o = _fita_malha(nome, pts, largura, espessura, mats)
    o.data.transform(Matrix.Rotation(math.radians(90), 4, "Z"))
    return o
