"""Ator 2.5D dentro de uma cena 2D (motor 25d_camadas): monta o rig, dá a altura em metros e anima.

Convenções do motor 2D: X horizontal, Z vertical (chão em Z = 0), Y profundidade, câmera ortográfica em -Y. O ator fica à frente de
todo o cenário (camadas 0 a ~15 do 2D papel ficam em Y de 0 a -0,15). A profundidade das camadas do ator vira um pequeno balanço
lateral (falso paralaxe), porque a câmera ortográfica não mostra profundidade sozinha.

Animação (todas em chaves do Blender, sem física):
  falar    a boca abre onde há energia no áudio DENTRO das palavras do próprio ator (várias vozes: só as dele);
  piscar   olhos fechados por 3 quadros em intervalos irregulares;
  idle     respira, inclina a cabeça, balança os braços e as camadas (mais forte enquanto fala);
  gesto    levanta um braço por um instante.
"""
import json
import math
import wave
from pathlib import Path

import bpy

from estudio2d import papel as P

from . import rig as rig_comum

ALTURA_PADRAO_M = 1.75
Y_BASE, Y_POR_Z = -0.20, 0.40     # à frente do cenário; z do papel (-0,12 a 0,16) vira de -0,15 a -0,26 de Y


def _material(nome, caminho):
    img = bpy.data.images.load(str(caminho))
    img.alpha_mode = "STRAIGHT"
    return P.material_imagem(nome, img)


def material_3d(nome, caminho):
    """Camada num cenário 3D (EEVEE): textura com alfa, pouco brilho e uma emissão fraca da própria cor, para o desenho não
    escurecer nem lavar com a luz do cômodo; a luz do cenário ainda modela um pouco (e o plano projeta sombra no chão)."""
    img = bpy.data.images.load(str(caminho))
    img.alpha_mode = "STRAIGHT"
    m = bpy.data.materials.new(nome)
    m.use_nodes = True
    nos, lig = m.node_tree.nodes, m.node_tree.links
    pr = nos["Principled BSDF"]
    tex = nos.new("ShaderNodeTexImage")
    tex.image = img
    lig.new(tex.outputs["Color"], pr.inputs["Base Color"])
    lig.new(tex.outputs["Alpha"], pr.inputs["Alpha"])
    lig.new(tex.outputs["Color"], pr.inputs["Emission Color"])
    pr.inputs["Emission Strength"].default_value = 0.55
    pr.inputs["Roughness"].default_value = 1.0
    for rotulo in ("Specular IOR Level", "Specular"):
        if rotulo in pr.inputs:
            pr.inputs[rotulo].default_value = 0.0
    nos.active = tex
    return m


def emissivo(objetos, forca=0.8):
    """Converte as cores chapadas do motor 2D (diffuse_color, vistas só pelo Workbench) em materiais do EEVEE, para o produto e os
    ícones do 2D papel poderem entrar num cenário 3D com a mesma cor."""
    feitos = {}
    for o in objetos:
        for i, m in enumerate(o.data.materials if getattr(o.data, "materials", None) is not None else []):
            if m is None or (m.use_nodes and any(n.type == "TEX_IMAGE" for n in m.node_tree.nodes)):
                continue
            if m.name not in feitos:
                n = bpy.data.materials.new(m.name + "_eevee")
                n.use_nodes = True
                pr = n.node_tree.nodes["Principled BSDF"]
                pr.inputs["Base Color"].default_value = tuple(m.diffuse_color)
                pr.inputs["Emission Color"].default_value = tuple(m.diffuse_color)
                pr.inputs["Emission Strength"].default_value = forca
                pr.inputs["Roughness"].default_value = 1.0
                feitos[m.name] = n
            o.data.materials[i] = feitos[m.name]


def _invisivel(nome):
    """Material de textura 100% transparente: serve de marcador para a telemetria (a caixa conta, o desenho não aparece)."""
    img = bpy.data.images.new(nome + "_vazia", 4, 4, alpha=True)
    img.pixels = [0.0] * (4 * 4 * 4)
    img.alpha_mode = "STRAIGHT"
    return P.material_imagem(nome + "_mat", img)


def energia(wav, fps, atraso):
    """RMS do áudio por quadro do vídeo (a fala começa em `atraso`). Devolve (lista por quadro-1, limiar de boca aberta)."""
    import numpy as np
    with wave.open(str(wav), "rb") as w:
        n, sr, canais, larg = w.getnframes(), w.getframerate(), w.getnchannels(), w.getsampwidth()
        bruto = w.readframes(n)
    dados = np.frombuffer(bruto, dtype={1: np.int8, 2: np.int16, 4: np.int32}[larg]).astype(np.float32)
    if canais > 1:
        dados = dados.reshape(-1, canais).mean(axis=1)
    dados /= float(1 << (8 * larg - 1))
    por_quadro = sr / fps
    total = int(n / sr * fps) + 1
    rms = []
    for q in range(total):
        a, b = int(q * por_quadro), int((q + 1) * por_quadro)
        trecho = dados[a:b]
        rms.append(float(np.sqrt(np.mean(trecho ** 2))) if len(trecho) else 0.0)
    ativos = sorted(v for v in rms if v > 1e-4)
    limiar = 0.3 * ativos[int(len(ativos) * 0.9)] if ativos else 1.0
    return rms, limiar


