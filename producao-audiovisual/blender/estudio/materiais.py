"""Materiais procedurais (extraídos de v3/cena.py, linhas 162–387). Sem texturas externas."""
import math

import bpy


def principled(name, cor, rough=0.5, **extra):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*cor[:3], 1)
    b.inputs["Roughness"].default_value = rough
    nomes = {"metal": "Metallic", "spec": "Specular IOR Level", "coat": "Coat Weight",
             "sss": "Subsurface Weight", "trans": "Transmission Weight", "ior": "IOR",
             "sheen": "Sheen Weight", "emit": "Emission Strength", "alpha": "Alpha"}
    for k, v in extra.items():
        if k == "emit_cor":
            b.inputs["Emission Color"].default_value = (*v[:3], 1)
        elif k == "sss_raio":
            b.inputs["Subsurface Radius"].default_value = v
        else:
            b.inputs[nomes[k]].default_value = v
    m.diffuse_color = (*cor[:3], 1)
    return m


def nos(m):
    return m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]


def bump_ruido(m, escala=60.0, forca=0.15, detalhe=4.0):
    """Relevo fino (tecido, reboco): ruído -> Bump -> Normal."""
    n, l, b = nos(m)
    tc = n.new("ShaderNodeTexCoord")
    rz = n.new("ShaderNodeTexNoise")
    rz.inputs["Scale"].default_value = escala
    rz.inputs["Detail"].default_value = detalhe
    l.new(tc.outputs["Object"], rz.inputs["Vector"])
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = forca
    l.new(rz.outputs["Fac"], bp.inputs["Height"])
    l.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def mat_madeira(name, claro, escuro, rough=0.35, escala=2.5, coat=0.3):
    m = principled(name, claro, rough, coat=coat)
    n, l, b = nos(m)
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.25, 1.0, 1.0)
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    wv = n.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = "Y"
    wv.inputs["Scale"].default_value = escala
    wv.inputs["Distortion"].default_value = 4.0
    wv.inputs["Detail"].default_value = 4.0
    wv.inputs["Detail Scale"].default_value = 2.0
    l.new(mp.outputs["Vector"], wv.inputs["Vector"])
    cr = n.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].color = (*escuro[:3], 1)
    cr.color_ramp.elements[1].color = (*claro[:3], 1)
    l.new(wv.outputs["Fac"], cr.inputs["Fac"])
    l.new(cr.outputs["Color"], b.inputs["Base Color"])
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.05
    l.new(wv.outputs["Fac"], bp.inputs["Height"])
    l.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def mat_assoalho(nome="assoalho", cores=((0.8, 0.42, 0.15), (0.64, 0.3, 0.1), (0.25, 0.13, 0.06))):
    m = principled(nome, (0.85, 0.55, 0.28), 0.32, coat=0.25)
    n, l, b = nos(m)
    tc = n.new("ShaderNodeTexCoord")
    br = n.new("ShaderNodeTexBrick")
    br.offset = 0.5
    br.squash = 1.0
    br.inputs["Color1"].default_value = (*cores[0], 1)
    br.inputs["Color2"].default_value = (*cores[1], 1)
    br.inputs["Mortar"].default_value = (*cores[2], 1)
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.006
    br.inputs["Brick Width"].default_value = 1.1
    br.inputs["Row Height"].default_value = 0.16
    br.inputs["Bias"].default_value = 0.0
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(90))
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    l.new(mp.outputs["Vector"], br.inputs["Vector"])
    wv = n.new("ShaderNodeTexWave")
    wv.inputs["Scale"].default_value = 3.0
    wv.inputs["Distortion"].default_value = 8.0
    l.new(mp.outputs["Vector"], wv.inputs["Vector"])
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.18
    l.new(br.outputs["Color"], mix.inputs["A"])
    l.new(wv.outputs["Color"], mix.inputs["B"])
    l.new(mix.outputs["Result"], b.inputs["Base Color"])
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.25
    bp.invert = True
    l.new(br.outputs["Fac"], bp.inputs["Height"])
    l.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def mat_tecido_xadrez(nome, cor_a, cor_b, escala=6.0, rough=0.85, sheen=0.5):
    """Tecido com xadrez (pijama, cobertor) + relevo fino da trama."""
    m = principled(nome, cor_a, rough, sheen=sheen)
    n, l, b = nos(m)
    tc = n.new("ShaderNodeTexCoord")
    ck = n.new("ShaderNodeTexChecker")
    ck.inputs["Scale"].default_value = escala
    ck.inputs["Color1"].default_value = (*cor_a, 1)
    ck.inputs["Color2"].default_value = (*cor_b, 1)
    l.new(tc.outputs["Object"], ck.inputs["Vector"])
    l.new(ck.outputs["Color"], b.inputs["Base Color"])
    rz = n.new("ShaderNodeTexNoise")
    rz.inputs["Scale"].default_value = 180.0
    l.new(tc.outputs["Object"], rz.inputs["Vector"])
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.15
    l.new(rz.outputs["Fac"], bp.inputs["Height"])
    l.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def mat_listrado(nome, cor_a, cor_b, escala=14.0, rough=0.8, eixo="Z"):
    """Listras (pijama/meia) via onda em bandas."""
    m = principled(nome, cor_a, rough, sheen=0.4)
    n, l, b = nos(m)
    tc = n.new("ShaderNodeTexCoord")
    wv = n.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = eixo
    wv.wave_profile = "SAW"
    wv.inputs["Scale"].default_value = escala
    l.new(tc.outputs["Object"], wv.inputs["Vector"])
    lt = n.new("ShaderNodeMath")
    lt.operation = "GREATER_THAN"
    lt.inputs[1].default_value = 0.55
    l.new(wv.outputs["Fac"], lt.inputs[0])
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (*cor_a, 1)
    mix.inputs["B"].default_value = (*cor_b, 1)
    l.new(lt.outputs[0], mix.inputs["Factor"])
    l.new(mix.outputs["Result"], b.inputs["Base Color"])
    return bump_ruido(m, 160, 0.12)


