"""Legendas ASS palavra a palavra (generaliza experimentos/animacao-01/v3/legendas.py).

- Blocos curtos de 1–2 linhas, quebrados automaticamente por número de caracteres
  e pontuação (ou blocos manuais, como na v3).
- Branco com contorno escuro e sombra discreta; a palavra falada fica amarela.
- Faixa inferior segura (base do bloco a 80% da altura por padrão).
- Palavras censuradas aparecem mascaradas (ex.: "c#r@lh%"), sincronizadas com o bipe.

Uso: python3 legendas.py palavras.json saida.ass [--atraso 0.35] [--fim 13.9] [--largura 720]
                         [--censura caralho,porra] [--blocos '[[2],[3,1]]'] [--max-car 15]
"""
import argparse
import json
from pathlib import Path

BRANCO, AMARELO = "&H00FFFFFF&", "&H0000E6FF&"   # BGR
SIMBOLOS = "#@%&$!"


def norm(p):
    return p.strip(".,!?…;:\"'()").lower()


def mascarar(palavra):
    """Mantém a 1ª letra e a pontuação; troca vogais por símbolos (grawlix)."""
    nucleo = palavra.rstrip(".,!?…;:")
    pont = palavra[len(nucleo):]
    out, k = [nucleo[0]], 0
    for c in nucleo[1:]:
        if c.lower() in "aeiouáéíóúâêôãõ":
            out.append(SIMBOLOS[k % len(SIMBOLOS)])
            k += 1
        else:
            out.append(c)
    return "".join(out) + pont


def _frases(palavras):
    """Divide em frases na pontuação (. ! ? … : e vírgula)."""
    frases, atual = [], []
    for w in palavras:
        atual.append(w["palavra"])
        if w["palavra"][-1] in ".!?…:,":
            frases.append(atual)
            atual = []
    if atual:
        frases.append(atual)
    return frases


def _linhas_equilibradas(ws, max_car):
    """Parte uma frase no menor nº de linhas (<= max_car) com comprimentos equilibrados."""
    def comp(a, b):
        return sum(len(w) for w in ws[a:b]) + (b - a - 1)
    n = len(ws)
    # menor número de linhas possível (guloso)
    k, atual = 1, len(ws[0])
    for w in ws[1:]:
        if atual + 1 + len(w) > max_car:
            k, atual = k + 1, len(w)
        else:
            atual += 1 + len(w)
    # DP: k linhas minimizando a maior linha; desempate evita linha de 1 palavra
    from functools import lru_cache

    @lru_cache(None)
    def melhor(i, linhas):
        if linhas == 1:
            c = comp(i, n)
            return (c, 1 if n - i == 1 and n > 1 else 0, (n - i,))
        opcoes = []
        for j in range(i + 1, n - linhas + 2):
            c = comp(i, j)
            mx, orf, resto = melhor(j, linhas - 1)
            opcoes.append((max(c, mx), orf + (1 if j - i == 1 else 0), (j - i,) + resto))
        return min(opcoes)
    return list(melhor(0, k)[2])


def blocos_auto(palavras, max_car=15, max_linhas=2):
    """Lista de blocos; cada bloco = lista de linhas; cada linha = nº de palavras.

    Frases (até a pontuação) nunca dividem bloco com a seguinte, exceto frases de
    uma palavra curta, que se juntam à próxima quando cabem numa linha."""
    frases = _frases(palavras)
    blocos = []
    for ws in frases:
        linhas = _linhas_equilibradas(ws, max_car)
        for i in range(0, len(linhas), max_linhas):
            blocos.append(linhas[i:i + max_linhas])
    return blocos


def _preparar(palavras, censura, blocos, max_car):
    P = [dict(w) for w in palavras]
    cens = {norm(c) for c in censura}
    for w in P:
        w["censurada"] = norm(w["palavra"]) in cens
        w["mostra"] = mascarar(w["palavra"]) if w["censurada"] else w["palavra"]
    B = blocos or blocos_auto([{"palavra": w["mostra"]} for w in P], max_car)
    assert sum(sum(b) for b in B) == len(P), "blocos não somam o total de palavras"
    return P, B


def _eventos(P, B, atraso, fim_video, graca):
    """Intervalos (ini, fim, linhas, ativa): cada bloco fica na tela até o próximo começar; dentro
    dele, a palavra `ativa` (índice em P, ou None) é a que está sendo falada."""
    k, grupos = 0, []
    for b in B:
        linhas, idx = [], []
        for n in b:
            linhas.append([(k + j, P[k + j]) for j in range(n)])
            idx += [k + j for j in range(n)]
            k += n
        grupos.append((linhas, idx))
    inicios = [P[idx[0]]["inicio"] + atraso for _, idx in grupos]
    eventos = []
    for nb, (linhas, idx) in enumerate(grupos):
        t_ini = inicios[nb]
        t_fim = inicios[nb + 1] if nb + 1 < len(grupos) else fim_video
        marcas = {t_ini, t_fim}
        for i in idx:
            for x in (P[i]["inicio"] + atraso, P[i]["fim"] + atraso + graca):
                if t_ini <= x <= t_fim:
                    marcas.add(x)
        marcas = sorted(marcas)
        for a, b in zip(marcas, marcas[1:]):
            if b - a < 0.005:
                continue
            meio = (a + b) / 2
            ativa = None
            for i in idx:
                if P[i]["inicio"] + atraso <= meio < P[i]["fim"] + atraso + graca:
                    ativa = i
            eventos.append((a, b, linhas, ativa))
    return eventos, grupos


