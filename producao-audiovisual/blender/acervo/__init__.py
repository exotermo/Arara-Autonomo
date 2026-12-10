"""Acervo de ativos procedurais reutilizáveis (móveis, decoração, eletrônicos, utensílios, têxteis, cômodos).

Cada ativo é uma função registrada com @ativo(...). Convenção:
  * origem no centro da BASE do objeto (z = 0 é o chão/apoio), frente para −Y;
  * constrói em torno da origem; `construir()` agrupa tudo sob um empty `ativo_<nome>`
    e só então posiciona/gira o grupo (por isso o ativo não precisa saber onde vai ficar);
  * materiais via `acervo.materiais.garantir(M, ...)`: reaproveita o que já existir em M;
  * âncoras = pontos locais úteis para empilhar ("tampo", "colchao"...). Ver `montar_cenario`.

Uso típico (no Blender, com producao-audiovisual/blender no sys.path):

    from acervo import construir, montar_cenario
    cama = construir("cama_solteiro", M, pos=(-0.5, 0.15, 0))
    objs = montar_cenario({"comodo": {"ativo": "quarto_noite"},
                           "objetos": [{"ativo": "criado_mudo", "nome": "criado", "pos": [0.32, 1.02, 0]},
                                       {"ativo": "abajur", "sobre": "criado.tampo", "deslocar": [0.07, 0.03, 0]}]}, M)

O índice legível (sem abrir código) fica em `acervo/catalogo.json`, gerado por `acervo/catalogo.py`.
"""
from .registro import REGISTRO, ancora, ativo, construir, montar_cenario  # noqa: F401
from . import comodo, decoracao, eletronicos, moveis, textil, utensilios  # noqa: F401  (registram os ativos)
from . import banheiro, cozinha, escritorio, estar, garagem, parque  # noqa: F401  (marco 035)