def mat_pano():
    """Microfibra rosa com waffle e debrum; object.color[0] = umidade (0..1)."""
    m = principled("pano", (0.95, 0.22, 0.5), 0.85, sheen=0.6)
    n, l, b = nos(m)
    tc = n.new("ShaderNodeTexCoord")
    ck = n.new("ShaderNodeTexChecker")
    ck.inputs["Scale"].default_value = 70.0
    l.new(tc.outputs["UV"], ck.inputs["Vector"])
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.35
    l.new(ck.outputs["Fac"], bp.inputs["Height"])
    l.new(bp.outputs["Normal"], b.inputs["Normal"])
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["UV"], sep.inputs[0])

    def borda(sock):
        a = n.new("ShaderNodeMath"); a.operation = "PINGPONG"; a.inputs[1].default_value = 0.5
        l.new(sock, a.inputs[0])
        c = n.new("ShaderNodeMath"); c.operation = "LESS_THAN"; c.inputs[1].default_value = 0.035
        l.new(a.outputs[0], c.inputs[0])
        return c.outputs[0]
    mx = n.new("ShaderNodeMath"); mx.operation = "MAXIMUM"
    l.new(borda(sep.outputs["X"]), mx.inputs[0])
    l.new(borda(sep.outputs["Y"]), mx.inputs[1])
    cor = n.new("ShaderNodeMix"); cor.data_type = "RGBA"
    cor.inputs["A"].default_value = (0.95, 0.22, 0.5, 1)
    cor.inputs["B"].default_value = (0.55, 0.08, 0.3, 1)
    l.new(mx.outputs[0], cor.inputs["Factor"])
    oi = n.new("ShaderNodeObjectInfo")
    sp = n.new("ShaderNodeSeparateColor")
    l.new(oi.outputs["Color"], sp.inputs[0])
    molh = n.new("ShaderNodeMix"); molh.data_type = "RGBA"; molh.blend_type = "MULTIPLY"
    molh.inputs["B"].default_value = (0.5, 0.42, 0.6, 1)
    l.new(sp.outputs["Red"], molh.inputs["Factor"])
    l.new(cor.outputs["Result"], molh.inputs["A"])
    l.new(molh.outputs["Result"], b.inputs["Base Color"])
    rg = n.new("ShaderNodeMapRange")
    rg.inputs["To Min"].default_value = 0.85
    rg.inputs["To Max"].default_value = 0.45
    l.new(sp.outputs["Red"], rg.inputs["Value"])
    l.new(rg.outputs["Result"], b.inputs["Roughness"])
    return m


