"""Legendas ASS palavra a palavra (generaliza experimentos/animacao-01/v3/legendas.py).

- Blocos curtos de 1–2 linhas, quebrados automaticamente por número de caracteres
  e pontuação (ou blocos manuais, como na v3).
- Branco com contorno escuro e sombra discreta; a palavra falada fica amarela.
- Faixa inferior segura (base do bloco a 80% da altura por padrão).
- Palavras censuradas aparecem mascaradas (ex.: "c#r@lh%"), sincronizadas com o bipe.
- Duas vozes (contrato 0.3): palavras com "quem" = "personagem" usam o estilo Personagem (caixa amarela,
  texto escuro, palavra falada em vermelho), na mesma faixa segura; um bloco nunca mistura narrador e personagem.
- Rótulo de quem fala em cima de cada bloco: "NARRADOR" numa etiqueta grafite, e o nome do personagem numa
  etiqueta vermelha levemente inclinada (adesivo), ambos em letras pequenas e espaçadas.

Uso: python3 legendas.py palavras.json saida.ass [--atraso 0.35] [--fim 13.9] [--largura 720]
                         [--censura caralho,porra] [--blocos '[[2],[3,1]]'] [--max-car 15]
"""
import argparse
import json
from pathlib import Path

BRANCO, AMARELO = "&H00FFFFFF&", "&H0000E6FF&"   # BGR
ESCURO, VERMELHO = "&H00141414&", "&H001E1EDC&"   # estilo Personagem
ALTURA_LINHA = 1.18                               # altura de uma linha / tamanho da fonte (Noto Sans Black, medido)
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
    """Divide em frases na pontuação (. ! ? … : e vírgula) e na troca de quem fala."""
    frases, atual = [], []
    for k, w in enumerate(palavras):
        atual.append(w["palavra"])
        troca = k + 1 < len(palavras) and palavras[k + 1].get("quem") != w.get("quem")
        if w["palavra"][-1] in ".!?…:," or troca:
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


PALAVRAS_FRACAS = {"a", "o", "as", "os", "um", "uma", "de", "da", "do", "das", "dos", "e", "é", "em", "no", "na", "nos",
                   "nas", "que", "se", "pra", "para", "por", "com", "sem", "mas", "ou", "eu", "ele", "ela", "você",
                   "isso", "esse", "essa", "aqui", "lá", "não", "sim", "tá", "já", "até", "mais", "muito", "meu",
                   "minha", "seu", "sua", "quando", "como", "porque", "então", "ao", "à", "num", "numa"}


