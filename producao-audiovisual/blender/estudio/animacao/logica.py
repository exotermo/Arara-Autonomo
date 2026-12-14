"""Lógica pura (sem bpy) da biblioteca de animação: visemas, agenda de piscadas e
planejamento da caminhada. Testada em testes/test_animacao.py."""
import math
import random
import unicodedata

from .. import estilo

# ------------------------------------------------------------------ fala: grafemas -> visemas
_VOGAIS = {"a": "A", "e": "E", "i": "I", "y": "I", "o": "O", "u": "U"}
_LABIAIS = {"m": "M", "b": "M", "p": "M", "f": "F", "v": "F"}


def _sem_acento(c):
    return unicodedata.normalize("NFD", c)[0]


def unidades(palavra):
    """Sequência de visemas de uma palavra em português (aproximação por grafemas).

    Regras: vogais -> A/E/I/O/U; m/b/p -> M; f/v -> F; 'qu'/'gu' antes de e/i não abre o U;
    'e'/'o' finais átonos soam I/U; nasal no fim ('m' depois de vogal) não fecha a boca;
    repetições seguidas viram uma só."""
    w = "".join(c for c in palavra.lower() if c.isalpha())
    out = []
    n = len(w)
    for i, c in enumerate(w):
        b = _sem_acento(c)
        acentuada = b != c
        if b == "u" and i > 0 and w[i - 1] in "qg" and i + 1 < n and _sem_acento(w[i + 1]) in "ei":
            continue
        if b in _VOGAIS:
            v = _VOGAIS[b]
            if i == n - 1 and not acentuada and n > 2:
                v = {"E": "I", "O": "U"}.get(v, v)
            elif i == n - 2 and w[-1] == "s" and not acentuada and n > 3:
                v = {"E": "I", "O": "U"}.get(v, v)
        elif b in _LABIAIS:
            if b == "m" and (i == n - 1 or (i + 1 < n and _sem_acento(w[i + 1]) not in _VOGAIS)) and i > 0:
                continue      # 'm' nasal (fim de sílaba): a boca não fecha
            v = _LABIAIS[b]
        else:
            continue
        if not out or out[-1] != v:
            out.append(v)
    return out


def visemas(palavras, atraso=0.0, fps=estilo.FPS, intensidade=1.0):
    """[(t, visema|None, peso)] ordenado; None = boca em repouso.

    palavras: [{"palavra", "inicio", "fim"}] (s, da narração); atraso: s até a fala no vídeo.
    Cada palavra divide sua duração entre os visemas (vogais pesam 1; M/F, 0,6). Pausas
    maiores que FALA['pausa_fecha'] fecham a boca. Chaves a menos de FALA['min_quadros']
    da anterior são descartadas (a boca não 'treme')."""
    cfg = estilo.FALA
    passo_min = cfg["min_quadros"] / fps
    out = []
    ultimo_fim = None
    for w in palavras:
        ini, fim = w["inicio"] + atraso, w["fim"] + atraso
        if ultimo_fim is not None and ini - ultimo_fim > cfg["pausa_fecha"]:
            out.append((ultimo_fim + 0.04, None, 0.0))
        us = unidades(w["palavra"]) or ["M"]
        pesos_t = [0.6 if u in "MF" else 1.0 for u in us]
        total = sum(pesos_t)
        t = ini
        for u, pt in zip(us, pesos_t):
            out.append((t, u, min(1.0, cfg["pesos"][u] * intensidade)))
            t += (fim - ini) * pt / total
        ultimo_fim = fim
    if ultimo_fim is not None:
        out.append((ultimo_fim + 0.04, None, 0.0))
    filtrado = []
    for item in sorted(out, key=lambda x: x[0]):
        if filtrado and item[0] - filtrado[-1][0] < passo_min:
            if item[1] is None:            # o repouso vence (fim de frase)
                filtrado[-1] = (filtrado[-1][0], None, 0.0)
            continue
        filtrado.append(item)
    return filtrado


# ------------------------------------------------------------------ piscadas
def agenda_piscadas(ini, fim, semente=1, bloqueios=(), intervalo=None):
    """Instantes de piscada entre ini e fim (s), pulando intervalos bloqueados [(a, b)].
    Determinístico pela semente."""
    a, b = intervalo or estilo.PISCADA["intervalo"]
    rng = random.Random(semente)
    t = ini + rng.uniform(0.3, a)
    out = []
    while t < fim - 0.15:
        if not any(x - 0.12 <= t <= y + 0.12 for x, y in bloqueios):
            out.append(round(t, 4))
        t += rng.uniform(a, b)
    return out


