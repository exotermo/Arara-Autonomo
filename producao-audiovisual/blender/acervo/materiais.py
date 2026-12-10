"""Materiais dos ativos do acervo. `garantir(M, chave...)` cria só o que faltar em M
(o cenário pode ter criado antes, com o mesmo nome — então o visual não muda)."""
from estudio.materiais import bump_ruido, emissivo, mat_madeira, mat_tecido_xadrez, principled, vidro

FABRICAS = {
    # móveis
    "madeira_cama": lambda: mat_madeira("madeira_cama", (0.62, 0.32, 0.12), (0.36, 0.16, 0.05), 0.3, 10, coat=0.5),
    "mesa": lambda: mat_madeira("mesa", (0.55, 0.2, 0.07), (0.3, 0.09, 0.03), 0.25, 9, coat=0.6),
    "mesa_perna": lambda: mat_madeira("mesa_perna", (0.45, 0.16, 0.05), (0.26, 0.08, 0.025), 0.4, 14, 0.2),
    "colchao": lambda: bump_ruido(principled("colchao", (0.96, 0.95, 0.92), 0.7, sheen=0.4), 90, 0.1),
    "lencol": lambda: bump_ruido(principled("lencol", (0.75, 0.88, 1.0), 0.75, sheen=0.5), 120, 0.12),
    "metal": lambda: principled("metal", (0.85, 0.85, 0.88), 0.25, metal=1.0),
    "branco_tinta": lambda: principled("branco_tinta", (0.95, 0.93, 0.88), 0.45),
    # têxteis
    "fronha": lambda: bump_ruido(principled("fronha", (1.0, 0.92, 0.6), 0.75, sheen=0.5), 120, 0.1),
    "cobertor": lambda: mat_tecido_xadrez("cobertor", (0.95, 0.35, 0.25), (1.0, 0.78, 0.3), 5.0),
    "tapete": lambda: mat_tecido_xadrez("tapete", (0.2, 0.7, 0.6), (0.1, 0.5, 0.45), 9.0, rough=0.95),
    "meia": lambda: mat_tecido_xadrez("meia_chao", (0.95, 0.85, 0.2), (0.3, 0.3, 0.8), 40.0),
    # decoração
    "abajur_cupula": lambda: principled("abajur_cupula", (1.0, 0.75, 0.4), 0.7, emit=2.5, emit_cor=(1.0, 0.65, 0.3)),
    "abajur_base": lambda: principled("abajur_base", (0.1, 0.55, 0.5), 0.3, coat=0.6),
    "livro_q1": lambda: principled("livro_q1", (0.85, 0.15, 0.25), 0.6),
    "livro_q2": lambda: principled("livro_q2", (0.15, 0.6, 0.85), 0.6),
    "planta_q": lambda: principled("planta_q", (0.12, 0.58, 0.25), 0.55),
    "vaso_q": lambda: principled("vaso_q", (0.88, 0.4, 0.25), 0.5),
    "planta": lambda: principled("planta", (0.12, 0.58, 0.25), 0.55),
    "vaso": lambda: principled("vaso", (0.88, 0.4, 0.25), 0.5),
    "ceu_noite": lambda: emissivo("ceu_noite", (0.05, 0.1, 0.32), 1.0),
    "lua": lambda: emissivo("lua", (1.0, 0.95, 0.75), 8.0),
    # utensílios
    "ceramica": lambda: principled("ceramica", (0.95, 0.95, 0.92), 0.2, coat=0.8),
    "ceramica_cor": lambda: principled("ceramica_cor", (0.95, 0.45, 0.2), 0.25, coat=0.8),
    "vidro_copo": lambda: vidro("vidro_copo"),
}


def garantir(M, *chaves):
    for k in chaves:
        if k not in M:
            if k not in FABRICAS:
                raise KeyError(f"material sem fábrica no acervo: {k}")
            M[k] = FABRICAS[k]()
    return M
