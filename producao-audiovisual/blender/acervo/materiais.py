"""Materiais dos ativos do acervo. `garantir(M, chave...)` cria só o que faltar em M
(o cenário pode ter criado antes, com o mesmo nome — então o visual não muda)."""
from estudio.materiais import (bump_ruido, emissivo, mat_assoalho, mat_azulejo, mat_ceu, mat_madeira, mat_ruido_cor,
                               mat_tecido_xadrez, principled, vidro)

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
    # marco 035: cozinha, escritório, estar, banheiro, garagem, parque
    "inox": lambda: principled("inox", (0.8, 0.8, 0.82), 0.3, metal=1.0),
    "eletro_branco": lambda: principled("eletro_branco", (0.95, 0.95, 0.94), 0.25, coat=0.5),
    "plastico_preto": lambda: principled("plastico_preto", (0.03, 0.03, 0.035), 0.35),
    "plastico_cinza": lambda: principled("plastico_cinza", (0.35, 0.36, 0.4), 0.4),
    "vidro_escuro": lambda: principled("vidro_escuro", (0.02, 0.02, 0.03), 0.05, coat=1.0),
    "tela_ligada": lambda: principled("tela_ligada", (0.05, 0.1, 0.2), 0.2, emit=1.5, emit_cor=(0.35, 0.6, 1.0)),
    "bancada_pedra": lambda: mat_ruido_cor("bancada_pedra", (0.2, 0.2, 0.22), (0.35, 0.34, 0.33), 40, 0.15, 0.05),
    "armario_cozinha": lambda: principled("armario_cozinha", (0.35, 0.72, 0.62), 0.45, coat=0.3),
    "azulejo_cozinha": lambda: mat_azulejo("azulejo_cozinha", (0.96, 0.95, 0.9), escala=6.0),
    "azulejo_banheiro": lambda: mat_azulejo("azulejo_banheiro", (0.55, 0.8, 0.9), escala=5.0),
    "parede_cozinha": lambda: bump_ruido(principled("parede_cozinha", (1.0, 0.86, 0.55), 0.9), 18, 0.08),
    "parede_escritorio": lambda: bump_ruido(principled("parede_escritorio", (0.7, 0.82, 0.75), 0.9), 18, 0.08),
    "parede_banheiro": lambda: bump_ruido(principled("parede_banheiro", (0.95, 0.95, 0.97), 0.9), 18, 0.08),
    "piso_ceramica": lambda: mat_azulejo("piso_ceramica", (0.85, 0.8, 0.72), (0.6, 0.55, 0.5), 3.0, 0.4, "XY"),
    "assoalho": lambda: mat_assoalho(),
    "cimento": lambda: mat_ruido_cor("cimento", (0.55, 0.55, 0.53), (0.42, 0.42, 0.41), 9, 0.85, 0.15),
    "bloco_parede": lambda: mat_ruido_cor("bloco_parede", (0.75, 0.74, 0.7), (0.62, 0.6, 0.57), 5, 0.9, 0.1),
    "portao": lambda: principled("portao", (0.75, 0.77, 0.8), 0.4, metal=0.6),
    "grama": lambda: mat_ruido_cor("grama", (0.2, 0.55, 0.15), (0.32, 0.68, 0.2), 4, 0.9, 0.3),
    "caminho": lambda: mat_ruido_cor("caminho", (0.72, 0.52, 0.3), (0.6, 0.42, 0.24), 12, 0.95, 0.2),
    "casca": lambda: mat_ruido_cor("casca", (0.35, 0.22, 0.12), (0.25, 0.15, 0.08), 20, 0.9, 0.4),
    "folhagem": lambda: mat_ruido_cor("folhagem", (0.15, 0.5, 0.15), (0.3, 0.65, 0.2), 9, 0.7, 0.3),
    "morro_longe": lambda: principled("morro_longe", (0.45, 0.65, 0.45), 0.9),
    "ceu": lambda: mat_ceu(),
    "estofado": lambda: bump_ruido(principled("estofado", (0.2, 0.45, 0.75), 0.85, sheen=0.5), 150, 0.12),
    "almofada": lambda: bump_ruido(principled("almofada", (1.0, 0.7, 0.2), 0.85, sheen=0.5), 150, 0.12),
    "madeira_clara": lambda: mat_madeira("madeira_clara", (0.82, 0.62, 0.38), (0.62, 0.42, 0.22), 0.4, 6, coat=0.3),
    "carro_pintura": lambda: principled("carro_pintura", (0.85, 0.12, 0.1), 0.25, coat=1.0),
    "pneu": lambda: principled("pneu", (0.04, 0.04, 0.045), 0.8),
    "farol": lambda: principled("farol", (1.0, 0.95, 0.8), 0.1, emit=1.5, emit_cor=(1.0, 0.95, 0.8)),
    "toalha": lambda: bump_ruido(principled("toalha", (0.95, 0.45, 0.55), 0.95, sheen=0.6), 200, 0.2),
    "porcelana": lambda: principled("porcelana", (0.97, 0.97, 0.97), 0.12, coat=0.8),
    "espelho": lambda: principled("espelho", (0.9, 0.92, 0.95), 0.02, metal=1.0),
    "fruta_vermelha": lambda: principled("fruta_vermelha", (0.85, 0.08, 0.06), 0.3, coat=0.5),
    "fruta_amarela": lambda: principled("fruta_amarela", (1.0, 0.8, 0.1), 0.4),
    "fruta_laranja": lambda: principled("fruta_laranja", (1.0, 0.45, 0.05), 0.5),
    "papelao": lambda: bump_ruido(principled("papelao", (0.7, 0.5, 0.3), 0.85), 60, 0.1),
    "ferro_pintado": lambda: principled("ferro_pintado", (0.12, 0.2, 0.15), 0.45, metal=0.5),
    "flor_rosa": lambda: principled("flor_rosa", (1.0, 0.35, 0.6), 0.5),
    "flor_amarela": lambda: principled("flor_amarela", (1.0, 0.85, 0.15), 0.5),
    "galao_vermelho": lambda: principled("galao_vermelho", (0.8, 0.1, 0.05), 0.4),
    "ferramenta_cabo": lambda: principled("ferramenta_cabo", (0.95, 0.6, 0.05), 0.4),
}


def garantir(M, *chaves):
    for k in chaves:
        if k not in M:
            if k not in FABRICAS:
                raise KeyError(f"material sem fábrica no acervo: {k}")
            M[k] = FABRICAS[k]()
    return M
