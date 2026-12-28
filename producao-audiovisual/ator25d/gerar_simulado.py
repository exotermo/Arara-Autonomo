"""Gerador SIMULADO de arte em camadas: um boneco de formas simples, com as cores tiradas do nome. Serve para provar a fila, a
profundidade e a prévia sem gastar cota de IA. Escreve camadas.json e os SVGs na pasta."""
import colorsys
import hashlib
import json
from pathlib import Path


def _cor(nome, deslocamento, s, v):
    h = (int(hashlib.sha256(nome.encode()).hexdigest()[:6], 16) % 360) / 360
    r, g, b = colorsys.hsv_to_rgb((h + deslocamento) % 1, s, v)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def _svg(corpo):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">{corpo}</svg>\n'


def gerar(ficha, pasta):
    nome = ficha.get("nome") or "ator"
    pele, roupa, calca, chapeu = _cor(nome, 0.0, 0.35, 0.95), _cor(nome, 0.33, 0.7, 0.85), _cor(nome, 0.6, 0.6, 0.45), _cor(nome, 0.8, 0.8, 0.7)
    traco = 'stroke="#2b1b17" stroke-width="7" stroke-linejoin="round"'
    partes = {
        "sombra": _svg('<ellipse cx="512" cy="960" rx="240" ry="30" fill="#000" fill-opacity="0.28"/>'),
        "braco_tras": _svg(f'<rect x="318" y="540" width="76" height="250" rx="38" fill="{roupa}" {traco}/><circle cx="356" cy="800" r="40" fill="{pele}" {traco}/>'),
        "perna_tras": _svg(f'<rect x="418" y="800" width="78" height="150" rx="30" fill="{calca}" {traco}/>'),
        "corpo": _svg(f'<rect x="388" y="520" width="248" height="320" rx="70" fill="{roupa}" {traco}/>'),
        "perna_frente": _svg(f'<rect x="528" y="800" width="78" height="150" rx="30" fill="{calca}" {traco}/>'),
        "cabeca": _svg(f'<circle cx="512" cy="380" r="150" fill="{pele}" {traco}/>'),
        "olhos": _svg(f'<circle cx="462" cy="360" r="24" fill="#fff" {traco}/><circle cx="562" cy="360" r="24" fill="#fff" {traco}/><circle cx="466" cy="362" r="10" fill="#111"/><circle cx="558" cy="362" r="10" fill="#111"/>'),
        "olhos_fechados": _svg(f'<ellipse cx="462" cy="360" rx="26" ry="8" fill="#2b1b17"/><ellipse cx="562" cy="360" rx="26" ry="8" fill="#2b1b17"/>'),
        "boca": _svg('<ellipse cx="512" cy="450" rx="40" ry="10" fill="#7a1f1f"/>'),
        "boca_aberta": _svg('<ellipse cx="512" cy="456" rx="34" ry="28" fill="#5a0f0f" stroke="#2b1b17" stroke-width="6"/>'),
        "acessorio": _svg(f'<path d="M352 300 Q512 120 672 300 Z" fill="{chapeu}" {traco}/><rect x="332" y="292" width="360" height="26" rx="13" fill="{chapeu}" {traco}/>'),
        "braco_frente": _svg(f'<rect x="630" y="540" width="76" height="250" rx="38" fill="{roupa}" {traco}/><circle cx="668" cy="800" r="40" fill="{pele}" {traco}/>'),
    }
    pivos = {"corpo": [512, 940], "cabeca": [512, 520], "braco_tras": [356, 570], "braco_frente": [668, 570]}
    camadas = []
    pasta = Path(pasta)
    for papel, svg in partes.items():
        (pasta / f"{papel}.svg").write_text(svg, encoding="utf-8")
        c = {"papel": papel, "arquivo": f"{papel}.svg"}
        if papel in pivos:
            c["pivo"] = pivos[papel]
        camadas.append(c)
    (pasta / "camadas.json").write_text(json.dumps({"personagem": nome, "camadas": camadas}, ensure_ascii=False, indent=1), encoding="utf-8")
