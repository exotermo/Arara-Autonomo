"""Cômodos (casca do cenário: piso, paredes, janela, céu, rodapé). Origem = origem do mundo."""
from .registro import ativo


@ativo("quarto_noite", "comodo", "Quarto à noite: piso de tacos, parede do fundo (y=1,25) com janela, céu, lua e "
       "estrelas, cortinas roxas, parede lateral esquerda (x=-1,75) com tomada a 0,30 m, rodapés. Sem móveis.",
       (8.0, 4.0, 4.0), ancoras={"tomada": (-1.749, 0.55, 0.30), "parede_fundo": (0, 1.25, 0), "parede_esq": (-1.75, 0, 0)})
def quarto_noite(M):
    from estudio import cenario_quarto as Q
    Q.materiais_quarto(M)
    Q.casca_quarto(M)


@ativo("sala_dia", "comodo", "Sala diurna da v3: parede laranja (y=1,6) com lambri, janela com morros, prateleira com "
       "livros e vasinho, quadro, vaso de chão. Sem mesa (use o ativo 'mesa').", (10.0, 5.0, 4.0),
       ancoras={"parede_fundo": (0, 1.6, 0)})
def sala_dia(M):
    from estudio import cenario_sala
    from .materiais import garantir
    garantir(M, "branco_tinta")
    cenario_sala.sala(M, mesa=False)
