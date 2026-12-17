"""Ações de beat que deslocam o corpo (marco 103). Sem bpy.

O roteiro descreve, em cada beat, o que o personagem faz (`acao`, ou `descricao` nos contratos antigos). Quando o texto
pede que o corpo se mova ("pedala pelo caminho", "atravessa o parque"), a cena precisa usar a ação da biblioteca que
move a raiz e as pernas, não uma pose parada. Este módulo:

  detectar(beats, acoes)  -> para cada beat, a ação da biblioteca que o texto pede (pelos `sinonimos` do catálogo) ou o
                             movimento que a biblioteca ainda não tem (FALTANTES): o gateway avisa o Claude.
  conferir(tel, beats, palavras, atraso, acoes, fps) -> CORPO_PARADO: no trecho de um beat que pede deslocamento, a raiz
                             quase não andou ou os pés não se mexeram (telemetria "pernas" da cena).
"""
import json
import re
import unicodedata
from pathlib import Path

CATALOGO = Path(__file__).resolve().parents[1] / "blender/acervo/catalogo.json"

# Movimentos que a biblioteca ainda não tem: o gateway avisa para animar raiz e pernas à mão (não pose parada).
FALTANTES = {
    "nadar": ("nada", "nadando", "nadar", "mergulha"),
    "skate": ("skate", "skatista", "de skate"),
    "patinete": ("patinete",),
    "patins": ("patins", "patinando", "patina"),
    "pular": ("pula", "pulando", "salta", "saltando", "pulinhos"),
    "dancar": ("danca", "dancando", "dancinha"),
    "dirigir": ("dirige", "dirigindo", "dirigir", "ao volante"),
    "subir_escada": ("sobe a escada", "subindo a escada", "desce a escada", "descendo a escada"),
}
NEGACOES = ("nao", "sem", "para de", "parou de", "deixa de", "deixou de", "nunca")
# Uma ação mais específica cobre a genérica no mesmo beat ("anda de bicicleta" é pedalar, não andar).
# Em cima da bicicleta, "levanta do selim" é pedalar em pé (em_pe) e "senta" é voltar ao selim: não levantar/sentar.
COBRE = {"pedalar": ("andar", "levantar", "sentar", "virar")}

DESLOCAMENTO_MIN = 0.5     # m que a raiz precisa percorrer no trecho de um beat que pede deslocamento
PES_MIN = 0.05             # m de amplitude de um pé (no espaço da raiz): pé que não sai do lugar = perna dura
TRECHO_MIN = 1.0           # s: trecho menor que isso não é conferido (beat curto demais para medir)


def norm(texto):
    t = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode().lower()
    return " " + re.sub(r"[^a-z0-9]+", " ", t).strip() + " "


def acoes_do_catalogo(caminho=CATALOGO):
    try:
        return json.loads(Path(caminho).read_text(encoding="utf-8")).get("acoes", [])
    except (OSError, ValueError):
        return []


def _acha(texto, termo):
    """Posição do termo como palavra(s) inteira(s) no texto normalizado, ignorando os negados; -1 se não há."""
    alvo = norm(termo)
    i = texto.find(alvo)
    while i >= 0:
        antes = texto[max(0, i - 14):i + 1]
        if not any(norm(n) in antes for n in NEGACOES):
            return i
        i = texto.find(alvo, i + 1)
    return -1


def texto_do_beat(beat):
    return beat.get("acao") or beat.get("descricao") or ""


def detectar(beats, acoes=None):
    """[{beat, ancora, acao, modulo, termo, desloca, partes} | {beat, ancora, falta, termo}] por beat que pede movimento."""
    acoes = acoes_do_catalogo() if acoes is None else acoes
    out = []
    for i, b in enumerate(beats):
        texto = norm(texto_do_beat(b))
        achadas = {}
        for a in acoes:
            for termo in a.get("sinonimos") or ():
                if _acha(texto, termo) >= 0:
                    achadas[a["nome"]] = (a, termo)
                    break
        for nome in list(achadas):
            for coberta in COBRE.get(nome, ()):
                achadas.pop(coberta, None)
        for nome, (a, termo) in achadas.items():
            out.append({"beat": i, "ancora": b.get("ancora", ""), "acao": nome, "modulo": a.get("modulo"),
                        "termo": termo, "desloca": bool(a.get("desloca")), "partes": a.get("partes") or []})
        for falta, termos in FALTANTES.items():
            termo = next((t for t in termos if _acha(texto, t) >= 0), None)
            if termo:
                out.append({"beat": i, "ancora": b.get("ancora", ""), "falta": falta, "termo": termo})
    return out


