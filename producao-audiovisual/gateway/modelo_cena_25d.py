"""Modelo de cena do motor 2.5D (marco 122): roda como está, sem Claude.

2.5D = o ator desenhado em camadas recortadas (cada uma com a sua profundidade) DENTRO de um cenário 3D de verdade: o cômodo do acervo
(quarto, cozinha, escritório...) com luz, móveis e câmera em perspectiva com foco. O ator fica de pé no chão do cenário, fala (boca pela
energia do áudio), pisca, respira e gesticula; o produto aparece com ✓; a câmera corta no ritmo do preset e deriva um pouco em cada plano,
o que mostra a profundidade (o fundo desliza mais que o ator). Até 6 atores.

  blender -b --factory-startup --python cena.py -- --palavras <saida>/palavras.json --out <saida>/frames

pacote.json: {"elenco": {"atores": [{"quem": "obelisco", "pasta": "atores/obelisco", "altura_m": 1.75}]}, "roteiro": {"beats": [...]}, ...}
cenario.json: o preset de cenário 3D do acervo (producao-audiovisual/blender/acervo/cenarios/<nome>.json).
`pasta` (relativa a este arquivo) tem ator25d.json e camada-*.png.
"""
import copy
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

AQUI = Path(__file__).resolve().parent
RAIZ_REPO = next(p for p in AQUI.parents if (p / "producao-audiovisual").is_dir())
sys.path.insert(0, str(RAIZ_REPO / "producao-audiovisual/blender"))
sys.path.insert(0, str(RAIZ_REPO / "producao-audiovisual/presets"))

import presets as presets_animacao  # noqa: E402

from acervo import montar_cenario  # noqa: E402
from estudio import base, render, telemetria  # noqa: E402
from estudio.camera import Camera  # noqa: E402
from estudio.protagonista import Protagonista  # noqa: E402
from estudio.tempo import Tempo  # noqa: E402
from estudio2d import graficos as G  # noqa: E402
from estudio2d import papel as P  # noqa: E402
from estudio25d.ator import ALTURA_PADRAO_M, Ator25D, emissivo, material_3d  # noqa: E402

args = render.argumentos("episódio 2.5D",
                         lambda ap: (ap.add_argument("--palavras", required=True),
                                     ap.add_argument("--atraso", type=float, default=0.35),
                                     ap.add_argument("--cauda", type=float, default=0.9)))
base.limpar()
PACOTE = json.loads((AQUI / "pacote.json").read_text(encoding="utf-8"))
# O motor 25d_camadas ainda não está no schema de presets (só entra quando o gateway o produzir de ponta a ponta), então os padrões
# dele vivem aqui: mesmo ritmo e legenda do 2D papel, com zoom lento um pouco menor.
PADRAO_25D = {"camera": {"corte_s": 1.3, "zoom_lento": 0.04}, "graficos": {"lupa": True, "icones_certo_errado": True},
              "legendas": {"posicao": "topo", "palavras_por_bloco": 3, "caixa_palavra_chave": True}}
SPEC_PRESET = json.loads((AQUI / "preset.json").read_text(encoding="utf-8")) if (AQUI / "preset.json").exists() else {}
PRESET = presets_animacao.completo(presets_animacao._mesclar(copy.deepcopy(PADRAO_25D), SPEC_PRESET))
SPEC = json.loads((AQUI / "cenario.json").read_text(encoding="utf-8"))
FPS = (PACOTE.get("visual") or {}).get("fps", 24)
T = Tempo(args.palavras, atraso=args.atraso, cauda=args.cauda, fps=FPS)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, T.total
PALAVRAS = T.palavras
WAV = Path(args.palavras).resolve().parent / "narracao.wav"


def instante(palavra, padrao):
    try:
        return T.W(palavra)
    except (KeyError, IndexError):
        return padrao


# =================================================================== cenário 3D e atores
M = Protagonista.paleta(SPEC.get("figurino", "moletom"), SPEC.get("avental", False))
montar_cenario(SPEC, M)
if SPEC.get("luz"):
    from estudio import luzes
    luzes.PRESETS[SPEC["luz"]["preset"]](**SPEC["luz"].get("params", {}))

