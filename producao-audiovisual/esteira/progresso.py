"""Progresso da produção para o WhatsApp: peso de cada etapa no total, barra de texto e o arquivo que a esteira
grava para o worker repassar à API (POST /production-packages/{id}/progress).

A API deduplica por pacote, versão, etapa e faixa (0 a 4) e limita as mensagens por pacote; aqui só montamos o texto.
"""
import json
import os
import time
from pathlib import Path

# (início, fim) da etapa no total, em %
FAIXAS = {
    "cena": (0, 27),          # gateway: o Claude escreve a cena (a parte demorada e sem medida interna)
    "conferencia": (27, 30),  # gateway: o teste independente confere a cena (narração, legendas e quadros de prova)
    "teste": (30, 34),        # gateway: --teste independente aprovado
    "narracao": (34, 38),
    "trilha": (38, 39),
    "legendas": (39, 40),
    "render": (40, 92),
    "montagem": (92, 96),
    "verificacao": (96, 99),
    "previa": (100, 100),
}
ROTULOS = {
    "cena": "Claude escrevendo a cena",
    "conferencia": "Conferindo a cena no teste",
    "teste": "Cena aprovada no teste",
    "narracao": "Narração e legendas",
    "trilha": "Trilha",
    "legendas": "Legendas",
    "render": "Render",
    "montagem": "Montagem",
    "verificacao": "Verificação final",
    "previa": "Prévia a caminho",
}
# Etapas que viram mensagem (as rápidas ficam de fora para não inundar o WhatsApp)
AVISAR = {"cena", "teste", "narracao", "render", "montagem", "verificacao"}
ARQUIVO = "progresso.json"


def pct(etapa, fracao=0.0):
    a, b = FAIXAS[etapa]
    return int(round(a + (b - a) * min(1.0, max(0.0, fracao))))


def faixa(fracao):
    """0 a 4: no render, uma mensagem por quarto concluído; nas outras etapas só a 0."""
    return min(4, int(min(1.0, max(0.0, fracao)) * 4))


def barra(p, n=10):
    cheios = min(n, max(0, int(round(p / 100 * n))))
    return "▓" * cheios + "░" * (n - cheios)


def texto(etapa, fracao=0.0, detalhe="", titulo=""):
    p = pct(etapa, fracao)
    partes = [f"{barra(p)} {p}%", ROTULOS[etapa] + (f" ({detalhe})" if detalhe else "")]
    if titulo:
        partes.append(titulo)
    return "🎬 " + " · ".join(partes)


def evento(etapa, fracao=0.0, detalhe="", titulo=""):
    """Corpo do POST de progresso."""
    return {"etapa": etapa, "pct": pct(etapa, fracao), "faixa": faixa(fracao),
            "texto": texto(etapa, fracao, detalhe, titulo)[:400]}


def gravar(saida, etapa, fracao=0.0, detalhe=""):
    """A esteira grava o estado atual em <saida>/progresso.json (escrita atômica); o worker lê e repassa.
    Nunca levanta: progresso não pode derrubar a produção."""
    try:
        dest = Path(saida) / ARQUIVO
        tmp = dest.with_suffix(".tmp")
        tmp.write_text(json.dumps({"etapa": etapa, "fracao": round(float(fracao), 3), "detalhe": detalhe,
                                   "em": time.time()}, ensure_ascii=False))
        os.replace(tmp, dest)
    except OSError:
        pass


def ler(saida):
    try:
        return json.loads((Path(saida) / ARQUIVO).read_text())
    except (OSError, ValueError):
        return None


class Repassador:
    """Do lado do worker: lê progresso.json e manda à API o que é novo (etapa avisável e faixa ainda não enviada).
    `enviar(corpo)` é a chamada à API; erros são engolidos (só log)."""

    def __init__(self, saida, enviar, titulo="", log=print, intervalo=10.0, relogio=time.time):
        self.saida, self.enviar, self.titulo, self.log = saida, enviar, titulo, log
        self.enviados = set()
        self.intervalo, self.relogio, self.ultimo = intervalo, relogio, (None, 0.0)

    def batimento(self, e):
        """Atualiza só o painel (silencioso: nada vai ao WhatsApp) quando a etapa ou o avanço mudou, no máximo a cada `intervalo` s."""
        if e.get("etapa") not in FAIXAS: return
        corpo = evento(e["etapa"], e.get("fracao", 0.0), e.get("detalhe", ""), self.titulo)
        corpo["silencioso"] = True
        anterior, quando = self.ultimo
        if (anterior is not None and anterior["texto"] == corpo["texto"]) or self.relogio() - quando < self.intervalo: return
        self.ultimo = (corpo, self.relogio())
        try:
            self.enviar(corpo)
        except Exception as ex:  # noqa: BLE001
            self.log(f"  batimento não enviado ({ex})")

    def verificar(self):
        e = ler(self.saida)
        if e: self.batimento(e)
        if not e or e.get("etapa") not in AVISAR:
            return None
        corpo = evento(e["etapa"], e.get("fracao", 0.0), e.get("detalhe", ""), self.titulo)
        chave = (corpo["etapa"], corpo["faixa"])
        if chave in self.enviados or (corpo["etapa"] == "render" and corpo["faixa"] in (0, 4)):
            return None                                   # render: só 25/50/75 (0 e 100 são as etapas vizinhas)
        self.enviados.add(chave)
        try:
            self.enviar(corpo)
        except Exception as ex:  # noqa: BLE001  (progresso é enfeite: nunca derruba o render)
            self.log(f"  progresso não enviado ({ex})")
        return corpo
