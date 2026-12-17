"""Mídia do editor (marco 100): o que a timeline mostra como clipes além da EDL.

- blocos de legenda (juntando os quadros do destaque palavra a palavra de `legendas_eventos.json`);
- trechos de fala (palavras da narração, já no tempo do vídeo), usados para abaixar a música na prévia;
- picos da narração (forma de onda), 50 amostras por segundo, de 0 a 100.
Só leitura de arquivos que a esteira já gravou: nada de IA nem de render.
"""
import json
import wave
from array import array
from pathlib import Path

PICOS_POR_S = 50


def blocos_legenda(eventos):
    """Junta eventos seguidos com o mesmo texto (um por palavra destacada) num bloco só."""
    blocos = []
    for e in eventos:
        texto = str(e.get("texto", "")).replace("\n", " ").strip()
        if not texto:
            continue
        if blocos and blocos[-1]["texto"] == texto and e["ini"] - blocos[-1]["fim"] < 0.35:
            blocos[-1]["fim"] = round(float(e["fim"]), 3)
        else:
            blocos.append({"ini": round(float(e["ini"]), 3), "fim": round(float(e["fim"]), 3), "texto": texto[:200]})
    return blocos


def trechos_fala(palavras, atraso, folga=0.35):
    """Intervalos [ini, fim] em que alguém fala, unindo palavras separadas por menos de `folga` segundos."""
    out = []
    for p in palavras:
        a, b = round(float(p["inicio"]) + atraso, 3), round(float(p["fim"]) + atraso, 3)
        if out and a - out[-1][1] < folga:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def picos(wav, atraso, duracao_video, por_s=PICOS_POR_S):
    """Envelope da narração no tempo do vídeo (a narração começa `atraso` s depois do início)."""
    with wave.open(str(wav)) as w:
        taxa, canais, largura = w.getframerate(), w.getnchannels(), w.getsampwidth()
        if largura != 2:
            raise ValueError("narração precisa ser WAV de 16 bits")
        bruto = array("h")
        bruto.frombytes(w.readframes(w.getnframes()))
    amostras = bruto[::canais] if canais > 1 else bruto
    janela = max(1, int(taxa / por_s))
    n = int(duracao_video * por_s) + 1
    desloc = int(round(atraso * por_s))
    brutos = [0.0] * n
    for k in range(0, len(amostras) // janela):
        i = k + desloc
        if 0 <= i < n:
            seg = amostras[k * janela:(k + 1) * janela]
            brutos[i] = (sum(x * x for x in seg) / len(seg)) ** 0.5
    alto = max(brutos) or 1.0
    return [min(100, int(round(100 * (v / alto) ** 0.6))) for v in brutos]


def montar(saida, pacote):
    """Lê a pasta de saída de um pacote e devolve o corpo que a API recebe."""
    saida = Path(saida)
    atraso = float(pacote["visual"]["atraso"])
    dur = float(pacote.get("duracao_video") or 0)
    eventos = json.loads((saida / "legendas_eventos.json").read_text(encoding="utf-8"))
    pal = json.loads((saida / "palavras.json").read_text(encoding="utf-8"))
    if not dur:
        dur = max([e["fim"] for e in eventos] + [pal.get("duracao", 0) + atraso])
    return {"legendas": blocos_legenda(eventos), "fala": trechos_fala(pal["palavras"], atraso),
            "picos": {"por_s": PICOS_POR_S, "dados": picos(saida / "narracao.wav", atraso, dur)}, "atraso": atraso}
