"""Figurinos do protagonista: dados puros (sem bpy) + fábrica de materiais.

Cada figurino escolhe peças e cores; a identidade (rosto, proporções, pele, cabelo)
não muda — ver protagonista.IDENTIDADE e producao-audiovisual/BIBLIA.md.

    from estudio import figurinos
    M = materiais.paleta()
    figurinos.vestir(M, "social")                       # troca os materiais de roupa em M
    p = Personagem(M, T, figurino="social", avental=True)

Chaves de material usadas pelo personagem (nomes históricos da v3):
  moletom = parte de cima | moletom_escuro = acabamento (gola, punho, barra) | calca = parte de baixo
  cordao = botões/cordões | meia, chinelo, chinelo_tira, sapato, gravata, avental, avental_tira
"""

# manga: longa | curta        perna: calca | bermuda
# gola: capuz | redonda (com botões) | colarinho | careca (camiseta)
# calcado: tenis | meias | chinelo | sapato          extras: bolso, botoes, gravata
FIGURINOS = {
    "moletom": {
        "descricao": "Moletom laranja com capuz, calça jeans e tênis (o visual da v3). Padrão do dia a dia.",
        "manga": "longa", "perna": "calca", "gola": "capuz", "calcado": "tenis", "extras": ["bolso"],
        "cores": {"moletom": (1.0, 0.3, 0.02), "moletom_escuro": (0.62, 0.14, 0.01), "calca": (0.12, 0.2, 0.42)},
    },
    "pijama": {
        "descricao": "Pijama listrado azul e branco, gola azul-marinho com botões, meias xadrez. Cenas de cama e noite.",
        "manga": "longa", "perna": "calca", "gola": "redonda", "calcado": "meias", "extras": ["botoes"],
        "cores": {"listra_a": (0.55, 0.78, 1.0), "listra_b": (0.95, 0.97, 1.0), "moletom_escuro": (0.1, 0.18, 0.5),
                  "meia_a": (0.95, 0.85, 0.2), "meia_b": (0.3, 0.3, 0.8)},
    },
    "camiseta_bermuda": {
        "descricao": "Camiseta mostarda, bermuda cáqui e chinelo azul: casual de casa, sala, parque e garagem.",
        "manga": "curta", "perna": "bermuda", "gola": "careca", "calcado": "chinelo", "extras": [],
        "cores": {"moletom": (0.98, 0.66, 0.08), "moletom_escuro": (0.72, 0.42, 0.02), "calca": (0.55, 0.5, 0.32),
                  "chinelo": (0.08, 0.3, 0.85), "chinelo_tira": (0.97, 0.97, 0.95)},
    },
    "social": {
        "descricao": "Camisa social azul-clara com colarinho e gravata vermelha, calça grafite, sapato marrom: "
                     "trabalho e home office.",
        "manga": "longa", "perna": "calca", "gola": "colarinho", "calcado": "sapato", "extras": ["botoes", "gravata"],
        "cores": {"moletom": (0.72, 0.85, 1.0), "moletom_escuro": (0.62, 0.76, 0.95), "calca": (0.14, 0.15, 0.19),
                  "sapato": (0.28, 0.13, 0.05), "gravata": (0.8, 0.08, 0.1)},
    },
}

# Camada por cima de qualquer figurino (cozinha)
AVENTAL = {"descricao": "Avental xadrez vermelho e branco com alças, por cima de qualquer figurino.",
           "cores": {"avental_a": (0.85, 0.1, 0.1), "avental_b": (0.97, 0.95, 0.92), "avental_tira": (0.85, 0.1, 0.1)}}

CAMPOS = {"manga": {"longa", "curta"}, "perna": {"calca", "bermuda"},
          "gola": {"capuz", "redonda", "colarinho", "careca"}, "calcado": {"tenis", "meias", "chinelo", "sapato"}}
EXTRAS = {"bolso", "botoes", "gravata"}


def ficha(nome):
    """Figurino por nome (KeyError com a lista, se não existir)."""
    if nome not in FIGURINOS:
        raise KeyError(f"figurino '{nome}' não existe; opções: {', '.join(FIGURINOS)}")
    return FIGURINOS[nome]


def validar():
    """Lista de problemas (vazia = ok). Puro: usado pelos testes."""
    erros = []
    for nome, f in FIGURINOS.items():
        for campo, ok in CAMPOS.items():
            if f.get(campo) not in ok:
                erros.append(f"{nome}.{campo}={f.get(campo)!r}")
        for e in f.get("extras", []):
            if e not in EXTRAS:
                erros.append(f"{nome}.extras: {e}")
        for k, c in f.get("cores", {}).items():
            if len(c) != 3 or not all(0.0 <= v <= 1.0 for v in c):
                erros.append(f"{nome}.cores.{k}")
        if not f.get("descricao"):
            erros.append(f"{nome}.descricao")
    return erros


def resumo():
    """Seção 'figurinos' do catálogo."""
    out = {n: {k: v for k, v in f.items() if k != "cores"} for n, f in FIGURINOS.items()}
    out["+avental"] = {"descricao": AVENTAL["descricao"], "uso": "Personagem(..., avental=True)"}
    return out


# ------------------------------------------------------------------ materiais (bpy)
def vestir(M, nome, avental=False):
    """Coloca em M os materiais de roupa do figurino (mantém pele, olhos etc.). Devolve M."""
    from . import materiais as m
    f = ficha(nome)
    c = f["cores"]
    if nome == "pijama":
        M["moletom"] = m.mat_listrado("pijama", c["listra_a"], c["listra_b"], 16.0)
        M["calca"] = m.mat_listrado("pijama_calca", c["listra_a"], c["listra_b"], 16.0, eixo="X")
        M["moletom_escuro"] = m.principled("pijama_gola", c["moletom_escuro"], 0.7, sheen=0.4)
        M["meia"] = m.mat_tecido_xadrez("meia_pe", c["meia_a"], c["meia_b"], 40.0)
    else:
        M["moletom"] = m.bump_ruido(m.principled(f"{nome}_cima", c["moletom"], 0.8, sheen=0.3), 140, 0.12)
        M["moletom_escuro"] = m.bump_ruido(m.principled(f"{nome}_acab", c["moletom_escuro"], 0.8, sheen=0.3), 140, 0.12)
        M["calca"] = m.bump_ruido(m.principled(f"{nome}_baixo", c["calca"], 0.75), 220, 0.2)
    if "chinelo" in c:
        M["chinelo"] = m.principled("chinelo", c["chinelo"], 0.5)
        M["chinelo_tira"] = m.principled("chinelo_tira", c["chinelo_tira"], 0.45)
    if "sapato" in c:
        M["sapato"] = m.principled("sapato", c["sapato"], 0.3, coat=0.5)
    if "gravata" in c:
        M["gravata"] = m.principled("gravata", c["gravata"], 0.55, sheen=0.3)
    if nome == "social":
        M["cordao"] = m.principled("botao_camisa", (0.97, 0.97, 0.95), 0.35)
    if avental:
        a = AVENTAL["cores"]
        M["avental"] = m.mat_tecido_xadrez("avental", a["avental_a"], a["avental_b"], 18.0)
        M["avental_tira"] = m.principled("avental_tira", a["avental_tira"], 0.7)
    return M
