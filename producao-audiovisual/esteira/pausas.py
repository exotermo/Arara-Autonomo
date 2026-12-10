"""Pausas extras na narração, sem ressintetizar (a entonação do Kokoro não muda).

pausas = [{"apos": "contorcionista", "segundos": 1.0}, {"apos": "cama", "n": 1, "segundos": 1.0}]
O silêncio entra no ponto de menor energia entre o fim da palavra e o início da
seguinte; os tempos das palavras seguintes são deslocados.
"""
import numpy as np


def _norm(p):
    return p.strip(".,!?…;:\"'()").lower()


def inserir(audio, sr, palavras, pausas):
    audio = np.asarray(audio, dtype=np.float32)
    palavras = [dict(p) for p in palavras]
    cortes = []   # (amostra, n_amostras)
    for pz in pausas or []:
        idx = [i for i, p in enumerate(palavras) if _norm(p["palavra"]) == _norm(pz["apos"])]
        n = pz.get("n", 0)
        if len(idx) <= n:
            raise ValueError(f"pausa: palavra '{pz['apos']}' (ocorrência {n}) não está na narração")
        i = idx[n]
        a = int(palavras[i]["fim"] * sr)
        b = int(palavras[i + 1]["inicio"] * sr) if i + 1 < len(palavras) else len(audio)
        b = max(a + 1, min(b, len(audio)))
        jan = max(1, int(0.01 * sr))
        trecho = audio[a:b]
        if len(trecho) > jan:
            energia = np.convolve(trecho ** 2, np.ones(jan) / jan, mode="same")
            ponto = a + int(np.argmin(energia))
        else:
            ponto = a
        cortes.append((ponto, int(round(pz["segundos"] * sr)), i))
    cortes.sort()
    partes, ant = [], 0
    for ponto, n, _ in cortes:
        partes += [audio[ant:ponto], np.zeros(n, np.float32)]
        ant = ponto
    partes.append(audio[ant:])
    novo = np.concatenate(partes) if cortes else audio
    # o corte fica entre a palavra i e a i+1: desloca por índice (comparar tempos erraria quando
    # há mais de uma pausa, porque os tempos já deslocados se misturariam com os originais)
    desloc = [0] * len(palavras)
    for _, n, i in cortes:
        for j in range(i + 1, len(palavras)):
            desloc[j] += n
    for p, d in zip(palavras, desloc):
        if d:
            p["inicio"] = round(p["inicio"] + d / sr, 3)
            p["fim"] = round(p["fim"] + d / sr, 3)
    registro, antes = [], 0
    for ponto, n, i in cortes:
        registro.append({"apos": palavras[i]["palavra"], "t": round((ponto + antes) / sr, 3), "segundos": n / sr})
        antes += n
    return novo, palavras, registro