def orientacao(achados, beats):
    """Texto para o Claude (movimento.md): que ação usar em cada beat e o que falta na biblioteca."""
    if not achados:
        return ""
    linhas = ["# Movimento que o roteiro pede", "",
              "Estes beats pedem que o corpo se mova. Use a ação da biblioteca indicada (ela move a raiz e as pernas);",
              "pose parada nesses trechos reprova no teste com CORPO_PARADO.", ""]
    for a in achados:
        desc = texto_do_beat(beats[a["beat"]])[:160]
        rotulo = beats[a["beat"]].get("rotulo")
        if rotulo:
            a = {**a, "rotulo": rotulo}
        if a.get("falta"):
            linhas.append(f"- {a.get('rotulo') or 'beat ' + str(a['beat'] + 1)} (\"{a['ancora']}\": {desc}): pede {a['falta']}, que a biblioteca NÃO tem. "
                          "Anime à mão: chaves na raiz (p.raiz location/rotation) para o corpo sair do lugar e nos alvos "
                          "dos pés (p.perna) para as pernas acompanharem. Não resolva com uma pose parada.")
        else:
            linhas.append(f"- {a.get('rotulo') or 'beat ' + str(a['beat'] + 1)} (\"{a['ancora']}\": {desc}): use {a['modulo']}.{a['acao']} "
                          f"(move {', '.join(a['partes']) or 'o corpo'}; veja a seção acoes do catálogo).")
    if any(a.get("acao") == "pedalar" for a in achados):
        linhas += ["", "Bicicleta: `bici = V.Bicicleta(objs['<nome da bicicleta>'], p)` (from estudio.animacao import "
                   "veiculos as V) ajusta a escala ao protagonista e faz rodas e pedais girarem. `bici.pedalar(ini, fim, "
                   "caminho, fechado=True)` com `ciclismo.oval(centro, rx, ry)` dá a volta no parque; `em_pe=[(s0, s1)]` "
                   "pedala em pé; `bici.descer(seg)`/`bici.montar(seg)` para mostrar o produto de pé. Montado, só "
                   "reações de rosto/cabeça (as mãos ficam no guidão)."]
    return "\n".join(linhas) + "\n"


def _trechos_dos_beats(beats, palavras, atraso, fim_video):
    from verificar import tempos_beats
    ts = tempos_beats(beats, palavras, atraso)
    out = []
    for i, t in enumerate(ts):
        if t is None:
            out.append(None)
            continue
        prox = next((x for x in ts[i + 1:] if x is not None and x > t), fim_video)
        out.append((max(0.0, t - 0.2), prox))
    return out


def conferir(tel, beats, palavras, atraso, acoes=None, fps=24):
    """CORPO_PARADO. Devolve (problemas, detalhes) ou (None, {}) sem telemetria de pernas ou sem beat de deslocamento."""
    if not tel or not tel.get("pernas"):
        return None, {}
    pedem = [a for a in detectar(beats, acoes) if a.get("desloca")]
    if not pedem:
        return None, {}
    amostras = sorted(tel["pernas"], key=lambda a: a["quadro"])
    fim_video = (amostras[-1]["quadro"] - 1) / fps
    trechos = _trechos_dos_beats(beats, palavras, atraso, fim_video)
    problemas, det = [], {}
    for a in pedem:
        tr = trechos[a["beat"]]
        if tr is None or tr[1] - tr[0] < TRECHO_MIN:
            continue
        q0, q1 = tr[0] * fps + 1, tr[1] * fps + 1
        xs = [s for s in amostras if q0 <= s["quadro"] <= q1]
        if len(xs) < 2:
            continue
        andou = sum(((b["raiz"][0] - c["raiz"][0]) ** 2 + (b["raiz"][1] - c["raiz"][1]) ** 2) ** 0.5
                    for b, c in zip(xs, xs[1:]))
        pes = max(max(s["pes"][lado][k] for s in xs) - min(s["pes"][lado][k] for s in xs)
                  for lado in ("e", "d") for k in (1, 2))
        det[f"beat_{a['beat'] + 1}"] = {"acao": a["acao"], "andou_m": round(andou, 2), "pes_m": round(pes, 3),
                                        "de": round(tr[0], 2), "ate": round(tr[1], 2)}
        motivo = []
        if andou < DESLOCAMENTO_MIN:
            motivo.append(f"a raiz andou só {andou:.2f} m")
        if pes < PES_MIN:
            motivo.append(f"os pés quase não se mexeram ({pes * 100:.0f} cm)")
        if motivo:
            problemas.append(f"{tr[0]:.2f}s a {tr[1]:.2f}s (beat {a['beat'] + 1}, \"{a['ancora']}\": "
                             f"{texto_do_beat(beats[a['beat']])[:80]}): pede {a['acao']}, mas {' e '.join(motivo)}")
    return problemas, det
