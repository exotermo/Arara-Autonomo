"""Folhas de contato (grade de PNGs com rótulo) via FFmpeg: usado pela ficha do personagem,
pelo catálogo e pelas vitrines. Sem bpy."""
import math
import shutil
import subprocess
from pathlib import Path


def _escapar(t):
    return t.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’")


def folha(pngs, rotulos, destino, colunas=4, fonte_px=22):
    """Junta os PNGs (mesmo tamanho) numa grade, com rótulo no rodapé de cada um."""
    ff = shutil.which("ffmpeg")
    if not ff or not pngs:
        return None
    pngs = [Path(p) for p in pngs]
    from struct import unpack
    with open(pngs[0], "rb") as f:
        cab = f.read(24)
    w, h = unpack(">II", cab[16:24])
    entradas, filtros = [], []
    for k, (p, r) in enumerate(zip(pngs, rotulos)):
        entradas += ["-i", str(p)]
        filtros.append(f"[{k}:v]drawtext=text='{_escapar(r)}':x=8:y=h-{fonte_px + 12}:fontsize={fonte_px}:"
                       f"fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=5[v{k}]")
    n = len(pngs)
    colunas = min(colunas, n)
    layout = "|".join(f"{(k % colunas) * w}_{(k // colunas) * h}" for k in range(n))
    if n == 1:
        grafo = filtros[0].replace("[v0]", "")
    else:
        grafo = ";".join(filtros) + ";" + "".join(f"[v{k}]" for k in range(n)) + \
            f"xstack=inputs={n}:layout={layout}:fill=white"
    Path(destino).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ff, "-v", "error", "-y", *entradas, "-filter_complex", grafo, "-frames:v", "1", str(destino)],
                   check=True)
    return {"arquivo": str(destino), "quadros": n, "linhas": math.ceil(n / colunas), "tile": [w, h]}
