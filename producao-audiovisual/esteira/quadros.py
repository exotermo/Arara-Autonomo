"""Quadros em alta resolução para a thumbnail (marco 046). Parte da esteira: só o Claude renderiza.

  python3 producao-audiovisual/esteira/quadros.py ~/arara-producao/<pacote>-v<n>/pacote.json [--largura 1080]

Escolhe 3 quadros pela telemetria do render final (produto em destaque, rosto em destaque com o produto
visível e o fecho) e os renderiza de novo, na mesma cena, em 1080×1920. Saída: <saida>/quadros/*.png e
<saida>/quadros/quadros.json. Não publica nem envia nada.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

import pacote as m_pacote  # noqa: E402
from executar import OCIO_SH, blender  # noqa: E402


def _area(caixa):
    if not caixa:
        return 0
    x0, y0, x1, y1 = caixa
    return max(0, x1 - x0) * max(0, y1 - y0)


def escolher(telemetria, fps, n=3):
    """Quadros distintos (≥1 s entre si): produto maior, rosto maior com produto visível, e o fecho (85%)."""
    qs = {int(k): v for k, v in telemetria["quadros"].items()}
    if not qs:
        raise ValueError("telemetria sem quadros")
    ordem = sorted(qs)
    total = ordem[-1]
    escolhidos = []

    def livre(q):
        return all(abs(q - e) >= fps for e in escolhidos)

    candidatos = [
        sorted(ordem, key=lambda q: (-_area(qs[q].get("produto")), q)),
        sorted(ordem, key=lambda q: (-(_area(qs[q].get("rosto")) if _area(qs[q].get("produto")) else 0), q)),
        sorted(ordem, key=lambda q: (abs(q - round(total * 0.85)), q)),
    ]
    for lista in candidatos:
        q = next((q for q in lista if livre(q)), None)
        if q is not None:
            escolhidos.append(q)
    for q in ordem:  # vídeo curto demais para 1 s entre quadros: completa sem repetir
        if len(escolhidos) >= n:
            break
        if q not in escolhidos:
            escolhidos.append(q)
    return escolhidos[:n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pacote")
    ap.add_argument("--largura", type=int, default=1080)
    a = ap.parse_args()
    pk = m_pacote.carregar(a.pacote)
    v = pk["visual"]
    saida = m_pacote.caminho(pk, pk["saida"]["diretorio"])
    tel, palavras = saida / "telemetria.json", saida / "palavras.json"
    if not tel.exists() or not palavras.exists():
        raise SystemExit("render final ausente: falta telemetria.json ou palavras.json")
    qs = escolher(json.loads(tel.read_text()), v["fps"])
    pasta = saida / "quadros"
    pasta.mkdir(exist_ok=True)
    for velho in pasta.glob("*.png"):
        velho.unlink()
    env = dict(os.environ)
    env["BLENDER_OCIO"] = subprocess.run([str(OCIO_SH)], capture_output=True, text=True, check=True).stdout.strip()
    blender(m_pacote.caminho(pk, v["cena"]),
            ["--palavras", str(palavras), "--atraso", str(v["atraso"]), "--cauda", str(v["cauda"]),
             "--out", str(pasta), "--res", str(a.largura), "--samples", str(v["amostras"]),
             "--frames", ",".join(map(str, qs))], env)
    pngs = sorted(pasta.glob("*.png"))
    if len(pngs) != len(qs):
        raise SystemExit(f"{len(pngs)} quadros renderizados, esperado {len(qs)}")
    (pasta / "quadros.json").write_text(json.dumps({"quadros": qs, "arquivos": [p.name for p in pngs]}, indent=1))
    print(json.dumps({"quadros": qs, "pasta": str(pasta)}))


if __name__ == "__main__":
    main()