def mat_ceu(nome="ceu", baixo=(0.95, 0.9, 0.75), alto=(0.35, 0.62, 1.0), forca=1.6):
    """Gradiente vertical emissivo (paisagem vista pela janela)."""
    m = bpy.data.materials.new(nome)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.remove(n["Principled BSDF"])
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Generated"], sep.inputs[0])
    cr = n.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].color = (*baixo, 1)
    cr.color_ramp.elements[1].color = (*alto, 1)
    l.new(sep.outputs["Z"], cr.inputs["Fac"])
    em = n.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = forca
    l.new(cr.outputs["Color"], em.inputs["Color"])
    l.new(em.outputs[0], n["Material Output"].inputs["Surface"])
    return m


def emissivo(name, cor, forca):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.remove(n["Principled BSDF"])
    em = n.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*cor[:3], 1)
    em.inputs["Strength"].default_value = forca
    l.new(em.outputs[0], n["Material Output"].inputs["Surface"])
    return m


# Paleta do personagem da v3; episódios trocam só o que precisarem.
ROUPA_V3 = {
    "moletom": (1.0, 0.3, 0.02), "moletom_escuro": (0.62, 0.14, 0.01),
    "calca": (0.12, 0.2, 0.42), "pele": (0.85, 0.44, 0.25), "cabelo": (0.13, 0.06, 0.035),
    "iris": (0.25, 0.55, 0.12),
}


def paleta(roupa=None):
    """Dicionário de materiais base (personagem + utilitários). roupa sobrescreve cores."""
    c = dict(ROUPA_V3)
    c.update({k: v for k, v in (roupa or {}).items() if isinstance(v, (tuple, list))})
    M = {
        "pele": principled("pele", c["pele"], 0.5, sss=0.08, sss_raio=(0.5, 0.2, 0.1)),
        "bochecha": principled("bochecha", (1.0, 0.45, 0.42), 0.6),
        "cabelo": principled("cabelo", c["cabelo"], 0.42, coat=0.2),
        "moletom": bump_ruido(principled("moletom", c["moletom"], 0.8, sheen=0.3), 140, 0.12),
        "moletom_escuro": bump_ruido(principled("moletom_escuro", c["moletom_escuro"], 0.8, sheen=0.3), 140, 0.12),
        "cordao": principled("cordao", (0.97, 0.96, 0.92), 0.6),
        "calca": bump_ruido(principled("calca", c["calca"], 0.75), 220, 0.2),
        "tenis": principled("tenis", (0.97, 0.97, 0.97), 0.45),
        "tenis_cor": principled("tenis_cor", (0.0, 0.75, 0.72), 0.4),
        "sola": principled("sola", (0.0, 0.5, 0.5), 0.6),
        "olho": principled("olho", (1.0, 1.0, 1.0), 0.25, coat=0.6, emit=0.25, emit_cor=(1, 1, 1)),
        "iris": principled("iris", c["iris"], 0.2, coat=0.6),
        "pupila": principled("pupila", (0.01, 0.01, 0.015), 0.1, coat=0.6),
        "brilho": emissivo("brilho", (1, 1, 1), 6.0),
        "boca": principled("boca", (0.07, 0.005, 0.012), 0.7),
        "dentes": principled("dentes", (0.98, 0.97, 0.92), 0.3),
        "lingua": principled("lingua", (0.8, 0.2, 0.25), 0.5),
        "agua": principled("agua", (0.05, 0.42, 1.0), 0.02, trans=0.3, ior=1.33, coat=1.0),
        "metal": principled("metal", (0.85, 0.85, 0.88), 0.25, metal=1.0),
        "branco_tinta": principled("branco_tinta", (0.95, 0.93, 0.88), 0.45),
    }
    M["agua"].use_raytrace_refraction = True
    # Materiais trocáveis por episódio (ex.: pijama listrado no lugar do moletom)
    for k, v in (roupa or {}).items():
        if isinstance(v, bpy.types.Material):
            M[k] = v
    return M


def vidro(nome="vidro", alpha=0.22):
    m = principled(nome, (0.8, 0.95, 1.0), 0.04, coat=1.0, alpha=alpha, emit=0.05, emit_cor=(0.8, 0.95, 1.0))
    m.surface_render_method = "BLENDED"
    m.use_transparency_overlap = True
    return m


