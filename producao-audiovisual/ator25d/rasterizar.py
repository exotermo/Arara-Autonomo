"""SVG → PNG (ImageMagick/librsvg) e conferência da arte: a pilha de camadas precisa estar alinhada, inteira e sem buracos antes de ir
para o Blender. Os problemas voltam em português para quem desenha corrigir."""
import shutil
import subprocess
from pathlib import Path

from PIL import Image

from .contrato import ESCONDIDOS_NO_INICIO, PAPEIS, TELA, ContratoInvalido  # noqa: F401


MARGEM = 48   # px livres em volta do personagem (a câmera em arco e o balanço não podem cortá-lo)
PROIBIDO_NO_SVG = ("<script", "<image", "<foreignobject", "href=\"http", "href='http", "xlink:href=\"http", "<!entity", "<use", "javascript:")


def checar_svg(svg):
    """O SVG vem de quem desenha (o Claude): nada de script, imagem embutida ou referência externa."""
    texto = Path(svg).read_text(encoding="utf-8", errors="replace")
    if len(texto) > 400_000:
        raise ContratoInvalido(f"O SVG {Path(svg).name} é grande demais; simplifique o desenho.")
    baixo = texto.lower()
    for p in PROIBIDO_NO_SVG:
        if p in baixo:
            raise ContratoInvalido(f"O SVG {Path(svg).name} usa {p.strip('<\"=')}, que não é permitido: desenhe só com formas (path, rect, circle, ellipse, polygon, line, g).")
    if "viewbox" not in baixo:
        raise ContratoInvalido(f"O SVG {Path(svg).name} precisa de viewBox=\"0 0 {TELA} {TELA}\".")


def svg_para_png(svg, png, tempo=60):
    checar_svg(svg)
    exe = shutil.which("magick") or shutil.which("convert")
    if not exe:
        raise RuntimeError("ImageMagick não encontrado")
    cmd = [exe, "-background", "none", "-density", "96", str(svg), "-resize", f"{TELA}x{TELA}!", "-define", "png:color-type=6", str(png)]
    if exe.endswith("magick"):
        cmd = [exe, "convert"] + cmd[1:]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=tempo)
    if r.returncode != 0 or not Path(png).exists():
        raise ContratoInvalido(f"O SVG {Path(svg).name} não abriu: {(r.stderr or 'erro desconhecido').strip()[:200]}")


def rasterizar(pasta, camadas):
    """Gera pasta/png/<papel>.png de cada camada. Devolve a lista com o caminho do PNG."""
    saida = Path(pasta) / "png"
    saida.mkdir(exist_ok=True)
    erros, prontas = [], []
    for c in camadas:
        png = saida / f"{c['papel']}.png"
        try:
            svg_para_png(Path(pasta) / c["arquivo"], png)
        except ContratoInvalido as e:
            erros.append(str(e))
            continue
        prontas.append({**c, "png": png})
    if erros:
        raise ContratoInvalido("\n".join(erros))
    return prontas


def _caixa(img):
    """(x0, y0, x1, y1) do que não é transparente e a fração de pixels cobertos."""
    a = img.getchannel("A")
    box = a.getbbox()
    cobertura = a.point(lambda v: 255 if v > 8 else 0).histogram()[255] / (a.width * a.height) if box else 0.0
    return box, cobertura


def _iou(a, b):
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, x1 - x0) * max(0, y1 - y0)
    uni = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / uni if uni else 0.0


def conferir(prontas):
    """Confere os PNGs. Devolve (lista de problemas, caixas por papel). Lista vazia = pode ir para a profundidade."""
    erros, caixas = [], {}
    for c in prontas:
        img = Image.open(c["png"]).convert("RGBA")
        if img.size != (TELA, TELA):
            erros.append(f"\"{c['papel']}\": o PNG saiu {img.size[0]}×{img.size[1]} em vez de {TELA}×{TELA}; use viewBox=\"0 0 {TELA} {TELA}\".")
            continue
        box, cob = _caixa(img)
        if box is None or cob < 0.0005:
            erros.append(f"\"{c['papel']}\": a camada está vazia ou quase invisível; desenhe a parte dentro da tela.")
            continue
        if cob > 0.80:
            erros.append(f"\"{c['papel']}\": a camada cobre a tela quase toda; cada camada é só a sua parte, sem fundo.")
            continue
        caixas[c["papel"]] = box
    if erros:
        return erros, caixas
    todos = [caixas[c["papel"]] for c in prontas if c["papel"] != "sombra"]
    x0, y0 = min(b[0] for b in todos), min(b[1] for b in todos)
    x1, y1 = max(b[2] for b in todos), max(b[3] for b in todos)
    if x0 < MARGEM or y0 < MARGEM or x1 > TELA - MARGEM or y1 > TELA - MARGEM:
        erros.append(f"O personagem chega perto demais da borda da tela (cabelo, chapéu e mãos contam); deixe pelo menos {MARGEM} px de margem em volta e reduza o desenho se precisar.")
    if (y1 - y0) < TELA * 0.45:
        erros.append("O personagem está pequeno demais: ele precisa ocupar pelo menos 45% da altura da tela.")
    cab, corpo = caixas["cabeca"], caixas["corpo"]
    if (cab[1] + cab[3]) / 2 >= (corpo[1] + corpo[3]) / 2:
        erros.append("A cabeça precisa ficar acima do corpo na tela.")
    for a, b in (("olhos", "olhos_fechados"), ("boca", "boca_aberta")):
        if _iou(caixas[a], caixas[b]) < 0.25:
            erros.append(f"\"{b}\" precisa ficar no mesmo lugar de \"{a}\" (as duas se trocam); hoje elas quase não se sobrepõem.")
    for parte in ("olhos", "boca"):
        cx, cy = (caixas[parte][0] + caixas[parte][2]) / 2, (caixas[parte][1] + caixas[parte][3]) / 2
        if not (cab[0] - 20 <= cx <= cab[2] + 20 and cab[1] - 20 <= cy <= cab[3] + 20):
            erros.append(f"\"{parte}\" precisa estar em cima da cabeça.")
    return erros, caixas
