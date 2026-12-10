"""Estúdio: componentes Blender reutilizáveis extraídos da animação v3.

Uso dentro de um script de cena (rodando no Python do Blender):

    import sys; sys.path.insert(0, "<repo>/producao-audiovisual/blender")
    from estudio import base, materiais, personagem, camera, luzes, tempo, render

Os módulos não guardam estado global além da cena ativa do Blender; cada
episódio cria seus objetos chamando as funções na ordem que quiser.
"""