def mat_azulejo(nome, cor, rejunte=(0.82, 0.82, 0.8), escala=8.0, rough=0.32, eixo="XZ"):
    """Azulejo quadrado com rejunte (textura de tijolo com deslocamento zero) e brilho de esmalte."""
    m = principled(nome, cor, rough, coat=0.12)
    n, l, b = nos(m)
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    comb = n.new("ShaderNodeCombineXYZ")
    l.new(tc.outputs["Object"], sep.inputs[0])
    # parede no plano XZ (fundo) ou YZ (lateral): usa os dois eixos que variam
    a, c = {"XZ": ("X", "Z"), "YZ": ("Y", "Z"), "XY": ("X", "Y")}[eixo]
    l.new(sep.outputs[a], comb.inputs["X"])
    l.new(sep.outputs[c], comb.inputs["Y"])
    br = n.new("ShaderNodeTexBrick")
    br.offset = 0.0
    br.inputs["Scale"].default_value = escala
    br.inputs["Mortar Size"].default_value = 0.012
    br.inputs["Brick Width"].default_value = 1.0
    br.inputs["Row Height"].default_value = 1.0
    br.inputs["Color1"].default_value = (*cor, 1)
    br.inputs["Color2"].default_value = (*[min(1.0, v * 0.96) for v in cor], 1)
    br.inputs["Mortar"].default_value = (*rejunte, 1)
    l.new(comb.outputs[0], br.inputs["Vector"])
    l.new(br.outputs["Color"], b.inputs["Base Color"])
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.3
    bp.invert = True
    l.new(br.outputs["Fac"], bp.inputs["Height"])
    l.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def mat_ruido_cor(nome, cor_a, cor_b, escala=6.0, rough=0.8, relevo=0.2):
    """Duas cores misturadas por ruído (grama, cimento, terra, casca)."""
    m = principled(nome, cor_a, rough)
    n, l, b = nos(m)
    tc = n.new("ShaderNodeTexCoord")
    rz = n.new("ShaderNodeTexNoise")
    rz.inputs["Scale"].default_value = escala
    rz.inputs["Detail"].default_value = 6.0
    l.new(tc.outputs["Object"], rz.inputs["Vector"])
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (*cor_a, 1)
    mix.inputs["B"].default_value = (*cor_b, 1)
    l.new(rz.outputs["Fac"], mix.inputs["Factor"])
    l.new(mix.outputs["Result"], b.inputs["Base Color"])
    if relevo:
        bp = n.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = relevo
        l.new(rz.outputs["Fac"], bp.inputs["Height"])
        l.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def velcro(nome="velcro", cor=(0.92, 0.92, 0.9), lado="felpa"):
    """Fita de velcro fosca. lado="felpa": fibras macias (ruído fino, sheen alto); lado="gancho": ganchinhos
    (células de Voronoi bem pequenas, um pouco mais brilhantes). Em 720p a textura aparece como trama fosca e
    pontilhada, o que tira o ar de "papel toalha" de um rolo branco liso."""
    gancho = lado == "gancho"
    m = principled(nome, cor, 0.7 if gancho else 0.95, sheen=0.2 if gancho else 0.8)
    n, l, b = nos(m)
    tc = n.new("ShaderNodeTexCoord")
    if gancho:
        tx = n.new("ShaderNodeTexVoronoi")
        tx.inputs["Scale"].default_value = 420.0
        saida = tx.outputs["Distance"]
    else:
        tx = n.new("ShaderNodeTexNoise")
        tx.inputs["Scale"].default_value = 320.0
        tx.inputs["Detail"].default_value = 8.0
        saida = tx.outputs["Fac"]
    l.new(tc.outputs["Object"], tx.inputs["Vector"])
    # leve variação de tom (a trama escurece nas fendas): cor * (0.82..1)
    rampa = n.new("ShaderNodeMapRange")
    rampa.inputs["To Min"].default_value = 0.82
    l.new(saida, rampa.inputs["Value"])
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    mix.inputs["A"].default_value = (*cor[:3], 1)
    l.new(rampa.outputs["Result"], mix.inputs["B"])
    l.new(mix.outputs["Result"], b.inputs["Base Color"])
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.55
    bp.inputs["Distance"].default_value = 0.002
    l.new(saida, bp.inputs["Height"])
    l.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m
