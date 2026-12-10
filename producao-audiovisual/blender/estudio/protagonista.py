"""Protagonista da série: o boneco do episódio 01 com identidade travada.

    from estudio.protagonista import Protagonista
    M = Protagonista.paleta("social")                 # materiais base + figurino
    p = Protagonista(M, T, figurino="social")         # rig completo sempre
    p = Protagonista(M, T, figurino="camiseta_bermuda", avental=True, raiz=(0.4, 0.2, 0))

O episódio escolhe figurino, avental, posição e animação. Não muda rosto, proporções, pele,
cabelo nem olhos: tudo isso vem de IDENTIDADE (fonte também de elenco/protagonista.md e da
ficha gerada por elenco/ficha.py).
"""
from .personagem import Personagem

IDENTIDADE = {
    "nome": "protagonista",                       # sem nome fixo: cada episódio usa um apelido
    "apelidos": "elenco/apelidos.json",           # lista aprovada, com artigo e pronúncia
    "altura_m": 1.69,                             # pés (z=0 da raiz) ao topo do cabelo
    "cores_lineares": {"pele": (0.85, 0.44, 0.25), "cabelo": (0.13, 0.06, 0.035), "iris": (0.25, 0.55, 0.12),
                       "bochecha": (1.0, 0.45, 0.42)},
    "proporcoes": {"cabeca_raio_xyz_m": [Personagem.RX, Personagem.RY, Personagem.RZ],
                   "olho_raio_m": Personagem.OLHO_R, "ombro_altura_no_quadril_m": Personagem.OMBRO,
                   "braco_m": Personagem.L_BRACO, "antebraco_m": Personagem.L_ANTE, "mao_m": Personagem.L_MAO,
                   "quadril_altura_m": Personagem.QUADRIL_Z},
    "figurino_padrao": "moletom",
    "tracos": ["cabeça grande (~1/4 da altura)", "olhos grandes com pálpebra animável", "4 mechas de cabelo na testa",
               "bochechas rosadas", "boca recortada com dentes e língua", "4 dedos + polegar"],
}


class Protagonista(Personagem):
    @staticmethod
    def paleta(figurino=None, avental=False):
        """Materiais base (com as cores da identidade) já vestidos com o figurino."""
        from . import figurinos, materiais
        figurino = figurino or IDENTIDADE["figurino_padrao"]
        c = IDENTIDADE["cores_lineares"]
        M = materiais.paleta({"pele": c["pele"], "cabelo": c["cabelo"], "iris": c["iris"]})
        figurinos.vestir(M, figurino, avental)
        M["_figurino"] = figurino
        return M

    def __init__(self, M, tempo, figurino=None, avental=False, raiz=(0.0, 0.0, 0.0), nome="protagonista"):
        figurino = figurino or IDENTIDADE["figurino_padrao"]
        super().__init__(M, tempo, raiz=raiz, nome=nome, figurino=figurino, avental=avental, rig="completo")
