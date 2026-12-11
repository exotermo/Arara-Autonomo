"""Trilha final: narração + bipes de censura + efeitos sintetizados + "estouro" proposital + loudness.

Tudo é gerado aqui (numpy) ou pelo FFmpeg — nenhum arquivo de som de terceiros.

- Bipe: senoide de 1 kHz exatamente sobre o intervalo de cada palavra censurada;
  a voz é zerada nesse trecho (com rampas de 5 ms para não estalar).
- Estouro: nos trechos pedidos, a mistura passa por ganho alto + saturação tanh +
  redução de bits ("microfone estourado"). É um efeito controlado: depois vem a
  normalização de loudness (EBU R128, duas passadas) com pico verdadeiro limitado,
  então o arquivo final não satura de verdade.
- Efeitos: "impacto" (pancada grave), "ploc" (plugue saltando), "bonk" (celular na
  cara), "whoosh" (queda), "boing" — todos sintetizados.

Uso: python3 audio.py palavras.json saida.wav --duracao 13.9 [--atraso 0.35]
         [--censura caralho] [--efeitos '[{"tipo":"impacto","palavra":"chão","borda":"fim"}]']
         [--estouro '[{"de":"cai","ate":"chão","folga":0.3}]'] [--lufs -16] [--ganho-voz 0]
"""
import argparse
import json
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

SR = 48000


def norm(p):
    return p.strip(".,!?…;:\"'()").lower()


def instante(palavras, atraso, palavra, n=0, borda="inicio", desloc=0.0):
    achadas = [p for p in palavras if norm(p["palavra"]) == norm(palavra)]
    if not achadas:
        raise KeyError(f"palavra '{palavra}' não está na narração")
    return achadas[n][borda] + atraso + desloc


def ler_voz(wav):
    """Narração reamostrada para 48 kHz mono via FFmpeg."""
    bruto = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                           check=True, capture_output=True).stdout
    return np.frombuffer(bruto, dtype=np.float32).copy()


def rampa(n, sobe=True):
    r = np.linspace(0, 1, n, dtype=np.float32)
    return r if sobe else r[::-1]


def envelope_janela(total, ini, fim, borda=0.005):
    """1 dentro de [ini, fim], 0 fora, com rampas curtas."""
    e = np.zeros(total, np.float32)
    a, b = int(ini * SR), int(fim * SR)
    a, b = max(0, a), min(total, b)
    if b <= a:
        return e
    e[a:b] = 1
    k = min(int(borda * SR), (b - a) // 2)
    if k > 0:
        e[a:a + k] = rampa(k)
        e[b - k:b] = rampa(k, False)
    return e


def sfx(tipo, dur=None, semente=0):
    rng = np.random.default_rng(semente)
    if tipo == "impacto":
        d = dur or 0.45
        t = np.arange(int(d * SR)) / SR
        corpo = np.sin(2 * np.pi * (55 + 90 * np.exp(-t * 25)) * t) * np.exp(-t * 9)
        ruido = rng.standard_normal(len(t)) * np.exp(-t * 35)
        k = 60
        ruido = np.convolve(ruido, np.ones(k) / k, mode="same")      # passa-baixa simples
        return (0.9 * corpo + 2.5 * ruido).astype(np.float32)
    if tipo == "ploc":
        d = dur or 0.09
        t = np.arange(int(d * SR)) / SR
        return (np.sin(2 * np.pi * (1500 - 9000 * t) * t) * np.exp(-t * 45) * 0.8).astype(np.float32)
    if tipo == "bonk":
        d = dur or 0.35
        t = np.arange(int(d * SR)) / SR
        tom = np.sin(2 * np.pi * (420 - 500 * t) * t) + 0.5 * np.sin(2 * np.pi * (1130 - 900 * t) * t)
        return (tom * np.exp(-t * 14) * 0.7).astype(np.float32)
    if tipo == "boing":
        d = dur or 0.6
        t = np.arange(int(d * SR)) / SR
        f = 180 + 90 * np.sin(2 * np.pi * 9 * t) * np.exp(-t * 3)
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4) * 0.6).astype(np.float32)
    if tipo == "whoosh":
        d = dur or 0.5
        n = int(d * SR)
        t = np.arange(n) / SR
        ruido = rng.standard_normal(n)
        k = 25
        ruido = np.convolve(ruido, np.ones(k) / k, mode="same")
        env = np.sin(np.pi * t / d) ** 2
        return (ruido * env * 1.2).astype(np.float32)
    raise ValueError(f"efeito desconhecido: {tipo}")


