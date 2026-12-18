"""Cenários do 2D papel e qual usar para cada cenário do 3D (sem bpy: o gateway importa)."""
CENARIOS = ("quarto", "cozinha", "fachada")
NOMES_3D = {"quarto": "quarto", "sala": "quarto", "escritorio": "quarto", "banheiro": "quarto",
            "cozinha": "cozinha", "parque": "fachada", "garagem": "fachada", "fachada": "fachada"}


def escolher(nome):
    return NOMES_3D.get(nome or "", "quarto")
