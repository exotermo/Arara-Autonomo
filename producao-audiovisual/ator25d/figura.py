"""Medidas do ator 2.5D tiradas dos PNGs das camadas: a caixa de cada camada e a figura inteira (sem a sombra). O motor de cena usa
a figura para dar ao ator a altura em metros e as caixas para achar o rosto. Também completa atores feitos antes dessas medidas."""
import json
from pathlib import Path

from PIL import Image


def caixa_png(png):
    box = Image.open(png).convert("RGBA").getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    return list(box) if box else None


def medir(pasta, spec):
    """Acrescenta ao spec `caixa` em cada camada e `figura` ([x0, y0, x1, y1] sem a sombra). Devolve o próprio spec."""
    figura = None
    for c in spec["camadas"]:
        c["caixa"] = caixa_png(Path(pasta) / c["arquivo"])
        if c["papel"] != "sombra" and c["caixa"]:
            b = c["caixa"]
            figura = b if figura is None else [min(figura[0], b[0]), min(figura[1], b[1]), max(figura[2], b[2]), max(figura[3], b[3])]
    if figura is None:
        raise ValueError("Nenhuma camada tem pixels visíveis")
    spec["figura"] = figura
    return spec


def completar(pasta):
    """Lê pasta/ator25d.json; se faltar `figura`, mede os PNGs e regrava. Devolve o spec completo."""
    arq = Path(pasta) / "ator25d.json"
    spec = json.loads(arq.read_text(encoding="utf-8"))
    if "figura" not in spec or any("caixa" not in c for c in spec["camadas"]):
        medir(pasta, spec)
        arq.write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    return spec