def estender_paredes(camadas=2):
    """As paredes do acervo têm 4 a 5 m; câmeras largas veem acima delas (o fim do cenário). Empilha cópias das peças que chegam ao
    topo (inclusive a faixa de cima da janela), uma sobre a outra, até duas alturas acima."""
    pecas = []
    for o in bpy.data.objects:
        if o.type == "MESH" and "parede" in o.name:
            zs = [(o.matrix_world @ Vector(c)).z for c in o.bound_box]
            pecas.append((o, min(zs), max(zs)))
    topo = max((z1 for _, _, z1 in pecas), default=0.0)
    for o, z0, z1 in pecas:
        if z1 < topo - 0.05:
            continue
        for k in range(1, camadas + 1):
            c = o.copy()
            c.data = o.data
            c.name = f"{o.name}_alto{k}"
            c.location.z += (z1 - z0) * k
            bpy.context.scene.collection.objects.link(c)
            c.visible_shadow = False


def obstaculos():
    """Caixas (x0, x1, y0, y1) dos móveis no chão (nem parede, piso, tapete nem coisa colada na parede)."""
    fora = ("parede", "piso", "ceu", "rodape", "tapete", "lua", "estrela", "cortina", "jm_", "janela", "quadro", "azul", "teto")
    ys = []
    caixas = []
    for o in bpy.data.objects:
        if o.type != "MESH" or any(f in o.name.lower() for f in fora):
            continue
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        x0, x1 = min(p.x for p in pts), max(p.x for p in pts)
        y0, y1 = min(p.y for p in pts), max(p.y for p in pts)
        z0, z1 = min(p.z for p in pts), max(p.z for p in pts)
        if z0 < 0.5 and z1 > 0.25 and (y1 - y0) > 0.15 and (x1 - x0) > 0.15:
            caixas.append((x0, x1, y0, y1))
    return caixas


def y_sem_movel(x, y, meia_largura):
    """Recua o ator (para o lado da câmera) até a figura, de braços abertos, não atravessar nenhum móvel."""
    for _ in range(6):
        batida = [c for c in OBST if c[0] < x + meia_largura and c[1] > x - meia_largura and c[2] < y + 0.3 and c[3] > y - 0.3]
        if not batida:
            break
        y = min(c[2] for c in batida) - 0.35
    return y


estender_paredes()
OBST = obstaculos()
marca = SPEC["marcas"]["protagonista"]
elenco = (PACOTE.get("elenco") or {}).get("atores") or []
if not elenco:
    raise SystemExit("pacote sem elenco.atores: o motor 2.5D precisa de pelo menos um ator")
if len(elenco) > 6:
    raise SystemExit("o motor 2.5D aceita até 6 atores por cena")
n_at = len(elenco)
passo_x = 0.0 if n_at == 1 else min(1.45, 4.2 / (n_at - 1))     # a figura é larga (~1,5 m com os braços): cada ator ganha o seu espaço
atores = []
for i, a in enumerate(elenco):
    x = marca["pos"][0] + (i - (n_at - 1) / 2) * passo_x
    y = marca["pos"][1] - (0.18 if i % 2 else 0.0)                 # os atores alternam de profundidade: não ficam numa fila reta
    y = y_sem_movel(x, y, 0.85 * a.get("altura_m", ALTURA_PADRAO_M) / ALTURA_PADRAO_M)
    atores.append(Ator25D(T, AQUI / a["pasta"], x, quem=a["quem"], altura_m=a.get("altura_m", ALTURA_PADRAO_M), nome=a["quem"],
                          y=y, material=material_3d))
heroi = atores[0]
rosto = heroi.centro_rosto()
escala = heroi.altura / ALTURA_PADRAO_M
Y0 = heroi.y_base
cam = Camera(T, lente=35, fstop=4.0)
beats = (PACOTE.get("roteiro") or {}).get("beats", [])
por_quem = {a.quem: a for a in atores}
i_produtos = [i for i, bt in enumerate(beats) if bt.get("mostra_produto")] or [max(0, len(beats) - 2)]
quem_mostra = (beats[i_produtos[0]].get("quem") if beats else None)
apresenta = por_quem.get(quem_mostra) or heroi             # quem segura o produto: o ator da fala em que ele aparece
lado_prod = -1 if atores.index(apresenta) < n_at / 2 and n_at > 1 else 1     # para o lado de fora do grupo: não cobre ninguém

# =================================================================== produto e gestos nos beats
produto_nome = ((PACOTE.get("produto") or {}).get("nome_generico") or "produto").split("—")[0].strip()
antes = set(bpy.data.objects)
produto = G.produto_cartao("produto", produto_nome, PRESET["visual"]["paleta"]["primaria"], PRESET["visual"]["paleta"]["destaque"],
                           largura=0.64 * escala, altura=0.8 * escala)