def eventos_destaque(palavras, atraso, fim_video, censura=(), blocos=None, max_car=15, graca=0.12):
    """Os mesmos intervalos do ASS em forma neutra, para outros editores (ex.: FilmCraft):
    [{"ini", "fim", "texto": "linha 1\\nlinha 2", "destaque": [início, fim) em caracteres, ou None}]."""
    P, B = _preparar(palavras, censura, blocos, max_car)
    eventos, _ = _eventos(P, B, atraso, fim_video, graca)
    saida = []
    for a, b, linhas, ativa in eventos:
        texto, faixa = "", None
        for nl, linha in enumerate(linhas):
            if nl:
                texto += "\n"
            for j, (i, w) in enumerate(linha):
                if j:
                    texto += " "
                if i == ativa:
                    faixa = [len(texto), len(texto) + len(w["mostra"])]
                texto += w["mostra"]
        ev = {"ini": round(a, 4), "fim": round(b, 4), "texto": texto, "destaque": faixa}
        if saida and saida[-1]["texto"] == texto and saida[-1]["destaque"] == faixa and abs(saida[-1]["fim"] - a) < 1e-3:
            saida[-1]["fim"] = ev["fim"]
        else:
            saida.append(ev)
    return saida


def gerar(palavras, atraso, fim_video, largura=720, censura=(), blocos=None, max_car=15,
          fonte="Noto Sans Black", base_frac=0.80, graca=0.12):
    P, B = _preparar(palavras, censura, blocos, max_car)
    escala = largura / 720
    H = round(largura * 16 / 9)
    tam = round(68 * escala)
    margem_v = round(H * (1 - base_frac))

    def ts(t):
        t = max(0.0, t)
        h, r = divmod(t, 3600)
        m, s = divmod(r, 60)
        return f"{int(h)}:{int(m):02d}:{s:05.2f}"

    def texto(linhas, ativa):
        partes = []
        for linha in linhas:
            partes.append(" ".join(f"{{\\c{AMARELO if i == ativa else BRANCO}}}{w['mostra']}" for i, w in linha))
        return "\\N".join(partes)

    eventos, grupos = _eventos(P, B, atraso, fim_video, graca)
    compactos = []
    for a, b, linhas, ativa in eventos:
        ev = (a, b, texto(linhas, ativa))
        if compactos and compactos[-1][2] == ev[2] and abs(compactos[-1][1] - ev[0]) < 1e-3:
            compactos[-1] = (compactos[-1][0], ev[1], ev[2])
        else:
            compactos.append(ev)
    cab = f"""[Script Info]
Title: legendas palavra a palavra
ScriptType: v4.00+
PlayResX: {largura}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Fala,{fonte},{tam},&H00FFFFFF,&H00FFFFFF,&H00141414,&H96000000,0,0,0,0,100,100,1,0,1,{round(5 * escala)},{round(3 * escala)},2,{round(40 * escala)},{round(40 * escala)},{margem_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    linhas_ev = [f"Dialogue: 0,{ts(a)},{ts(b)},Fala,,0,0,0,,{t}" for a, b, t in compactos]
    info = {"eventos": len(compactos), "blocos": B, "fonte": fonte, "tamanho": tam, "base_frac": base_frac,
            "censuradas": [w["palavra"] for w in P if w["censurada"]],
            "texto_blocos": [" / ".join(" ".join(w["mostra"] for _, w in ln) for ln in linhas) for linhas, _ in grupos]}
    return cab + "\n".join(linhas_ev) + "\n", info


def srt(palavras, atraso, censura=(), blocos=None, max_car=15):
    """SRT simples por bloco (sem destaque por palavra) — usado pelo backend FilmCraft."""
    P = [dict(w) for w in palavras]
    cens = {norm(c) for c in censura}
    for w in P:
        w["mostra"] = mascarar(w["palavra"]) if norm(w["palavra"]) in cens else w["palavra"]
    B = blocos or blocos_auto([{"palavra": w["mostra"]} for w in P], max_car)

    def ts(t):
        ms = int(round(max(0, t) * 1000))
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    out, k = [], 0
    for n, b in enumerate(B, 1):
        linhas = []
        primeiro = P[k]
        for qtd in b:
            linhas.append(" ".join(w["mostra"] for w in P[k:k + qtd]))
            k += qtd
        ultimo = P[k - 1]
        out.append(f"{n}\n{ts(primeiro['inicio'] + atraso)} --> {ts(ultimo['fim'] + atraso + 0.12)}\n" + "\n".join(linhas) + "\n")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("palavras")
    ap.add_argument("saida")
    ap.add_argument("--atraso", type=float, default=0.35)
    ap.add_argument("--fim", type=float, default=None)
    ap.add_argument("--largura", type=int, default=720)
    ap.add_argument("--censura", default="")
    ap.add_argument("--blocos", default="")
    ap.add_argument("--max-car", type=int, default=15)
    a = ap.parse_args()
    dados = json.loads(Path(a.palavras).read_text())
    fim = a.fim or (a.atraso + dados["duracao"] + 0.75)
    ass, info = gerar(dados["palavras"], a.atraso, fim, a.largura, [c for c in a.censura.split(",") if c],
                      json.loads(a.blocos) if a.blocos else None, a.max_car)
    Path(a.saida).parent.mkdir(parents=True, exist_ok=True)
    Path(a.saida).write_text(ass, encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
