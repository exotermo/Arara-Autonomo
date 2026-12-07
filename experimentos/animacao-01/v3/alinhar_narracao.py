"""Tempos palavra a palavra da narração Kokoro, sem reconhecimento de fala.

O modelo Kokoro (ONNX) devolve, além da forma de onda, a duração prevista de
cada fonema. O script refaz a síntese exatamente como
experimentos/vozes-kokoro/frase_santa_sem_risada.py (mesmo texto, voz e
velocidade), confirma que o resultado é igual ao WAV existente e converte as
durações em tempos de início/fim de cada palavra.

Rodar com o ambiente que já tem kokoro_onnx:
  ../../../.venv-kokoro/bin/python -I alinhar_narracao.py
Saída: palavras.json (lido por legendas.py e cena.py).
"""

import json
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro
from kokoro_onnx.trim import trim as trim_audio

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[2]
WAV = RAIZ / "experimentos/vozes-kokoro/saida/santa-frase-sem-risada.wav"
TEXTO = ("Tudo tranquilo até que esse arrombado decidiu derrubar a porra do copo. "
         "Calma, ninguém entra em pânico, o pano entra em cena e salva o roteiro, "
         "já o chão é outra história...")
VOZ, VELOCIDADE, LANG = "pm_santa", 1.0, "pt-br"

model = Kokoro(str(RAIZ / "modelos/kokoro/kokoro-v1.0.onnx"), str(RAIZ / "modelos/kokoro/voices-v1.0.bin"))
tok = model.tokenizer
fonemas = tok.phonemize(TEXTO, LANG)
lotes = model._split_phonemes(fonemas)
if len(lotes) != 1:
    sys.exit(f"esperava 1 lote de fonemas, veio {len(lotes)}")
fonemas = lotes[0]

ids = [(i, tok.vocab[c]) for i, c in enumerate(fonemas) if c in tok.vocab]
estilo = model.get_voice_style(VOZ)[len(ids)]
onda, dur = model.sess.run(None, {
    "input_ids": [[0, *[t for _, t in ids], 0]],
    "style": np.array(estilo, dtype=np.float32),
    "speed": np.array([VELOCIDADE], dtype=np.float32),
})
amostras_por_passo = len(onda) / dur.sum()
cortado, (ini_corte, fim_corte) = trim_audio(onda)

# Confere com o arquivo de narração entregue
ref, sr = sf.read(WAV, dtype="float32")
# O decodificador do Kokoro injeta ruído aleatório, então a forma de onda nunca
# repete amostra a amostra; o preditor de duração (que define o ritmo) é
# determinístico. Exigimos mesmo comprimento e envelope de volume igual.
def envelope(x, janela=480):  # 20 ms
    n = len(x) // janela
    return np.sqrt((x[: n * janela].reshape(n, janela) ** 2).mean(axis=1))


n = min(len(ref), len(cortado))
corr = float(np.corrcoef(envelope(ref[:n]), envelope(cortado[:n]))[0, 1])
print(f"fonemas: {fonemas}")
print(f"amostras/passo: {amostras_por_passo:.3f}; corte inicial: {ini_corte} amostras; "
      f"duração ref {len(ref)/sr:.3f}s vs ressíntese {len(cortado)/sr:.3f}s; "
      f"correlação do envelope {corr:.3f}")
if len(ref) != len(cortado) or corr < 0.95:
    sys.exit("A ressíntese não bate com o WAV: os tempos não seriam confiáveis.")

# Início (em amostras, já descontado o corte) de cada caractere de fonema
inicio = np.concatenate([[0], np.cumsum(dur)]) * amostras_por_passo - ini_corte
t_char = {}
for k, (i, _) in enumerate(ids):
    # dur[0] é o pad inicial; o token k ocupa dur[k+1]
    t_char[i] = (inicio[k + 1] / sr, inicio[k + 2] / sr)

palavras_fon = [(m.start(), m.end(), m.group()) for m in re.finditer(r"\S+", fonemas)]
palavras_txt = TEXTO.split()
if len(palavras_fon) != len(palavras_txt):
    sys.exit(f"{len(palavras_fon)} palavras fonéticas vs {len(palavras_txt)} no texto")

saida = []
for (a, b, fon), txt in zip(palavras_fon, palavras_txt):
    sons = [k for k in range(a, b) if k in t_char and fonemas[k] not in ".,!?;…"]
    t0, t1 = t_char[sons[0]][0], t_char[sons[-1]][1]
    saida.append({"palavra": txt, "fonema": fon, "inicio": round(max(0.0, t0), 3), "fim": round(t1, 3)})

(AQUI / "palavras.json").write_text(json.dumps(
    {"wav": str(WAV.relative_to(RAIZ)), "duracao": round(len(ref) / sr, 3), "palavras": saida},
    ensure_ascii=False, indent=1))
for p in saida:
    print(f"{p['inicio']:6.2f} {p['fim']:6.2f}  {p['palavra']}")
