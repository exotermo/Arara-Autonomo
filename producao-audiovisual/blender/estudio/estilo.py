"""Constantes de estilo da série (aplicadas pelo código; explicadas em producao-audiovisual/BIBLIA.md).

Sem bpy: pode ser importado nos testes. Tempos em QUADROS a 24 fps, salvo indicação.
"""
FPS = 24

# timing das ações (biblioteca estudio.animacao)
TIMING = {
    "antecipacao": 4,      # quadros de preparação no sentido contrário
    "acao": 5,             # quadros do movimento principal
    "exagero": 0.12,       # overshoot (fração do movimento) antes de assentar
    "assentamento": 5,     # quadros para assentar depois do exagero
    "hold": 8,             # pose mantida mínima (legibilidade)
    "retorno": 6,          # quadros para voltar à pose de partida
}

# câmera
LENTES = {"geral": 26, "medio": 35, "close": 50, "produto": 50, "detalhe": 60}
ALTURA_OLHOS = 1.45        # m: câmera "normal" na altura dos olhos do protagonista
TREMOR = {"leve": dict(intensidade=0.006, velocidade=1.0, rotacao=0.01),
          "climax": dict(intensidade=0.03, velocidade=3.0, rotacao=0.05),
          "impacto": dict(intensidade=0.012, velocidade=3.0, rotacao=0.03)}

# vida automática (animacao.base)
PISCADA = {"intervalo": (2.0, 5.0), "fecha": 2, "abre": 3, "olho_fechado_acima": -20.0}
RESPIRACAO = {"periodo": 3.4, "amplitude": 0.012, "agitada_periodo": 1.3}
MICROSACADA = {"intervalo": (0.6, 1.6), "amplitude": 2.5}

# fala (visemas)
FALA = {"min_quadros": 2, "pausa_fecha": 0.14, "pesos": {"A": 1.0, "E": 0.8, "I": 0.7, "O": 0.9, "U": 0.8,
                                                         "M": 1.0, "F": 0.8}}

# caminhada
ANDAR = {"passo": 0.42, "tempo_passo": 0.5, "altura_pe": 0.07, "balanco": 0.018, "braco": 0.12,
         "torcao": 7.0, "fechar": 0.6}

# legendas (mesmo padrão da esteira)
LEGENDA_BASE_FRAC = 0.80


def q(n, fps=FPS):
    """Quadros -> segundos."""
    return n / fps
