"""Narração local com Kokoro (voz padrão pm_santa) + tempos de cada palavra.

Generaliza experimentos/animacao-01/v3/alinhar_narracao.py: em vez de ressintetizar
para descobrir os tempos de um WAV pronto, sintetiza o texto aprovado e grava o
WAV e os tempos da MESMA execução. Os tempos vêm das durações de fonema que o
próprio modelo prevê (sem reconhecimento de fala), então são exatos para o áudio
gravado.

Roda no ambiente que já tem kokoro_onnx (não instala nada):
  .venv-kokoro/bin/python -I producao-audiovisual/esteira/narracao.py \
      --texto "..." --wav saida/narracao.wav --palavras saida/palavras.json [--voz pm_santa]
      [--velocidade 1.0] [--pronuncia '{"palavra": "fonemas"}'] [--conferir outro.wav]

Duas vozes (contrato 0.3): --falas-arquivo falas.json, com [{"quem": "narrador|personagem", "texto": "...",
"voz": "pm_alex"}]. Cada fala é sintetizada com a voz de quem fala e as falas são coladas com um respiro; cada
palavra de palavras.json ganha "quem" e "fala" (índice), para a boca mexer só nas falas do personagem.

Não usa serviços de voz da Microsoft nem rede.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro
from kokoro_onnx.trim import trim as trim_audio

sys.path.insert(0, str(Path(__file__).resolve().parent))   # roda com python -I
import caminhos  # noqa: E402
import pausas as m_pausas  # noqa: E402

MODELO = caminhos.modelos() / "kokoro/kokoro-v1.0.onnx"
VOZES = caminhos.modelos() / "kokoro/voices-v1.0.bin"
PONT = ".,!?;:…"


def _norm(p):
    return p.strip(".,!?…;:\"'()").lower()


def sintetizar(texto, voz="pm_santa", velocidade=1.0, lang="pt-br", pronuncia=None, modelo=None):
    """Devolve (audio float32 24 kHz, taxa, fonemas, lista de palavras com tempos)."""
    model = modelo or Kokoro(str(MODELO), str(VOZES))
    tok = model.tokenizer
    fonemas = tok.phonemize(texto, lang)
    palavras_txt = texto.split()
    pf = fonemas.split()
    if len(pf) != len(palavras_txt):
        # Nomes como "WhatsApp" viram duas palavras fonéticas e quebram o alinhamento palavra a palavra.
        # Alternativa: fonetiza palavra por palavra e cola os pedaços de cada uma (perde um pouco de
        # contexto entre palavras, mas mantém o texto aprovado intacto).
        pf = ["".join(tok.phonemize(w, lang).split()) or w for w in palavras_txt]
        fonemas = " ".join(pf)
    if len(pf) != len(palavras_txt):
        raise RuntimeError(f"{len(pf)} palavras fonéticas vs {len(palavras_txt)} no texto; "
                           "evite números/símbolos soltos (escreva por extenso)")
    # pronúncia: troca os fonemas da palavra (mantendo a pontuação colada)
    if pronuncia:
        mapa = {_norm(k): v for k, v in pronuncia.items()}
        novo = []
        for txt, fon in zip(palavras_txt, pf):
            if _norm(txt) in mapa:
                cauda = re.sub(r"^[^" + re.escape(PONT) + r"]*", "", fon)
                fon = mapa[_norm(txt)] + cauda
            novo.append(fon)
        fonemas = " ".join(novo)

    estilo_voz = model.get_voice_style(voz)
    lotes = model._split_phonemes(fonemas)
    audio, palavras, base = [], [], 0
    sr = 24000
    k_txt = 0
    for lote in lotes:
        ids = [(i, tok.vocab[c]) for i, c in enumerate(lote) if c in tok.vocab]
        onda, dur = model.sess.run(None, {
            "input_ids": [[0, *[t for _, t in ids], 0]],
            "style": np.array(estilo_voz[len(ids)], dtype=np.float32),
            "speed": np.array([velocidade], dtype=np.float32),
        })
        aps = len(onda) / dur.sum()
        cortado, (ini, _fim) = trim_audio(onda)
        inicio = np.concatenate([[0], np.cumsum(dur)]) * aps - ini
        t_char = {i: ((base + inicio[k + 1]) / sr, (base + inicio[k + 2]) / sr) for k, (i, _) in enumerate(ids)}
        for m in re.finditer(r"\S+", lote):
            sons = [k for k in range(m.start(), m.end()) if k in t_char and lote[k] not in PONT]
            if not sons:
                continue
            t0, t1 = t_char[sons[0]][0], t_char[sons[-1]][1]
            palavras.append({"palavra": palavras_txt[k_txt], "fonema": m.group(),
                             "inicio": round(max(0.0, t0), 3), "fim": round(min(t1, (base + len(cortado)) / sr), 3)})
            k_txt += 1
        audio.append(cortado)
        base += len(cortado)
    if k_txt != len(palavras_txt):
        raise RuntimeError(f"alinhamento incompleto: {k_txt} de {len(palavras_txt)} palavras")
    return np.concatenate(audio).astype(np.float32), sr, fonemas, palavras


RESPIRO_S = 0.22        # entre falas da mesma voz
RESPIRO_TROCA_S = 0.38  # quando muda quem fala


def sintetizar_falas(falas, velocidade=1.0, lang="pt-br", pronuncia=None, modelo=None):
    """Sintetiza cada fala com a própria voz e cola tudo; devolve (audio, taxa, fonemas, palavras, trechos)."""
    model = modelo or Kokoro(str(MODELO), str(VOZES))
    partes, palavras, fonemas, trechos, t, sr = [], [], [], [], 0.0, 24000
    for i, f in enumerate(falas):
        texto = " ".join(f["texto"].split())
        if i:
            respiro = RESPIRO_TROCA_S if f["quem"] != falas[i - 1]["quem"] else RESPIRO_S
            partes.append(np.zeros(int(round(respiro * sr)), np.float32))
            t += len(partes[-1]) / sr
        audio, sr, fon, pal = sintetizar(texto, f["voz"], velocidade, lang, pronuncia, model)
        for p in pal:
            palavras.append({**p, "inicio": round(p["inicio"] + t, 3), "fim": round(p["fim"] + t, 3),
                             "quem": f["quem"], "fala": i})
        trechos.append({"fala": i, "quem": f["quem"], "voz": f["voz"], "inicio": round(t, 3),
                        "fim": round(t + len(audio) / sr, 3)})
        partes.append(audio)
        fonemas.append(fon)
        t += len(audio) / sr
    return np.concatenate(partes).astype(np.float32), sr, " | ".join(fonemas), palavras, trechos


def envelope(x, janela=480):
    n = len(x) // janela
    return np.sqrt((x[: n * janela].reshape(n, janela) ** 2).mean(axis=1))


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--texto")
    g.add_argument("--texto-arquivo")
    g.add_argument("--falas-arquivo", help='JSON [{"quem", "texto", "voz"}] (duas vozes)')
    ap.add_argument("--voz", default="pm_santa")
    ap.add_argument("--velocidade", type=float, default=1.0)
    ap.add_argument("--lang", default="pt-br")
    ap.add_argument("--pronuncia", default="{}", help="JSON {palavra: fonemas}")
    ap.add_argument("--wav", required=True)
    ap.add_argument("--palavras", required=True)
    ap.add_argument("--pausas", default="[]", help='JSON [{"apos": "palavra", "n": 0, "segundos": 1.0}]')
    ap.add_argument("--conferir", help="WAV existente: exige mesmo tamanho e envelope (corr >= 0.95)")
    a = ap.parse_args()
    trechos = None
    if a.falas_arquivo:
        if a.conferir:
            sys.exit("--conferir não se aplica a duas vozes")
        falas = json.loads(Path(a.falas_arquivo).read_text())
        texto = " ".join(" ".join(f["texto"].split()) for f in falas)
        audio, sr, fonemas, palavras, trechos = sintetizar_falas(falas, a.velocidade, a.lang, json.loads(a.pronuncia))
    else:
        texto = a.texto if a.texto else Path(a.texto_arquivo).read_text().strip()
        texto = " ".join(texto.split())
        audio, sr, fonemas, palavras = sintetizar(texto, a.voz, a.velocidade, a.lang, json.loads(a.pronuncia))
    if a.conferir:
        ref, _ = sf.read(a.conferir, dtype="float32")
        n = min(len(ref), len(audio))
        corr = float(np.corrcoef(envelope(ref[:n]), envelope(audio[:n]))[0, 1])
        print(f"conferência: ref {len(ref)} vs {len(audio)} amostras; correlação do envelope {corr:.3f}")
        if len(ref) != len(audio) or corr < 0.95:
            sys.exit("A síntese não bate com o WAV de referência.")
        audio = ref   # usa o arquivo aprovado; os tempos valem para ele
    pausas = json.loads(a.pausas)
    pausas_reg = []
    if pausas:
        audio, palavras, pausas_reg = m_pausas.inserir(audio, sr, palavras, pausas)

    Path(a.wav).parent.mkdir(parents=True, exist_ok=True)
    if not a.conferir or pausas:
        sf.write(a.wav, audio, sr, subtype="PCM_16")
    wav_final = a.wav if (pausas or not a.conferir) else a.conferir
    dados = {"wav": str(Path(wav_final).resolve()), "texto": texto, "pausas": pausas_reg, "voz": a.voz,
             "velocidade": a.velocidade, "fonemas": fonemas, "duracao": round(len(audio) / sr, 3),
             "palavras": palavras}
    if trechos is not None:
        # pausas extras deslocam as falas seguintes: os trechos seguem a primeira e a última palavra de cada fala
        for tr in trechos:
            dela = [p for p in palavras if p["fala"] == tr["fala"]]
            tr["inicio"], tr["fim"] = dela[0]["inicio"], dela[-1]["fim"]
        dados.update({"voz": "varias", "falas": trechos})
    Path(a.palavras).write_text(json.dumps(dados, ensure_ascii=False, indent=1))
    print(f"fonemas: {fonemas}")
    print(f"duração {dados['duracao']:.3f}s, {len(palavras)} palavras -> {a.palavras}")
    for p in palavras:
        print(f"{p['inicio']:6.2f} {p['fim']:6.2f}  {p['palavra']:<16} /{p['fonema']}/")


if __name__ == "__main__":
    main()