def estourar(x, ganho_db=16.0, bits=7):
    g = 10 ** (ganho_db / 20)
    y = np.tanh(x * g) / np.tanh(g * 0.5)
    q = 2 ** (bits - 1)
    y = np.round(np.clip(y, -1, 1) * q) / q
    return y.astype(np.float32) * 0.8


BIPE_PADRAO = {"modo": "parcial", "de": 0.28, "ate": 0.55, "db": -16.0}


def janelas_censura(palavras, atraso, censura, bipe=None):
    """Intervalos (s, no vídeo) silenciados e bipados.

    modo "parcial": só o miolo da palavra (frações de..ate da duração), para o
    palavrão continuar reconhecível ("ca-BIP-lho"); modo "inteiro": a palavra toda."""
    cfg = dict(BIPE_PADRAO, **(bipe or {}))
    cens = {norm(c) for c in censura}
    out = []
    for p in palavras:
        if norm(p["palavra"]) not in cens:
            continue
        ini, fim = p["inicio"] + atraso, p["fim"] + atraso
        if cfg["modo"] == "inteiro":
            out.append((ini - 0.02, fim + 0.04))
        else:
            d = fim - ini
            out.append((ini + d * cfg["de"], ini + d * cfg["ate"]))
    return out, cfg


def mixar(palavras, voz, atraso, duracao, censura=(), efeitos=(), estouro=(), ganho_voz_db=0.0, bipe=None):
    """Ordem: voz -> silêncio no trecho censurado -> efeitos -> estouro -> bipe limpo.
    O bipe entra depois do estouro para não ser saturado."""
    total = int(round(duracao * SR))
    mix = np.zeros(total, np.float32)
    a = int(atraso * SR)
    v = voz[: max(0, total - a)] * (10 ** (ganho_voz_db / 20))
    mix[a:a + len(v)] += v
    intervalos, cfg = janelas_censura(palavras, atraso, censura, bipe)
    t = np.arange(total) / SR
    janelas = [envelope_janela(total, ini, fim, 0.008) for ini, fim in intervalos]
    for janela in janelas:
        mix *= 1 - janela
    registro = {"bipes": [(round(i, 3), round(f, 3)) for i, f in intervalos], "bipe": cfg, "efeitos": [],
                "estouro": []}
    for k, ef in enumerate(efeitos):
        t0 = ef["t"] if "t" in ef else instante(palavras, atraso, ef["palavra"], ef.get("n", 0), ef.get("borda", "inicio"),
                                                 ef.get("desloc", 0.0))
        som = sfx(ef["tipo"], ef.get("dur"), semente=k) * (10 ** (ef.get("db", 0.0) / 20))
        i0 = int(t0 * SR)
        i1 = min(total, i0 + len(som))
        if 0 <= i0 < total:
            mix[i0:i1] += som[: i1 - i0]
        registro["efeitos"].append({"tipo": ef["tipo"], "t": round(t0, 3)})
    for es in estouro:
        ini = es["t0"] if "t0" in es else instante(palavras, atraso, es["de"], es.get("n_de", 0), "inicio")
        fim = es["t1"] if "t1" in es else instante(palavras, atraso, es["ate"], es.get("n_ate", 0), "fim")
        fim += es.get("folga", 0.0)
        janela = envelope_janela(total, ini, fim, 0.01)
        mix = mix * (1 - janela) + estourar(mix, es.get("ganho_db", 16.0), es.get("bits", 7)) * janela
        registro["estouro"].append((round(ini, 3), round(fim, 3)))
    # o estouro termina em 0,8 de escala cheia; o bipe fica cfg["db"] abaixo disso
    tom = np.sin(2 * np.pi * 1000 * t).astype(np.float32) * (10 ** (cfg["db"] / 20))
    for janela in janelas:
        mix += janela * tom
    return mix, registro