def blocos_por_palavras(palavras, n=3, max_car=20):
    """Estilo 2D papel: blocos de até n palavras numa linha só (duas se passar de max_car), sem atravessar frases."""
    blocos = []
    for ws in _frases(palavras):
        partes = -(-len(ws) // n)                      # blocos equilibrados: 10 palavras em 3 = 3, 3, 2, 2
        tamanhos = [len(ws) // partes + (1 if k < len(ws) % partes else 0) for k in range(partes)]
        i = 0
        for t in tamanhos:
            pedaco = ws[i:i + t]
            i += t
            if len(" ".join(pedaco)) > max_car and len(pedaco) > 1:
                corte = (len(pedaco) + 1) // 2
                blocos.append([corte, len(pedaco) - corte])
            else:
                blocos.append([len(pedaco)])
    return blocos


def palavras_chave(palavras, blocos):
    """Índices (em palavras) da palavra-chave de cada frase: número, senão a palavra forte mais longa (>= 5 letras).
    Ela ganha caixa no estilo 2D papel ("3 VEZES", "PIOLHO"); frases sem palavra forte ficam sem caixa."""
    chave, k = set(), 0
    for ws in _frases(palavras):
        idx = list(range(k, k + len(ws)))
        k += len(ws)
        nums = [i for i in idx if any(c.isdigit() for c in palavras[i]["palavra"])]
        fortes = [i for i in idx if norm(palavras[i]["palavra"]) not in PALAVRAS_FRACAS and len(norm(palavras[i]["palavra"])) >= 5]
        if nums:
            chave.add(nums[0])
        elif fortes:
            chave.add(max(fortes, key=lambda i: len(norm(palavras[i]["palavra"]))))
    return chave


def _cor_ass(hexa):
    h = hexa.lstrip("#").upper()
    return f"&H00{h[4:6]}{h[2:4]}{h[0:2]}&"


def _preparar(palavras, censura, blocos, max_car):
    P = [dict(w) for w in palavras]
    cens = {norm(c) for c in censura}
    for w in P:
        w["censurada"] = norm(w["palavra"]) in cens
        w["mostra"] = mascarar(w["palavra"]) if w["censurada"] else w["palavra"]
    B = blocos or blocos_auto([{"palavra": w["mostra"], "quem": w.get("quem")} for w in P], max_car)
    assert sum(sum(b) for b in B) == len(P), "blocos não somam o total de palavras"
    return P, B


def _quem(linhas):
    return linhas[0][0][1].get("quem") or "narrador"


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
        ev = {"ini": round(a, 4), "fim": round(b, 4), "texto": texto, "destaque": faixa, "quem": _quem(linhas)}
        if saida and saida[-1]["texto"] == texto and saida[-1]["destaque"] == faixa and abs(saida[-1]["fim"] - a) < 1e-3:
            saida[-1]["fim"] = ev["fim"]
        else:
            saida.append(ev)
    return saida


def gerar(palavras, atraso, fim_video, largura=720, censura=(), blocos=None, max_car=15,
          fonte="Noto Sans Black", base_frac=0.80, graca=0.12, rotulos=None, estilo=None):
    """rotulos: {"narrador": "NARRADOR", "personagem": "NOME"}; None = sem rótulo (pacotes antigos).
    estilo: legendas do preset v2 ({palavras_por_bloco, cor_destaque, caixa_palavra_chave, maiusculas}); None = o de
    sempre. Com estilo, a fonte fica menor (blocos de poucas palavras numa linha) e a palavra-chave de cada frase
    ganha caixa (contorno grosso na cor de destaque, texto escuro), como no vídeo de referência do 2D papel."""
    P, B = _preparar(palavras, censura, blocos, max_car)
    escala = largura / 720
    H = round(largura * 16 / 9)
    tam = round((50 if estilo else 68) * escala)
    destaque_cor = _cor_ass(estilo["cor_destaque"]) if estilo and estilo.get("cor_destaque") else AMARELO
    chaves = palavras_chave(P, B) if estilo and estilo.get("caixa_palavra_chave") else set()
    if estilo and estilo.get("maiusculas", True):
        for w in P:
            w["mostra"] = w["mostra"].upper()
    margem_v = round(H * (1 - base_frac))

    def ts(t):
        t = max(0.0, t)
        h, r = divmod(t, 3600)
        m, s = divmod(r, 60)
        return f"{int(h)}:{int(m):02d}:{s:05.2f}"

    def texto(linhas, ativa):
        normal, destaque = (ESCURO, VERMELHO) if _quem(linhas) == "personagem" else (BRANCO, destaque_cor)
        partes = []
        for linha in linhas:
            ws = []
            for i, w in linha:
                if i in chaves:      # caixa: contorno grosso na cor de destaque e texto escuro (sem sombra)
                    # \r volta ao estilo da linha: na fala do personagem (caixa opaca) um contorno escuro fixo
                    # pintaria a caixa do resto da frase de preto, com o texto escuro sumindo dentro dela
                    ws.append(f"{{\\c{ESCURO}\\3c{destaque_cor}\\bord{round(9 * escala)}\\shad0}}{w['mostra']}{{\\r}}")
                else:
                    ws.append(f"{{\\c{destaque if i == ativa else normal}}}{w['mostra']}")
            partes.append(" ".join(ws))
        return "\\N".join(partes)

    eventos, grupos = _eventos(P, B, atraso, fim_video, graca)
    tam_rot = round(tam * 0.46)
    rot_ev = []
    if rotulos:
        for nb, (linhas, idx) in enumerate(grupos):
            quem = _quem(linhas)
            nome = (rotulos.get(quem) or "").strip().upper()
            if not nome:
                continue
            ini = P[idx[0]]["inicio"] + atraso
            fim = P[grupos[nb + 1][1][0]]["inicio"] + atraso if nb + 1 < len(grupos) else fim_video
            alt = tam * (0.9 if quem == "personagem" else 1.0) * ALTURA_LINHA
            folga = (14 if quem == "personagem" else 4) * escala + 10 * escala
            mv = round(margem_v + len(linhas) * alt + folga)
            estilo = "RotuloPersonagem" if quem == "personagem" else "RotuloNarrador"
            efeito = "{\\frz3}" if quem == "personagem" else ""
            rot_ev.append((ini, fim, estilo, mv, efeito + nome))
    compactos = []
    for a, b, linhas, ativa in eventos:
        ev = (a, b, texto(linhas, ativa), "Personagem" if _quem(linhas) == "personagem" else "Fala")
        if compactos and compactos[-1][2] == ev[2] and abs(compactos[-1][1] - ev[0]) < 1e-3:
            compactos[-1] = (compactos[-1][0], ev[1], ev[2], ev[3])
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
Style: Personagem,{fonte},{round(tam * 0.9)},&H00141414,&H00141414,&H0000D7FF,&H64000000,0,0,0,0,100,100,1,0,3,{round(9 * escala)},{round(2 * escala)},2,{round(48 * escala)},{round(48 * escala)},{margem_v},1
Style: RotuloNarrador,{fonte},{tam_rot},&H00FFFFFF,&H00FFFFFF,&H30302A26,&H64000000,0,0,0,0,100,100,{round(3 * escala)},0,3,{round(7 * escala)},0,2,{round(40 * escala)},{round(40 * escala)},{margem_v},1
Style: RotuloPersonagem,{fonte},{tam_rot},&H00FFFFFF,&H00FFFFFF,&H001E1EDC,&H64000000,0,0,0,0,100,100,{round(3 * escala)},0,3,{round(7 * escala)},{round(2 * escala)},2,{round(40 * escala)},{round(40 * escala)},{margem_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    linhas_ev = [f"Dialogue: 0,{ts(a)},{ts(b)},{estilo},,0,0,0,,{t}" for a, b, t, estilo in compactos]
    linhas_ev += [f"Dialogue: 1,{ts(a)},{ts(b)},{estilo},,0,0,{mv},,{t}" for a, b, estilo, mv, t in rot_ev]
    info = {"eventos": len(compactos), "blocos": B,
            "personagem": sum(1 for c in compactos if c[3] == "Personagem"), "rotulos": len(rot_ev), "fonte": fonte, "tamanho": tam, "base_frac": base_frac,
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
