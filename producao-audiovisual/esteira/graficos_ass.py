"""Gráficos de tela desenhados em ASS (vetor), queimados por cima do vídeo depois da legenda.

Servem aos motores 3D sem gráfico na cena (explicativo e quiz). O 2D desenha os próprios na cena. Ligados pelo
preset (`graficos`):
- etiqueta_tema: etiqueta colorida no topo com o tema do episódio (vídeo da herpes: "PELE COM PELE");
- passos_numerados: fileira de círculos numerados abaixo da etiqueta. O passo atual fica cheio, os já vistos
  escuros e os seguintes vazados;
- icones_certo_errado: ✗ na primeira fala (o problema) e ✓ quando o produto aparece;
- quiz: pergunta, opções A/B/C, anel de contagem regressiva e a resposta certa em verde (vídeo da geladeira).

Ficam num arquivo próprio (`graficos.ass`): a verificação da legenda mede só `legendas.ass`.
"""
import math
import random
import unicodedata

from legendas import _cor_ass

K = 0.5523


def _ts(t):
    t = max(0.0, t)
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _circulo(cx, cy, r):
    k = r * K
    return (f"m {cx + r:.1f} {cy:.1f} b {cx + r:.1f} {cy + k:.1f} {cx + k:.1f} {cy + r:.1f} {cx:.1f} {cy + r:.1f} "
            f"b {cx - k:.1f} {cy + r:.1f} {cx - r:.1f} {cy + k:.1f} {cx - r:.1f} {cy:.1f} "
            f"b {cx - r:.1f} {cy - k:.1f} {cx - k:.1f} {cy - r:.1f} {cx:.1f} {cy - r:.1f} "
            f"b {cx + k:.1f} {cy - r:.1f} {cx + r:.1f} {cy - k:.1f} {cx + r:.1f} {cy:.1f}")


def _ret(x0, y0, x1, y1, r=0.0):
    if r <= 0:
        return f"m {x0:.1f} {y0:.1f} l {x1:.1f} {y0:.1f} {x1:.1f} {y1:.1f} {x0:.1f} {y1:.1f}"
    k = r * (1 - K)
    return (f"m {x0 + r:.1f} {y0:.1f} l {x1 - r:.1f} {y0:.1f} b {x1 - k:.1f} {y0:.1f} {x1:.1f} {y0 + k:.1f} {x1:.1f} {y0 + r:.1f} "
            f"l {x1:.1f} {y1 - r:.1f} b {x1:.1f} {y1 - k:.1f} {x1 - k:.1f} {y1:.1f} {x1 - r:.1f} {y1:.1f} "
            f"l {x0 + r:.1f} {y1:.1f} b {x0 + k:.1f} {y1:.1f} {x0:.1f} {y1 - k:.1f} {x0:.1f} {y1 - r:.1f} "
            f"l {x0:.1f} {y0 + r:.1f} b {x0:.1f} {y0 + k:.1f} {x0 + k:.1f} {y0:.1f} {x0 + r:.1f} {y0:.1f}")


def _traco(pts, w):
    """Polilinha grossa como polígono (para ✓ e ✗): um retângulo por segmento."""
    partes = []
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        dx, dy = bx - ax, by - ay
        n = math.hypot(dx, dy) or 1
        ox, oy = -dy / n * w / 2, dx / n * w / 2
        ex, ey = dx / n * w / 2, dy / n * w / 2       # estende meia largura nas pontas (juntas cheias)
        partes.append(f"m {ax - ex + ox:.1f} {ay - ey + oy:.1f} l {bx + ex + ox:.1f} {by + ey + oy:.1f} "
                      f"{bx + ex - ox:.1f} {by + ey - oy:.1f} {ax - ex - ox:.1f} {ay - ey - oy:.1f}")
    return " ".join(partes)


def _anel(cx, cy, r, w, frac, n=48):
    """Arco do anel de contagem: frac de 1 (cheio) a 0, começando no topo, sentido horário."""
    frac = max(0.0, min(1.0, frac))
    if frac <= 0.001:
        return ""
    passos = max(2, int(n * frac))
    ext, inn = [], []
    for i in range(passos + 1):
        a = -math.pi / 2 + 2 * math.pi * frac * i / passos
        ext.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        inn.append((cx + math.cos(a) * (r - w), cy + math.sin(a) * (r - w)))
    pts = ext + inn[::-1]
    return f"m {pts[0][0]:.1f} {pts[0][1]:.1f} l " + " ".join(f"{x:.1f} {y:.1f}" for x, y in pts[1:])


def _desenho(cor, forma, camada=5, alpha="00", pos=(0, 0)):
    return (camada, f"{{\\an7\\pos({pos[0]},{pos[1]})\\bord0\\shad0\\1c{cor}\\1a&H{alpha}&\\p1}}{forma}{{\\p0}}")


def _texto(txt, x, y, tam, cor="&H00FFFFFF&", an=5, camada=6, bord=0, cor_bord="&H00141414&"):
    return (camada, f"{{\\an{an}\\pos({x:.0f},{y:.0f})\\fs{tam}\\bord{bord}\\3c{cor_bord}\\shad0\\1c{cor}}}{txt}")


