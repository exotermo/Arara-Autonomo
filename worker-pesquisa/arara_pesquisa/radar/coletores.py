"""Coletores de sinais de tendência (fontes oficiais e públicas). Cada um devolve linhas {termo, titulo, url, metricas}.

Os coletores de páginas de marketplace (Playwright) ficam em `marketplaces.py` e produzem produtos, não sinais.
"""
from datetime import datetime, timezone

from ..tendencias import fontes
from ..tendencias.filtro_compras import categorizar
from .nichos import NICHOS

FONTE_TRENDS = 'google_trends'
FONTE_YOUTUBE = 'youtube'


def _trafego(texto):
    """'200+' / '1 mil+' / '2 mi+' → número aproximado, ou None."""
    if not texto: return None
    t = texto.lower().replace('+', '').strip()
    try:
        if 'mil' in t: return int(float(t.replace('mil', '').replace(',', '.').strip() or 1) * 1_000)
        if 'mi' in t: return int(float(t.replace('mi', '').replace(',', '.').strip() or 1) * 1_000_000)
        return int(float(t.replace('.', '').replace(',', '.')))
    except ValueError:
        return None


def google_trends(now=None, fetch=None):
    """Em alta no Brasil. Só mantém termos ligados a compras, que é o que interessa ao Radar."""
    now = now or datetime.now(timezone.utc)
    linhas = []
    for posicao, item in enumerate(fontes.google_trends_rss(now, fetch=fetch), 1):
        if not categorizar(item['title']): continue
        linhas.append({'termo': item['title'][:200], 'titulo': item['title'][:400], 'url': None,
                       'metricas': {'posicao': posicao, 'trafego': _trafego(item.get('approx_traffic'))}})
    return linhas


def youtube(chave, consultas, dias=30, now=None, fetch=None):
    """Vídeos recentes mais vistos para cada consulta (a chave vem do ambiente; cota é do projeto Google)."""
    now = now or datetime.now(timezone.utc)
    kwargs = {'fetch': fetch} if fetch else {}
    linhas = []
    for consulta in consultas:
        for item in fontes.youtube_search(chave, consulta, dias, now, limit=10, **kwargs):
            linhas.append({'termo': consulta[:200], 'titulo': item['title'][:400], 'url': item.get('url'),
                           'metricas': {'posicao': item.get('rank'), 'views': item.get('views_total'), 'janela_dias': dias}})
    return linhas


def consultas_do_nicho(slug, limite=4):
    nome, termos = NICHOS[slug]
    return [f'{t} útil' for t in termos[:limite]]