def gravar_wav(caminho, mono):
    estereo = np.repeat(np.clip(mono, -1, 1)[:, None], 2, axis=1)
    pcm = (estereo * 32767).astype("<i2")
    with wave.open(str(caminho), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def medir(arquivo):
    """Loudness integrado (LUFS) e pico verdadeiro (dBTP) pelo filtro ebur128 do FFmpeg."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(arquivo), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    resumo = r.stderr[r.stderr.rfind("Summary:"):]
    i = float(re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", resumo).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", resumo).group(1))
    return i, tp


def loudnorm(entrada, saida, lufs=-16.0, tp=-2.0):
    """Ganho linear até o alvo EBU R128 + limitador de pico (tp −2 dBTP deixa folga para os picos
    que o AAC cria entre amostras; com −1,5 o MP4 chegou a −0,8); repete se o limitador
    comer volume demais (trechos "estourados" são altos de propósito)."""
    i0, tp0 = medir(entrada)
    ganho = lufs - i0
    for _ in range(3):
        filtro = (f"volume={ganho:.2f}dB,aresample=192000,alimiter=limit={10 ** ((tp - 0.4) / 20):.4f}:level=false:"
                  f"attack=2:release=60,aresample={SR}")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(entrada), "-af", filtro, "-ar", str(SR), "-ac", "2",
                        "-c:a", "pcm_s16le", str(saida)], check=True)
        i1, tp1 = medir(saida)
        if abs(i1 - lufs) <= 0.5:
            break
        ganho += lufs - i1
    return {"input_i": i0, "input_tp": tp0, "output_i": i1, "output_tp": tp1, "ganho_db": round(ganho, 2)}


def com_musica(entrada, musica, saida, duracao, ganho_db=-18.0, ducking=True):
    """Coloca a música por baixo da trilha (voz + efeitos): repete se for curta, corta na duração com
    fade de saída e, com ducking, abaixa a música enquanto há fala (sidechaincompress)."""
    fade = min(1.0, duracao / 4)
    m = (f"[1:a]aresample={SR},aformat=channel_layouts=stereo,volume={ganho_db:.2f}dB,atrim=0:{duracao:.3f},"
         f"asetpts=N/SR/TB,afade=t=out:st={max(0.0, duracao - fade):.3f}:d={fade:.3f}[m]")
    if ducking:
        filtro = (f"{m};[0:a]aformat=channel_layouts=stereo,asplit=2[v][sc];"
                  "[m][sc]sidechaincompress=threshold=0.03:ratio=8:attack=15:release=350[md];"
                  "[v][md]amix=inputs=2:normalize=0:duration=first[o]")
    else:
        filtro = f"{m};[0:a]aformat=channel_layouts=stereo[v];[v][m]amix=inputs=2:normalize=0:duration=first[o]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(entrada), "-stream_loop", "-1", "-i", str(musica),
                    "-filter_complex", filtro, "-map", "[o]", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
                    "-t", f"{duracao:.4f}", str(saida)], check=True)
    return {"arquivo": Path(musica).name, "ganho_db": ganho_db, "ducking": bool(ducking)}


def construir(palavras_json, saida, duracao, atraso=0.35, censura=(), efeitos=(), estouro=(), lufs=-16.0,
              ganho_voz_db=0.0, bipe=None, musica=None):
    dados = json.loads(Path(palavras_json).read_text())
    voz = ler_voz(dados["wav"])
    mix, reg = mixar(dados["palavras"], voz, atraso, duracao, censura, efeitos, estouro, ganho_voz_db, bipe)
    with tempfile.TemporaryDirectory() as tmp:
        bruto = Path(tmp) / "mix.wav"
        gravar_wav(bruto, mix * 0.5)
        if musica:
            com = Path(tmp) / "mix_musica.wav"
            reg["musica"] = com_musica(bruto, musica["arquivo"], com, duracao, musica.get("ganho_db", -18.0),
                                       musica.get("ducking", True))
            bruto = com
        med = loudnorm(bruto, saida, lufs)
    reg["loudness"] = med
    return reg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("palavras")
    ap.add_argument("saida")
    ap.add_argument("--duracao", type=float, required=True)
    ap.add_argument("--atraso", type=float, default=0.35)
    ap.add_argument("--censura", default="")
    ap.add_argument("--efeitos", default="[]")
    ap.add_argument("--estouro", default="[]")
    ap.add_argument("--lufs", type=float, default=-16.0)
    ap.add_argument("--ganho-voz", type=float, default=0.0)
    ap.add_argument("--bipe", default="{}", help='JSON {"modo": "parcial|inteiro", "de": 0.3, "ate": 0.75, "db": -16}')
    a = ap.parse_args()
    reg = construir(a.palavras, a.saida, a.duracao, a.atraso, [c for c in a.censura.split(",") if c],
                    json.loads(a.efeitos), json.loads(a.estouro), a.lufs, a.ganho_voz, json.loads(a.bipe))
    print(json.dumps(reg, ensure_ascii=False))


if __name__ == "__main__":
    main()