class Ator25D:
    def __init__(self, T, pasta, x, quem="personagem", altura_m=ALTURA_PADRAO_M, nome="ator", y=None, material=None):
        """`y`: profundidade do ator (padrão: à frente do cenário 2D). `material`: fábrica de material (padrão: Workbench 2D; no cenário
        3D use `material_3d`). O ator sempre olha para -Y (a câmera fica desse lado)."""
        self.T, self.quem, self.nome = T, quem, nome
        self.y_base = Y_BASE if y is None else y
        spec = json.loads((Path(pasta) / "ator25d.json").read_text(encoding="utf-8"))
        if "figura" not in spec:
            raise ValueError("ator25d.json sem `figura`: rode ator25d.figura.completar antes")
        fx0, fy0, fx1, fy1 = spec["figura"]
        self.k = altura_m / (fy1 - fy0)
        self.x = x
        self.rig = rig_comum.montar(spec, pasta, material or _material, self.k, origem=(x, 0.0), ref=((fx0 + fx1) / 2, fy1),
                                    y_base=self.y_base, y_por_z=Y_POR_Z, nome=nome)
        self.spec, self.altura = spec, altura_m
        self.caixas = {c["papel"]: c["caixa"] for c in spec["camadas"] if c.get("caixa")}
        self.z = {c["papel"]: c["z"] for c in spec["camadas"]}
        self._base = {p: (o.location.x, o.location.y, o.location.z) for p, o in self.rig.vazios.items()}
        self._base_plano = {p: tuple(o.location) for p, o in self.rig.planos.items()}
        self._gestos = {}   # braço -> [(início, fim)] em s: o balanço contínuo respeita
        self.fala = []   # (início, fim) em s do vídeo em que ESTE ator fala
        self._ref = ((fx0 + fx1) / 2, fy1)
        # estado inicial: olhos abertos, boca fechada
        for papel, visivel in (("olhos", True), ("olhos_fechados", False), ("boca", True), ("boca_aberta", False)):
            if papel in self.rig.planos:
                P.visivel(self.rig.planos[papel], 1, visivel)
        cx = self.caixa_mundo("corpo")
        self.corpo_x = (cx[0] + cx[2]) / 2 if cx else x

    # ---- medidas no mundo (m)
    def para_mundo(self, px, py):
        return self.x + (px - self._ref[0]) * self.k, (self._ref[1] - py) * self.k

    def caixa_mundo(self, papel):
        b = self.caixas.get(papel)
        if not b:
            return None
        x0, z1 = self.para_mundo(b[0], b[1])
        x1, z0 = self.para_mundo(b[2], b[3])
        return (x0, z0, x1, z1)

    def centro_rosto(self):
        """(x, z) do centro da cabeça no mundo: a câmera enquadra o rosto aqui."""
        c = self.caixa_mundo("cabeca")
        return ((c[0] + c[2]) / 2, (c[1] + c[3]) / 2)

    def marcador_rosto(self):
        """Malha invisível sobre a cabeça, para a telemetria (LEGENDA_COBRE_ZONA, PERSONAGEM_FORA_DE_QUADRO)."""
        c = self.caixa_mundo("cabeca")
        bpy.ops.mesh.primitive_plane_add(size=1.0)
        m = bpy.context.active_object
        m.name = f"{self.nome}.rosto"
        m.rotation_euler = (math.radians(90), 0, 0)
        m.scale = (c[2] - c[0], c[3] - c[1], 1.0)
        m.location = ((c[0] + c[2]) / 2, self.y_base - 0.05, (c[1] + c[3]) / 2)
        m.data.materials.append(_invisivel(m.name))
        m.hide_render = True        # só a telemetria usa; no EEVEE o material seria um quadrado preto opaco
        return m

    # ---- fala
    def falar(self, palavras, atraso, wav=None):
        """Boca aberta nos quadros com energia dentro das palavras deste ator. Sem áudio, abre e fecha pelo ritmo das palavras."""
        T = self.T
        minhas = [w for w in palavras if w.get("quem", self.quem) == self.quem]
        self.fala = [(w["inicio"] + atraso, w["fim"] + atraso) for w in minhas]
        if "boca_aberta" not in self.rig.planos:
            return
        aberta = [False] * (T.total + 2)
        if wav and Path(wav).exists():
            rms, limiar = energia(wav, T.fps, atraso)
            for f in range(1, T.total + 1):
                t = T.S(f)
                if any(a - 0.02 <= t <= b + 0.04 for a, b in self.fala):
                    q = int(round((t - atraso) * T.fps))
                    aberta[f] = 0 <= q < len(rms) and rms[q] > limiar
        else:
            for a, b in self.fala:
                f = T.F(a)
                alterna = True
                while T.S(f) < b:
                    for g in range(f, min(f + 3, T.total + 1)):
                        aberta[g] = alterna
                    alterna = not alterna
                    f += 3
        for f in range(2, T.total):                     # fecha buracos de 1 quadro (a boca não treme)
            if not aberta[f] and aberta[f - 1] and aberta[f + 1]:
                aberta[f] = True
        anterior = False
        for f in range(1, T.total + 1):
            if aberta[f] != anterior:
                P.visivel(self.rig.planos["boca_aberta"], f, aberta[f])
                P.visivel(self.rig.planos["boca"], f, not aberta[f])
                anterior = aberta[f]

    def piscar(self, de=1.6, ate=None, a_cada=3.1):
        if "olhos_fechados" not in self.rig.planos:
            return
        t, ate = de, ate or self.T.fim - 0.3
        while t < ate:
            for papel, quando, vis in (("olhos", t, False), ("olhos_fechados", t, True), ("olhos", t + 0.125, True), ("olhos_fechados", t + 0.125, False)):
                P.visivel(self.rig.planos[papel], self.T.F(quando), vis)
            t += a_cada + (0.7 if int(t) % 2 else -0.4)

    # ---- movimento contínuo
    def _falando_em(self, t):
        return 1.0 if any(a - 0.15 <= t <= b + 0.25 for a, b in self.fala) else 0.0

    def idle(self, passo=0.25):
        """Respira, inclina a cabeça, balança braços e camadas. Chamar DEPOIS de falar() (a fala aumenta a amplitude)."""
        T, v = self.T, self.rig.vazios
        fase = lambda t, periodo, deslocamento=0.0: math.sin(2 * math.pi * t / periodo + deslocamento)  # noqa: E731
        k = self.altura / ALTURA_PADRAO_M
        t = 0.0
        while t <= T.fim + passo:
            f = T.F(t)
            fal = self._falando_em(t)
            if "corpo" in v:
                P.chave(v["corpo"], "scale", f, (1, 1, 1 + 0.012 * fase(t, 2.6)))
            cab = v["cabeca"]
            bx, by, bz = self._base["cabeca"]
            P.chave(cab, "rotation_euler", f, (0, math.radians(2.2 + 2.6 * fal) * fase(t, 3.1, 0.6), 0))
            P.chave(cab, "location", f, (bx, by, bz + (0.006 + 0.008 * fal) * k * fase(t, 1.55)))
            for papel, sinal in (("braco_tras", -1), ("braco_frente", 1)):
                if papel in v and not any(a - 0.1 <= t <= b + 0.1 for a, b in self._gestos.get(papel, [])):
                    P.chave(v[papel], "rotation_euler", f, (0, math.radians(3.5 + 5 * fal) * fase(t, 2.2, sinal * 0.9), 0))
            for papel, plano in self.rig.planos.items():   # falso paralaxe: quanto mais perto da câmera, mais anda de lado
                prof = self.z[papel] / 0.16
                bx_, by_, bz_ = self._base_plano[papel]
                P.chave(plano, "location", f, (bx_ + 0.016 * k * prof * fase(t, 4.0), by_, bz_))
            t += passo

    def gesto(self, t, quem_braco="braco_frente", graus=32, sobe=0.22, segura=0.55, desce=0.3):
        """Levanta o braço para fora do corpo (câmera de frente: o braço da direita do desenho gira no sentido anti-horário)."""
        v = self.rig.vazios.get(quem_braco)
        if v is None:
            return
        box = self.caixas.get(quem_braco)
        lado = 1 if box and (box[0] + box[2]) / 2 > (self._ref[0]) else -1      # +1 = braço do lado direito do desenho
        ang = -lado * math.radians(graus)
        f0, f1, f2, f3 = (self.T.F(t), self.T.F(t + sobe), self.T.F(t + sobe + segura), self.T.F(t + sobe + segura + desce))
        P.chave(v, "rotation_euler", f0, (0, 0, 0))
        P.chave(v, "rotation_euler", f1, (0, ang, 0))
        P.chave(v, "rotation_euler", f2, (0, ang, 0))
        P.chave(v, "rotation_euler", f3, (0, 0, 0))
        self._gestos.setdefault(quem_braco, []).append((t, t + sobe + segura + desce))