rosto_ap = apresenta.centro_rosto()
px, pz = rosto_ap[0] + lado_prod * 0.95 * escala, 0.9 * escala     # ao lado do corpo, abaixo da boca; fica em quadro até o fim
produto.location = (px, Y0 - 0.30, pz)                # um pouco à frente do ator
emissivo(set(bpy.data.objects) - antes)
P.chave(produto, "scale", 1, (0.0, 0.0, 0.0), interp="CONSTANT")
fim_fala = T.fim - args.cauda
n = max(1, len(beats))
mostras = []
ultimo_gesto = {a.quem: -10.0 for a in atores}
for i, beat in enumerate(beats):
    t = max(0.2, instante(beat.get("ancora", ""), fim_fala * i / n))
    if t > fim_fala - 0.3:
        break
    ator = por_quem.get(beat.get("quem")) or heroi
    if i in i_produtos:
        t0 = max(0.2, t - 0.2)
        apresenta.gesto(t0, "braco_frente" if lado_prod > 0 else "braco_tras", graus=38)     # o braço do lado do produto
        P.chave(produto, "scale", T.F(t0 + 0.1), (0.0, 0.0, 0.0), interp="CONSTANT")
        P.chave(produto, "scale", T.F(t0 + 0.3), (1.15, 1.15, 1.15))
        P.chave(produto, "scale", T.F(t0 + 0.42), (1.0, 1.0, 1.0))
        if PRESET["graficos"]["icones_certo_errado"]:
            antes = set(bpy.data.objects)
            ic = G.icone(T, t + 0.5, (px + lado_prod * 0.34 * escala, pz + 0.48 * escala), "certo", 1.4, camada=0.0)
            ic.location.y = Y0 - 0.32
            emissivo(set(bpy.data.objects) - antes)
        baixa = min(t + PRESET["produto"]["baixa_apos_s"] + 0.6, fim_fala)
        P.chave(produto, "scale", T.F(baixa), (1.0, 1.0, 1.0))
        P.chave(produto, "scale", T.F(baixa + 0.3), (1.0, 1.0, 1.0))      # fica grande e em quadro até o fim (regra do produto)
        mostras.append((t0, baixa + 0.2))
        ultimo_gesto[apresenta.quem] = baixa
    elif beat.get("quem") in por_quem and t - ultimo_gesto[ator.quem] > 2.2:
        ator.gesto(t, "braco_tras" if i % 2 else "braco_frente", graus=26)
        ultimo_gesto[ator.quem] = t
for a in atores:
    a.falar(PALAVRAS, args.atraso, WAV)
    a.piscar(de=1.4 + 0.5 * atores.index(a))
    a.idle()
rosto_marcas = [a.marcador_rosto() for a in atores]

# =================================================================== cortes (ritmo do preset)
corte = PRESET["camera"]["corte_s"]
inicios = sorted({round(w["inicio"] + args.atraso, 3) for w in PALAVRAS})


def perto_de_palavra(t):
    melhor = min(inicios, key=lambda x: abs(x - t), default=t)
    return melhor if abs(melhor - t) <= 0.35 else t


# Corte seco só onde o espectador espera: troca de quem fala, entrada do produto, ou um plano que já durou demais. Entre um corte e outro a
# câmera anda (dolly), sem voltar para onde estava: nada de repetir o mesmo plano nem fazer o fundo "voltar".
MIN_PLANO, MAX_PLANO = max(2.2, 1.7 * corte), 4.8
cortes = [0.0]
quem_antes = beats[0].get("quem") if beats else None
for i, bt in enumerate(beats):
    t = max(0.2, instante(bt.get("ancora", ""), fim_fala * i / n))
    if t > T.fim - 0.9:
        break
    if (bt.get("quem") != quem_antes or i in i_produtos) and t - cortes[-1] >= MIN_PLANO:
        cortes.append(perto_de_palavra(t))
    quem_antes = bt.get("quem")
for a, _ in mostras:
    if a - 0.05 - cortes[-1] >= 0.5:
        cortes.append(max(0.0, a - 0.05))
cortes = sorted(set(round(c, 3) for c in cortes))
extras = []
for k, c in enumerate(cortes):
    fim_k = cortes[k + 1] if k + 1 < len(cortes) else T.fim - args.cauda
    if fim_k - c > MAX_PLANO:                  # plano longo: um corte no meio, na palavra mais próxima
        extras.append(perto_de_palavra(c + (fim_k - c) / 2))
cortes = sorted(set(round(c, 3) for c in cortes + extras))
cortes = [c for k, c in enumerate(cortes) if k == 0 or c - cortes[k - 1] >= 1.2]

caixa_cab = heroi.caixa_mundo("cabeca")
h_cab = caixa_cab[3] - caixa_cab[1]            # altura da cabeça (com cabelo e acessório) em metros
LENTE = {"geral": 26, "medio": 35, "close": 50}


