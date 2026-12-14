"""Base automática de todo episódio: fala (visemas), piscadas, respiração, olhar e microsacadas.

    from estudio.animacao import base as vida_base
    ...toda a animação manual...
    vida_base.vida(p)                 # por último: lê as curvas para não apagar o que foi feito à mão

Camadas que não brigam com a animação manual:
  * fala: shape keys v_* da boca (expressao() não mexe nelas); somam à emoção;
  * respiração: escala do objeto do tronco (canal que nada mais usa);
  * piscar/microsacadas: inserem chaves calculadas a partir do valor ATUAL da curva e pulam
    trechos com chave manual próxima ou olho fechado.
"""
import math

import bpy
from mathutils import Vector

from .. import estilo
from ..base import fcurves, rot
from . import logica
from .registro import acao

_VIS = ("v_A", "v_E", "v_I", "v_O", "v_U", "v_M", "v_F")


def _curva(obj, caminho, indice=0):
    ad = obj.animation_data
    if not ad or not ad.action:
        return None
    for fc in fcurves(ad.action):
        if fc.data_path == caminho and fc.array_index == indice:
            return fc
    return None


def _tem_chave_perto(fc, quadro, raio):
    return fc is not None and any(abs(kp.co.x - quadro) <= raio for kp in fc.keyframe_points)


# ------------------------------------------------------------------ fala
@acao("fala", "base", "Lábios sincronizados com o palavras.json (visemas A/E/I/O/U/M/F somados à emoção).", None,
      {"palavras": "T.palavras", "atraso": "T.atraso", "intensidade": 1.0, "de": None, "ate": None})
def fala(p, palavras=None, atraso=None, intensidade=1.0, de=None, ate=None):
    """Chaveia os visemas. de/ate (s, no vídeo) recortam o trecho (ex.: só as falas dele)."""
    T = p.t
    palavras = T.palavras if palavras is None else palavras
    atraso = T.atraso if atraso is None else atraso
    # Duas vozes (contrato 0.3): a boca dele só mexe nas palavras do personagem, nunca nas do narrador.
    sel = [w for w in palavras if w.get("quem", "personagem") != "narrador"
           and (de is None or w["inicio"] + atraso >= de - 1e-6)
           and (ate is None or w["fim"] + atraso <= ate + 1e-6)]
    chaves = logica.visemas(sel, atraso, T.fps, intensidade)
    blocos = [parte.data.shape_keys.key_blocks for parte in p.boca_partes]
    if chaves:      # repouso antes da primeira palavra (sem isso a curva estende o 1º visema para trás)
        chaves = [(chaves[0][0] - 2 / T.fps, None, 0.0), *chaves]
    for t, v, peso in chaves:
        fr = T.F(t)
        for kb in blocos:
            for nome in _VIS:
                k = kb[nome]
                k.value = peso if v and nome == "v_" + v else 0.0
                k.keyframe_insert("value", frame=fr)
    return chaves


# ------------------------------------------------------------------ boca fechada no silêncio
# Teto das formas de emoção quando o personagem NÃO está falando (narrador ou silêncio): sem isso o "O" ou o
# "grito" de uma reação fica de boca escancarada por segundos, e com os visemas por cima a boca deforma.
TETO_SILENCIO = {"O": 0.15, "grito": 0.15, "bocejo": 0.15, "ops": 0.25, "dor": 0.3, "sorriso": 0.45}


@acao("boca_silencio", "base", "Limita as formas de boca aberta das emoções fora das falas do personagem.", None,
      {"tetos": "TETO_SILENCIO", "passo": 2})
def boca_silencio(p, tetos=None, passo=2):
    T = p.t
    tetos = TETO_SILENCIO if tetos is None else tetos
    falando = logica.trechos_de_fala(T.palavras or [], T.atraso)
    n = 0
    for parte in p.boca_partes:
        chaves = parte.data.shape_keys
        for nome, teto in tetos.items():
            kb = chaves.key_blocks.get(nome)
            fc = _curva(chaves, f'key_blocks["{nome}"].value')
            if kb is None or fc is None:
                continue
            for fr in range(T.F(0.0), T.F(T.fim) + 1, passo):
                t = T.S(fr)
                if any(a <= t <= b for a, b in falando):
                    continue
                if fc.evaluate(fr) > teto + 1e-3:
                    kb.value = teto
                    kb.keyframe_insert("value", frame=fr)
                    n += 1
    return n


# ------------------------------------------------------------------ piscadas
@acao("piscar_auto", "base", "Piscadas naturais a cada 2–5 s, sem apagar pálpebras manuais nem piscar de olho fechado.",
      None, {"ini": 0.0, "fim": "T.fim", "semente": 1})
def piscar_auto(p, ini=0.0, fim=None, semente=1):
    T = p.t
    fim = T.fim if fim is None else fim
    cfg = estilo.PISCADA
    fc = _curva(p.palpebras[0], "rotation_euler", 0)

    def valor(fr):
        return math.degrees(fc.evaluate(fr)) if fc else p.ABERTO
    # trechos de olho (quase) fechado viram bloqueio
    bloqueios, a = [], None
    for fr in range(T.F(ini), T.F(fim) + 1):
        fechado = valor(fr) > cfg["olho_fechado_acima"]
        if fechado and a is None:
            a = T.S(fr)
        elif not fechado and a is not None:
            bloqueios.append((a, T.S(fr)))
            a = None
    if a is not None:
        bloqueios.append((a, fim))
    feitas = []
    planos = []
    for t in logica.agenda_piscadas(ini, fim, semente, bloqueios):
        fr = T.F(t)
        if _tem_chave_perto(fc, fr, 4):
            continue
        planos.append((fr, valor(fr - cfg["fecha"]), valor(fr + cfg["abre"])))
    for fr, antes, depois in planos:     # valores lidos antes de inserir qualquer chave
        for pal in p.palpebras:
            rot(pal, fr - cfg["fecha"], antes)
            rot(pal, fr, p.FECHADO)
            rot(pal, fr + cfg["abre"], depois)
        feitas.append(T.S(fr))
    return feitas


