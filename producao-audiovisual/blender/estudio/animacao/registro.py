"""Registro das ações (para a seção "acoes" do catálogo). Sem bpy."""
ACOES = {}


def acao(nome, modulo, descricao, duracao=None, params=None):
    """Decorador: registra a função com uma linha de descrição e a duração típica (s)."""
    def deco(fn):
        ACOES[nome] = {"nome": nome, "modulo": modulo, "descricao": descricao,
                       "duracao_tipica_s": duracao, "params": params or {}, "fn": fn}
        return fn
    return deco


def resumo():
    return [{k: v for k, v in a.items() if k != "fn"} for a in sorted(ACOES.values(), key=lambda a: (a["modulo"], a["nome"]))]
