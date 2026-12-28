"""Contrato do ator 2.5D (marco 121): o personagem é uma pilha de camadas recortadas (PNG com transparência, mesma tela de 1024×1024),
cada uma com um PAPEL fixo. A profundidade e o movimento saem do papel, não do desenho: quem desenha só entrega a arte e o ponto
de giro (pivô) das partes que mexem. Isso mantém todo ator 2.5D compatível com o mesmo motor de cena.

camadas.json (escrito por quem desenha):
  {"personagem": "Nome", "camadas": [{"papel": "corpo", "arquivo": "corpo.svg", "pivo": [512, 760]}, ...]}
"""
import json
from pathlib import Path

TELA = 1024            # lado da tela quadrada, em pixels (SVG com viewBox 0 0 1024 1024)
MIN_CAMADAS, MAX_CAMADAS = 6, 12

# papel → (profundidade em unidades do mundo, quanto mais positivo mais perto da câmera; se tem pivô obrigatório; descrição)
PAPEIS = {
    "sombra":         (-0.12, False, "mancha escura no chão, atrás de tudo"),
    "braco_tras":     (-0.06, True,  "braço do lado de trás, preso ao ombro"),
    "perna_tras":     (-0.07, False, "perna de trás"),
    "corpo":          (0.00,  True,  "tronco; o pivô fica na base, onde o corpo pisa"),
    "perna_frente":   (0.03,  False, "perna da frente"),
    "cabeca":         (0.08,  True,  "cabeça sem olhos nem boca; o pivô fica no pescoço"),
    "olhos":          (0.11,  False, "olhos abertos"),
    "olhos_fechados": (0.115, False, "olhos fechados, no mesmo lugar dos abertos (piscar)"),
    "boca":           (0.11,  False, "boca fechada"),
    "boca_aberta":    (0.115, False, "boca aberta, no mesmo lugar da fechada (falar)"),
    "acessorio":      (0.13,  False, "chapéu, óculos, cabelo à frente: acompanha a cabeça"),
    "braco_frente":   (0.16,  True,  "braço do lado da frente, preso ao ombro"),
}
REQUERIDOS = ("corpo", "cabeca", "olhos", "olhos_fechados", "boca", "boca_aberta")
ROSTO = ("olhos", "olhos_fechados", "boca", "boca_aberta", "acessorio")   # seguem a cabeça
ESCONDIDOS_NO_INICIO = ("olhos_fechados", "boca_aberta")


class ContratoInvalido(ValueError):
    pass


def papeis_texto():
    """Lista dos papéis para as instruções de quem desenha."""
    linhas = []
    for p, (_, pivo, desc) in PAPEIS.items():
        linhas.append(f"- `{p}`{' (obrigatório)' if p in REQUERIDOS else ''}{' — pede pivô' if pivo else ''}: {desc}")
    return "\n".join(linhas)


def ler_manifesto(pasta):
    """Lê e confere camadas.json. Devolve a lista de camadas na ordem de fundo para frente, com o pivô preenchido quando faltar.
    Levanta ContratoInvalido com a lista de problemas em português (volta para quem desenha corrigir)."""
    arq = Path(pasta) / "camadas.json"
    if not arq.exists():
        raise ContratoInvalido("Falta o arquivo camadas.json na pasta.")
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
    except ValueError as e:
        raise ContratoInvalido(f"camadas.json não é um JSON válido ({e}).") from None
    brutas = dados.get("camadas") if isinstance(dados, dict) else None
    if not isinstance(brutas, list) or not brutas:
        raise ContratoInvalido("camadas.json precisa de uma lista \"camadas\".")
    erros, vistas, saida = [], set(), []
    for i, c in enumerate(brutas, 1):
        if not isinstance(c, dict):
            erros.append(f"Camada {i}: precisa ser um objeto com papel e arquivo.")
            continue
        papel, arquivo = c.get("papel"), c.get("arquivo")
        if papel not in PAPEIS:
            erros.append(f"Camada {i}: papel \"{papel}\" não existe. Use: {', '.join(PAPEIS)}.")
            continue
        if papel in vistas:
            erros.append(f"O papel \"{papel}\" aparece duas vezes: cada papel tem uma camada só.")
            continue
        vistas.add(papel)
        if not isinstance(arquivo, str) or "/" in arquivo or ".." in arquivo or not arquivo.lower().endswith(".svg"):
            erros.append(f"Camada \"{papel}\": arquivo precisa ser um .svg na mesma pasta, sem subpastas.")
            continue
        if not (Path(pasta) / arquivo).is_file():
            erros.append(f"Camada \"{papel}\": o arquivo {arquivo} não existe.")
            continue
        pivo = c.get("pivo")
        if pivo is not None and not (isinstance(pivo, list) and len(pivo) == 2 and all(isinstance(v, (int, float)) and 0 <= v <= TELA for v in pivo)):
            erros.append(f"Camada \"{papel}\": pivo precisa ser [x, y] dentro da tela de {TELA}×{TELA}.")
            continue
        if pivo is None and PAPEIS[papel][1]:
            erros.append(f"Camada \"{papel}\": falta o pivo [x, y] (o ponto em volta do qual ela gira).")
            continue
        saida.append({"papel": papel, "arquivo": arquivo, "pivo": pivo})
    faltam = [p for p in REQUERIDOS if p not in vistas]
    if faltam:
        erros.append("Faltam camadas obrigatórias: " + ", ".join(faltam) + ".")
    if not (MIN_CAMADAS <= len(saida) <= MAX_CAMADAS) and not erros:
        erros.append(f"O ator precisa de {MIN_CAMADAS} a {MAX_CAMADAS} camadas e tem {len(saida)}.")
    if erros:
        raise ContratoInvalido("\n".join(erros))
    saida.sort(key=lambda c: PAPEIS[c["papel"]][0])
    return saida