# ------------------------------------------------------------------ respiração
@acao("respirar", "base", "Peito sobe e desce (escala sutil do tronco). agitada=True acelera (susto, esforço).", None,
      {"ini": 0.0, "fim": "T.fim", "agitada": False})
def respirar(p, ini=0.0, fim=None, agitada=False, amplitude=None):
    T = p.t
    fim = T.fim if fim is None else fim
    cfg = estilo.RESPIRACAO
    periodo = cfg["agitada_periodo"] if agitada else cfg["periodo"]
    a = (amplitude or cfg["amplitude"]) * (1.4 if agitada else 1.0)
    tr = p.tronco
    t = ini
    k = 0
    while t <= fim + 1e-6:
        s = math.sin(k * math.pi / 2)
        tr.scale = (1 + a * s, 1 + a * 1.3 * s, 1 + a * 0.5 * s)
        tr.keyframe_insert("scale", frame=T.F(t))
        t += periodo / 4
        k += 1


# ------------------------------------------------------------------ olhar
def _direcao_olho(p, olhar_obj, ponto):
    centro = olhar_obj.parent
    m = centro.matrix_world
    g = (m.inverted() @ Vector(ponto)).normalized()
    ax = -math.degrees(math.asin(max(-1.0, min(1.0, g.z))))
    az = math.degrees(math.atan2(g.x, -g.y))
    return max(-35.0, min(35.0, ax)), max(-45.0, min(45.0, az))


@acao("olhar_para", "base", "Os olhos miram um ponto do mundo (ex.: produto, câmera); cada olho converge.", None,
      {"seg": "s", "ponto": "(x, y, z) mundo"})
def olhar_para(p, seg, ponto):
    sc = bpy.context.scene
    fr = p.t.F(seg)
    atual = sc.frame_current
    sc.frame_set(fr)
    bpy.context.view_layer.update()
    angs = [_direcao_olho(p, o, ponto) for o in p.olhares]
    for o, (ax, az) in zip(p.olhares, angs):
        rot(o, fr, ax, 0, az)
    sc.frame_set(atual)
    return angs


@acao("microsacadas", "base", "Pequenos saltos do olhar (±2,5°) para os olhos não ficarem parados.", None,
      {"ini": 0.0, "fim": "T.fim", "semente": 3})
def microsacadas(p, ini=0.0, fim=None, semente=3):
    import random
    T = p.t
    fim = T.fim if fim is None else fim
    cfg = estilo.MICROSACADA
    rng = random.Random(semente)
    curvas = [(_curva(o, "rotation_euler", 0), _curva(o, "rotation_euler", 2)) for o in p.olhares]
    t = ini + rng.uniform(*cfg["intervalo"])
    planos = []
    while t < fim - 0.2:
        fr = T.F(t)
        if not any(_tem_chave_perto(c, fr, 3) for par in curvas for c in par):
            dx, dz = rng.uniform(-1, 1) * cfg["amplitude"], rng.uniform(-1, 1) * cfg["amplitude"] * 0.6
            vals = []
            for (cx, cz) in curvas:
                bx = math.degrees(cx.evaluate(fr)) if cx else 0.0
                bz = math.degrees(cz.evaluate(fr)) if cz else 0.0
                antes = (math.degrees(cx.evaluate(fr - 1)) if cx else 0.0,
                         math.degrees(cz.evaluate(fr - 1)) if cz else 0.0)
                vals.append((antes, (bx + dz, bz + dx)))
            planos.append((fr, vals))
        t += rng.uniform(*cfg["intervalo"])
    for fr, vals in planos:
        for o, (antes, depois) in zip(p.olhares, vals):
            rot(o, fr - 1, antes[0], 0, antes[1])
            rot(o, fr, depois[0], 0, depois[1])
    return [T.S(fr) for fr, _ in planos]


# ------------------------------------------------------------------ tudo junto
@acao("vida", "base", "Liga fala + piscadas + respiração + microsacadas de uma vez (chamar por último).", None,
      {"fala": True, "piscar": True, "respirar": True, "microsacadas": True, "semente": 1})
def vida(p, falar=True, piscar=True, respiracao=True, sacadas=True, semente=1, de=None, ate=None,
         fechar_boca=True):
    T = p.t
    out = {}
    if falar and T.palavras:
        out["visemas"] = len(fala(p, de=de, ate=ate))
    if fechar_boca:
        out["boca_silencio"] = boca_silencio(p)
    if sacadas:
        out["microsacadas"] = len(microsacadas(p, 0.0, T.fim, semente + 2))
    if piscar:
        out["piscadas"] = len(piscar_auto(p, 0.0, T.fim, semente))
    if respiracao:
        respirar(p, 0.0, T.fim)
    return out