def _norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


def _tempo_beat(beat, palavras, atraso, padrao):
    alvo = _norm(beat.get("ancora", "")).split()
    if alvo:
        for i, w in enumerate(palavras):
            if _norm(w["palavra"]).strip(".,!?;:") == alvo[0].strip(".,!?;:"):
                return w["inicio"] + atraso
    return padrao


def _curto(t, n):
    """Até n caracteres sem cortar palavra no meio, sem pontuação solta no fim."""
    ws, out = t.split(), ""
    for w in ws:
        if len(out) + len(w) + (1 if out else 0) > n:
            break
        out = f"{out} {w}" if out else w
    return (out or t[:n]).rstrip(".,;:—-– ")


def tema(pacote):
    """Texto da etiqueta: roteiro.tema, senão o nome genérico do produto (curto)."""
    r = pacote.get("roteiro") or {}
    t = r.get("tema") or ((pacote.get("produto") or {}).get("nome_generico") or "").split("—")[0]
    return _curto(" ".join(t.split()[:4]).upper(), 26)


def quiz_do_pacote(pacote, semente=7):
    """roteiro.quiz {pergunta, opcoes[3], correta} ou um quiz montado do produto (a certa é o produto)."""
    r = pacote.get("roteiro") or {}
    q = r.get("quiz")
    if q and len(q.get("opcoes", [])) >= 2 and 0 <= q.get("correta", -1) < len(q["opcoes"]):
        return {"pergunta": q["pergunta"], "opcoes": q["opcoes"][:3], "correta": q["correta"]}
    nome = ((pacote.get("produto") or {}).get("nome_generico") or "O produto").split("—")[0].strip()
    nome = " ".join(nome.split()[:4])
    problema = (r.get("problema") or "").strip().rstrip(".?")
    pergunta = f"O que resolve {problema[:40].lower()}?" if problema else "Qual destes resolve de vez?"
    opcoes = [nome, "Gambiarra com fita", "Fingir que não viu"]
    rnd = random.Random(semente)
    ordem = list(range(3))
    rnd.shuffle(ordem)
    return {"pergunta": pergunta, "opcoes": [opcoes[i] for i in ordem], "correta": ordem.index(0)}