# ------------------------------------------------------------------ caminhada
def rumo_de(dx, dy):
    """Ângulo z (rad) que leva a frente do personagem (-Y local) para a direção (dx, dy)."""
    return math.atan2(dx, -dy)


def _comprimentos(caminho):
    acum = [0.0]
    for (x0, y0), (x1, y1) in zip(caminho, caminho[1:]):
        acum.append(acum[-1] + math.hypot(x1 - x0, y1 - y0))
    return acum


def ponto_em(caminho, acum, d):
    """Posição e direção (unitária) a uma distância d ao longo da polilinha."""
    d = max(0.0, min(d, acum[-1]))
    for i in range(len(caminho) - 1):
        if d <= acum[i + 1] or i == len(caminho) - 2:
            seg = acum[i + 1] - acum[i] or 1e-9
            u = (d - acum[i]) / seg
            (x0, y0), (x1, y1) = caminho[i], caminho[i + 1]
            return (x0 + (x1 - x0) * u, y0 + (y1 - y0) * u), ((x1 - x0) / seg, (y1 - y0) / seg)
    return caminho[-1], (0.0, -1.0)


def _suave(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def planejar_andar(caminho, t0, fps=estilo.FPS, passo=None, tempo_passo=None, altura_pe=None,
                   balanco=None, primeiro="d", largura=0.095, tornozelo=0.11):
    """Planeja a caminhada por uma polilinha [(x, y), ...] no chão (z = 0).

    Devolve {"quadros": {f: {...}}, "plantas": [...], "chegada": s, "rumo_final": rad}.
    Por quadro: raiz (x, y, z, rumo), pés no MUNDO (x, y, z) e fase do passo (0..1, lado que balança).
    Pé apoiado não se move (sem deslizar); o pé que balança sobe em arco até a próxima planta.
    O último passo 'fecha' os pés lado a lado."""
    cfg = estilo.ANDAR
    passo = passo or cfg["passo"]
    tempo_passo = tempo_passo or cfg["tempo_passo"]
    altura_pe = cfg["altura_pe"] if altura_pe is None else altura_pe
    balanco = cfg["balanco"] if balanco is None else balanco
    acum = _comprimentos(caminho)
    L = acum[-1]
    n = max(1, math.ceil(L / passo - 1e-9))
    s = L / n

    def pe_em(d, lado):
        (x, y), (dx, dy) = ponto_em(caminho, acum, d)
        sg = -1 if lado == "e" else 1      # lado "d" = +X local (como no Personagem)
        r = rumo_de(dx, dy)
        return (x + sg * largura * math.cos(r), y + sg * largura * math.sin(r), tornozelo)

    lados = [primeiro, "e" if primeiro == "d" else "d"]
    plantas = {"e": [(t0, pe_em(0.0, "e"))], "d": [(t0, pe_em(0.0, "d"))]}
    eventos = []    # (lado, t_sai, t_chega, destino)
    t = t0
    for k in range(n):
        lado = lados[k % 2]
        destino = pe_em((k + 1) * s, lado)
        eventos.append((lado, t, t + tempo_passo, destino))
        plantas[lado].append((t + tempo_passo, destino))
        t += tempo_passo
    # fechar: o outro pé vem para o lado
    lado = lados[n % 2]
    t_f = tempo_passo * cfg["fechar"]
    destino = pe_em(L, lado)
    eventos.append((lado, t, t + t_f, destino))
    plantas[lado].append((t + t_f, destino))
    chegada = t + t_f

    def pe_no_tempo(lado, tt):
        atual = plantas[lado][0][1]
        for (ld, a, b, dest) in eventos:
            if ld != lado:
                continue
            if tt >= b:
                atual = dest
            elif a <= tt < b:
                u = (tt - a) / (b - a)
                us = _suave(u)
                x = atual[0] + (dest[0] - atual[0]) * us
                y = atual[1] + (dest[1] - atual[1]) * us
                z = tornozelo + altura_pe * math.sin(math.pi * u)
                return (x, y, z), u
        return atual, None

    quadros = {}
    f0, f1 = 1 + round(t0 * fps), 1 + round(chegada * fps)
    for f in range(f0, f1 + 1):
        tt = (f - 1) / fps
        prog = min(1.0, max(0.0, (tt - t0) / (n * tempo_passo)))
        d = L * prog
        (x, y), (dx, dy) = ponto_em(caminho, acum, d)
        # rumo suavizado: média da direção um pouco à frente e atrás (curvas não giram de estalo)
        (_, _), (ax, ay) = ponto_em(caminho, acum, max(0.0, d - s * 0.5))
        (_, _), (bx, by) = ponto_em(caminho, acum, min(L, d + s * 0.5))
        r = rumo_de(ax + bx, ay + by)
        fase = ((tt - t0) / tempo_passo) % 1.0 if tt < t0 + n * tempo_passo else 0.0
        z = -balanco * (0.5 + 0.5 * math.cos(2 * math.pi * fase)) if 0 < prog < 1 else 0.0
        pes = {}
        balancando = None
        for lado in ("e", "d"):
            pos, u = pe_no_tempo(lado, tt)
            pes[lado] = pos
            if u is not None:
                balancando = (lado, u)
        quadros[f] = {"raiz": (x, y, z, r), "pes": pes, "balanca": balancando, "fase": fase}
    _, (dx, dy) = ponto_em(caminho, acum, L)
    return {"quadros": quadros, "plantas": plantas, "eventos": eventos, "chegada": chegada,
            "rumo_final": rumo_de(dx, dy), "passos": n + 1}


def para_local(raiz, ponto):
    """Mundo -> espaço da raiz (raiz = (x, y, z, rumo), só rotação em z)."""
    x, y, z, r = raiz
    dx, dy, dz = ponto[0] - x, ponto[1] - y, ponto[2] - z
    c, s = math.cos(-r), math.sin(-r)
    return (c * dx - s * dy, s * dx + c * dy, dz)


def trechos_de_fala(palavras, atraso, folga=0.15):
    """Intervalos (s, no vídeo) em que o personagem está falando, com folga e trechos próximos unidos."""
    trechos = []
    for w in palavras:
        if w.get("quem", "personagem") == "narrador":
            continue
        a, b = w["inicio"] + atraso - folga, w["fim"] + atraso + folga
        if trechos and a <= trechos[-1][1]:
            trechos[-1][1] = max(trechos[-1][1], b)
        else:
            trechos.append([a, b])
    return trechos


# ------------------------------------------------------------------ corpo como obstáculo da mão
# Elipsoides no espaço da raiz (medidas de personagem.py: quadril em z=0,74; moletom (0,205; 0,145; 0,29)
# centrado 0,25 acima; crânio (0,2; 0,185; 0,205) centrado 0,73 acima do quadril). A folga cobre a palma
# e os dedos (o alvo é o pulso; a mão se estende ~10 cm além dele). Frente do personagem = -Y.
CORPO = (
    ("tronco", (0.0, 0.0, 0.99), (0.205, 0.145, 0.29), 0.10),   # o alvo é o pulso: a mão e os dedos vão além
    ("cabeca", (0.0, 0.0, 1.47), (0.20, 0.185, 0.205), 0.07),
)
CRUZAR_MAX = 0.06     # m: quanto a mão pode passar da linha do meio perto do corpo (cotovelo não entra no peito)
PERTO_DO_CORPO = 0.30  # m à frente do peito: além disso, cruzar o braço não leva o cotovelo para dentro


def afastar_do_corpo(lado, x, y, z):
    """Leva o alvo da mão para fora do tronco e da cabeça (e limita cruzar o peito com o braço colado).

    Devolve (x, y, z, ajustado). Um ponto dentro de um elipsoide (com folga) vai para a superfície da frente
    (ou de trás, se já estava atrás do centro), mantendo x e z: a mão encosta, não atravessa."""
    s = 1 if lado == "d" else -1
    ajustado = False
    if -y < PERTO_DO_CORPO and x * s < -CRUZAR_MAX:
        x, ajustado = -CRUZAR_MAX * s, True
    for _nome, (cx, cy, cz), (a, b, c), folga in CORPO:
        a, b, c = a + folga, b + folga, c + folga
        u = ((x - cx) / a) ** 2 + ((z - cz) / c) ** 2
        if u >= 1.0:
            continue
        lim = b * math.sqrt(1.0 - u)
        if abs(y - cy) < lim:
            y = cy + (lim if y > cy else -lim)
            ajustado = True
    return x, y, z, ajustado


POLO_ABERTO = (0.7, 0.1, 0.15)   # espaço do quadril (x para fora): cotovelo aberto para o lado


def polo_para_mao(lado, x, y, z):
    """Polo do cotovelo para a mão na frente do peito e perto do meio do corpo (ou cruzando); None fora dessa zona.
    x, y, z no espaço da raiz; frente = -Y."""
    s = 1 if lado == "d" else -1
    if -y > 0.05 and x * s < 0.15 and 0.7 < z < 1.6:
        return (POLO_ABERTO[0] * s, POLO_ABERTO[1], POLO_ABERTO[2])
    return None

