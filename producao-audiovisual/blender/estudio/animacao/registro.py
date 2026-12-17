"""Registro das ações (para a seção "acoes" do catálogo). Sem bpy."""
ACOES = {}


def acao(nome, modulo, descricao, duracao=None, params=None, partes=(), desloca=False, sinonimos=()):
    """Decorador: registra a função com uma linha de descrição e a duração típica (s).

    partes: o que a ação move de fato (raiz, pernas, bracos, coluna, cabeca). desloca=True: o corpo sai do lugar
    (a raiz percorre um caminho). sinonimos: palavras de uma `acao` de beat que pedem esta ação; o gateway de cena usa
    para indicar a ação certa e a esteira para reprovar o boneco parado (CORPO_PARADO)."""
    def deco(fn):
        ACOES[nome] = {"nome": nome, "modulo": modulo, "descricao": descricao,
                       "duracao_tipica_s": duracao, "params": params or {}, "partes": list(partes),
                       "desloca": bool(desloca), "sinonimos": list(sinonimos), "fn": fn}
        return fn
    return deco


def resumo():
    return [{k: v for k, v in a.items() if k != "fn"} for a in sorted(ACOES.values(), key=lambda a: (a["modulo"], a["nome"]))]