def enquadrar(fracao):
    """(altura visível em m, posição vertical do rosto no quadro) para a cabeça ocupar `fracao` da altura e ficar abaixo da faixa da
    legenda (no topo ela vai até 38% da altura): o topo da cabeça fica a pelo menos 42%."""
    return h_cab / fracao, min(0.7, 0.42 + fracao / 2 + 0.03)


ENQ = {"close": enquadrar(0.30), "medio": enquadrar(0.24), "geral": enquadrar(0.19)}
meio_x = sum(a.x for a in atores) / n_at
largura_atores = max(a.x for a in atores) - min(a.x for a in atores)


def pose_do_plano(tipo, centro_x, ator, lado, largura_min, fator=1.0):
    """(posição, alvo, foco, lente) de câmera horizontal que enquadra o rosto de `ator` com o centro em `centro_x`. `fator` < 1 aproxima
    (a lente é a do tipo: só a câmera anda, o fundo desliza mais que o ator)."""
    h, v = ENQ[tipo]
    h = max(h, largura_min * 16 / 9) * fator
    lente = LENTE[tipo]
    dist = h / (2 * math.tan(math.atan(18.0 / lente)))
    rz = ator.centro_rosto()[1]
    alvo = Vector((centro_x, ator.y_base, rz - (0.5 - v) * h))
    pos = Vector((alvo.x + lado * dist, ator.y_base - dist, alvo.z))
    return pos, alvo, (centro_x, ator.y_base, rz), lente


def plano(seg, fim, tipo, centro_x, ator, lado=0.0, largura_min=0.0, empurra=0.86, lado_fim=None):
    """Plano de `seg` a `fim` (s): corte seco para a pose inicial e, até o fim, a câmera caminha para a final (mais perto por `empurra`,
    ou mais longe se > 1; `lado_fim` desliza o ângulo). O movimento é contínuo e fica dentro do plano."""
    pos, alvo, foco, lente = pose_do_plano(tipo, centro_x, ator, lado, largura_min)
    cam.plano(seg, {"posicao": tuple(pos), "alvo": tuple(alvo), "foco": foco, "lente": lente})
    pos2, alvo2, foco2, _ = pose_do_plano(tipo, centro_x, ator, lado if lado_fim is None else lado_fim, largura_min, empurra)
    cam.pose(max(seg + 0.3, fim - 0.04), tuple(pos2), tuple(alvo2), foco2)


def falante(t):
    """Ator que fala em `t` (ou o último que falou; no começo, o primeiro)."""
    atual = None
    for w in PALAVRAS:
        if w["inicio"] + args.atraso <= t + 0.25:
            atual = por_quem.get(w.get("quem")) or atual
        else:
            break
    return atual or heroi


seq = ["medio", "close", "geral", "medio", "close", "geral"]
for k, c in enumerate(cortes):
    fim = cortes[k + 1] if k + 1 < len(cortes) else T.fim - args.cauda
    foco = falante(c + 0.3)
    fx = foco.centro_rosto()[0]
    lado = 0.10 * (1 if k % 2 else -1)
    lado_fim = -lado * 0.4                                  # desliza para o outro lado enquanto aproxima (paralaxe contínua)
    mostrado = bool(mostras) and c >= mostras[0][0] - 0.08
    # depois de mostrado, todo plano enquadra o ator em foco e o produto juntos (regra: produto em quadro até o fim)
    cx, larg = (fx + px) / 2, abs(fx - px) + 2.0 * escala
    if k == 0:
        plano(c, fim, "geral", meio_x, heroi, 0.0, largura_atores + 2.6 * escala, empurra=0.80, lado_fim=0.08)
    elif mostrado:
        plano(c, fim, "medio" if k % 2 else "close", cx, foco, lado, larg, empurra=0.92, lado_fim=lado_fim)
    else:
        tipo = seq[k % len(seq)]
        if tipo == "geral":
            plano(c, fim, "geral", meio_x, foco, lado, largura_atores + 2.6 * escala, empurra=1.0 if n_at == 1 else 0.9, lado_fim=lado_fim)
        else:
            plano(c, fim, tipo, fx, foco, lado, 1.5 * escala, empurra=0.88, lado_fim=lado_fim)

# =================================================================== render
sc.frame_set(1)
render.configurar(args, T.total, FPS)
if args.telemetria:
    malhas = lambda raiz: [o for o in P.objetos_de(raiz) if o.type == "MESH"]  # noqa: E731
    telemetria.exportar(args.telemetria, {"rosto": rosto_marcas, "produto": malhas(produto)}, T.total)
render.executar(args, T.total)