def gerar(preset, pacote, palavras, atraso, fim_video, largura=720, altura=1280, fonte="Noto Sans Black"):
    """Texto ASS dos gráficos ligados no preset, ou None se nenhum estiver ligado."""
    g = preset.get("graficos") or {}
    quiz = (g.get("quiz") or {}).get("ativo")
    if not (g.get("etiqueta_tema") or g.get("passos_numerados") or g.get("icones_certo_errado") or quiz):
        return None
    W, H = largura, altura
    s = W / 720
    pal = (preset.get("visual") or {}).get("paleta") or {}
    cor_tema = _cor_ass(pal.get("primaria") or "#f26b1d")
    escuro, branco, verde, vermelho = "&H002B1F1C&", "&H00FFFFFF&", "&H006BB23B&", "&H004848E0&"
    beats = (pacote.get("roteiro") or {}).get("beats", [])
    fim_fala = fim_video - 0.4
    tb = [_tempo_beat(b, palavras, atraso, fim_fala * i / max(1, len(beats))) for i, b in enumerate(beats)]
    i_prod = [i for i, b in enumerate(beats) if b.get("mostra_produto")] or ([max(0, len(beats) - 2)] if beats else [])
    ev = []

    def add(t0, t1, item):
        if t1 - t0 > 0.05:
            ev.append((t0, t1, *item))

    y_topo = round(70 * s)
    if g.get("etiqueta_tema") and tema(pacote) and not quiz:
        txt = tema(pacote)
        tam = round(34 * s)
        larg = min(W - 60 * s, len(txt) * tam * 0.66 + 48 * s)
        x0, x1 = (W - larg) / 2, (W + larg) / 2
        add(0.2, fim_video, _desenho(cor_tema, _ret(x0, y_topo, x1, y_topo + 58 * s, 10 * s), 4))
        add(0.2, fim_video, _texto(txt, W / 2, y_topo + 29 * s, tam, branco, camada=5, ))
    if g.get("passos_numerados") and len(beats) >= 3 and not quiz:
        passos = list(range(1, len(beats) - 1))[:5]     # o fecho e a abertura não contam
        n = len(passos)
        r = 26 * s
        gap = 78 * s
        y = y_topo + 120 * s
        x_ini = W / 2 - gap * (n - 1) / 2
        for k_, i in enumerate(passos):
            x = x_ini + gap * k_
            ini = tb[i]
            fim = tb[i + 1] if i + 1 < len(tb) else fim_video
            if k_ < n - 1:                               # seta entre os círculos
                add(tb[1], fim_video, _desenho(escuro, _traco([(x + r + 6 * s, y), (x + gap - r - 6 * s, y)], 5 * s), 3))
            # antes do passo: vazado; no passo: cheio na cor do tema; depois: escuro
            add(tb[1], ini, _desenho(branco, _circulo(x, y, r), 3))
            add(tb[1], ini, _desenho(escuro, _circulo(x, y, r - 5 * s), 4, "40"))
            add(ini, fim, _desenho(branco, _circulo(x, y, r + 5 * s), 3))
            add(ini, fim, _desenho(cor_tema, _circulo(x, y, r), 4))
            add(fim, fim_video, _desenho(escuro, _circulo(x, y, r), 4))
            add(tb[1], fim_video, _texto(str(k_ + 1), x, y, round(28 * s), branco, camada=6))
    if g.get("icones_certo_errado") and beats and not quiz:
        def icone(t, certo):
            cx, cy, r = W - 90 * s, round(330 * s), 52 * s
            cor = verde if certo else vermelho
            marca = ([(cx - r * 0.45, cy + 0.02 * r), (cx - r * 0.1, cy + r * 0.38), (cx + r * 0.5, cy - r * 0.4)] if certo
                     else None)
            add(t, t + 1.5, _desenho(branco, _circulo(cx, cy, r + 6 * s), 7))
            add(t, t + 1.5, _desenho(cor, _circulo(cx, cy, r), 8))
            if marca:
                add(t, t + 1.5, _desenho(branco, _traco(marca, r * 0.24), 9))
            else:
                d = r * 0.42
                add(t, t + 1.5, _desenho(branco, _traco([(cx - d, cy - d), (cx + d, cy + d)], r * 0.24) + " "
                                         + _traco([(cx - d, cy + d), (cx + d, cy - d)], r * 0.24), 9))
        icone(tb[0] + 0.3, False)
        for i in i_prod[:1]:
            icone(tb[i] + 0.4, True)
    if quiz:
        q = quiz_do_pacote(pacote)
        ini = (tb[1] if len(tb) > 1 else 1.0) - 0.2
        revela = tb[i_prod[0]] if i_prod else fim_fala - 1.5
        contagem = min(float((g.get("quiz") or {}).get("contagem_s", 5)), max(1.0, revela - ini - 0.8))
        c0 = revela - contagem
        fim_quiz = min(fim_video, revela + 2.6)
        # pergunta
        add(ini, fim_quiz, _desenho("&H00FFFFFF&", _ret(26 * s, 60 * s, W - 26 * s, 170 * s, 14 * s), 3))
        add(ini, fim_quiz, _desenho(escuro, _ret(32 * s, 66 * s, W - 32 * s, 164 * s, 11 * s), 4))
        add(ini, fim_quiz, _texto(q["pergunta"].upper()[:60], W / 2, 115 * s, round(30 * s), branco, camada=5))
        letras = "ABC"
        for k_, op in enumerate(q["opcoes"]):
            y0 = (190 + 74 * k_) * s
            x0, x1 = 26 * s, 470 * s
            t_ap = ini + 0.35 + 0.25 * k_
            certa = k_ == q["correta"]
            add(t_ap, revela if certa else fim_quiz, _desenho(escuro, _ret(x0, y0, x1, y0 + 62 * s, 10 * s), 4, "18"))
            if certa:
                add(revela, fim_quiz, _desenho(verde, _ret(x0, y0, x1, y0 + 62 * s, 10 * s), 4))
                add(revela, fim_quiz, _desenho(branco, _traco([(x1 - 52 * s, y0 + 32 * s), (x1 - 40 * s, y0 + 46 * s),
                                                                (x1 - 18 * s, y0 + 16 * s)], 7 * s), 6))
            add(t_ap, fim_quiz, _desenho(cor_tema if not certa else "&H00F28C28&", _circulo(x0 + 34 * s, y0 + 31 * s, 21 * s), 5))
            add(t_ap, fim_quiz, _texto(letras[k_], x0 + 34 * s, y0 + 31 * s, round(24 * s), branco, camada=6))
            add(t_ap, fim_quiz, _texto(_curto(op.upper(), 24), x0 + 68 * s, y0 + 31 * s, round(24 * s), branco, an=4,
                                       camada=6))
        # anel de contagem (um evento por fração de segundo)
        cx, cy, r = W - 110 * s, 290 * s, 62 * s
        add(c0, revela, _desenho(escuro, _circulo(cx, cy, r + 6 * s), 3, "30"))
        passo = 0.1
        t = c0
        while t < revela - 1e-6:
            frac = (revela - t) / contagem
            add(t, min(t + passo, revela), _desenho("&H00F28C28&" if frac > 0.34 else vermelho, _anel(cx, cy, r, 14 * s, frac), 5))
            t += passo
        for k_ in range(int(math.ceil(contagem))):
            t0 = c0 + k_
            add(max(c0, t0), min(revela, t0 + 1), _texto(str(int(math.ceil(contagem)) - k_), cx, cy, round(50 * s), branco, camada=6))
    if not ev:
        return None
    cab = f"""[Script Info]
Title: graficos de tela
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Grafico,{fonte},40,&H00FFFFFF,&H00FFFFFF,&H00141414,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev.sort(key=lambda e: (e[0], e[2]))
    return cab + "\n".join(f"Dialogue: {c},{_ts(a)},{_ts(b)},Grafico,,0,0,0,,{txt}" for a, b, c, txt in ev) + "\n"
