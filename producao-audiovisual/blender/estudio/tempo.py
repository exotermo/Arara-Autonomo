"""Relógio do episódio amarrado às palavras da narração (palavras.json).

palavras.json vem de esteira/narracao.py: {"duracao": s, "palavras": [{"palavra", "inicio", "fim"}]}.
"""
import json
from pathlib import Path


def _norm(p):
    return p.strip(".,!?…;:\"'()").lower()


class Tempo:
    def __init__(self, palavras_json, atraso=0.35, cauda=0.75, fps=24, extra=0.0):
        dados = json.loads(Path(palavras_json).read_text())
        self.palavras = dados["palavras"]
        self.duracao_fala = dados["duracao"]
        self.atraso, self.cauda, self.fps = atraso, cauda, fps
        self.total = round((atraso + self.duracao_fala + cauda + extra) * fps)
        self.fim = self.total / fps

    def W(self, palavra, n=0, borda="inicio"):
        """Instante (s, no vídeo) da n-ésima ocorrência de uma palavra."""
        achadas = [p for p in self.palavras if _norm(p["palavra"]) == _norm(palavra)]
        if not achadas:
            raise KeyError(f"palavra '{palavra}' não está na narração")
        return achadas[n][borda] + self.atraso

    def F(self, seg):
        """Segundos do vídeo -> quadro (o quadro 1 começa em 0 s)."""
        return 1 + round(seg * self.fps)

    def S(self, quadro):
        return (quadro - 1) / self.fps
