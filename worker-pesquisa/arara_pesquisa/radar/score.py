"""Score determinístico de 0 a 100 para um produto candidato. Cada parte fica no detalhe para o painel explicar o porquê.

Os números vêm só dos coletores (ranking, preço, avaliações, vendas, comissão); o Lumi entra apenas com a nota de
adequação a vídeo (1 a 5) dada a partir do título.
"""
import json
import math
from pathlib import Path

PESOS = json.loads((Path(__file__).with_name('pesos.json')).read_text(encoding='utf-8'))


def _clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def demanda(sinais):
    """sinais: lista de {fonte, posicao?, views?, trafego?}. Mais fontes distintas e sinais fortes sobem a nota (0 a 1)."""
    if not sinais: return 0.0
    fontes = {s.get('fonte') for s in sinais if s.get('fonte')}
    base = _clamp(len(fontes) / 3)
    forca = 0.0
    for s in sinais:
        if s.get('posicao'): forca = max(forca, _clamp(1 - (s['posicao'] - 1) / 20))
        if s.get('views'): forca = max(forca, _clamp(math.log10(max(s['views'], 1)) / 7))
        if s.get('trafego'): forca = max(forca, _clamp(math.log10(max(s['trafego'], 1)) / 6))
    return _clamp(0.5 * base + 0.5 * forca)


def prova_social(avaliacao, vendas):
    if avaliacao is None and vendas is None: return 0.0
    nota = 0.0 if avaliacao is None else _clamp((avaliacao - 3.5) / 1.3)
    volume = 0.0 if not vendas else _clamp(math.log10(vendas + 1) / 4)
    return _clamp(0.5 * nota + 0.5 * volume)


def faixa_preco(preco):
    if preco is None: return 0.5
    (i0, i1), (l0, l1) = PESOS['preco_ideal'], PESOS['preco_limite']
    if i0 <= preco <= i1: return 1.0
    if preco < l0 or preco > l1: return 0.0
    if preco < i0: return (preco - l0) / (i0 - l0)
    return (l1 - preco) / (l1 - i1)


def comissao(pct, estimada=False):
    """0 a 1. Comissão estimada pela tabela (Amazon) pesa menos: fica mais perto do neutro que a informada pela fonte."""
    if pct is None: return PESOS['comissao_desconhecida']
    c = _clamp(pct / PESOS['comissao_referencia_pct'])
    if estimada:
        neutro = PESOS['comissao_desconhecida']
        c = neutro + (c - neutro) * PESOS['comissao_estimada_fator']
    return c


def pontuar(produto, sinais=(), nota_video=None, riscos=(), saturacao=0.0, desempenho=None):
    """produto: {preco, avaliacao, vendas, comissao_pct}. nota_video: 1 a 5 ou None. saturacao: 0 a 1 (muitos vídeos já cobrem).
    desempenho: {nota 0 a 1, videos, viewsMedia} dos vídeos já publicados no nicho (marco 110), ou None quando ainda não há dado:
    soma ou tira até desempenho_max/2 pontos em torno do neutro 0,5."""
    partes = {
        'demanda': round(PESOS['demanda_max'] * demanda(list(sinais)), 1),
        'prova_social': round(PESOS['prova_social_max'] * prova_social(produto.get('avaliacao'), produto.get('vendas')), 1),
        'preco': round(PESOS['preco_max'] * faixa_preco(produto.get('preco')), 1),
        'comissao': round(PESOS['comissao_max'] * comissao(produto.get('comissao_pct'), produto.get('comissao_origem') == 'TABELA'), 1),
        'video': round(PESOS['video_max'] * (0.5 if nota_video is None else _clamp((nota_video - 1) / 4)), 1),
    }
    partes['saturacao'] = -round(PESOS['saturacao_penalidade_max'] * _clamp(saturacao), 1)
    if desempenho and desempenho.get('nota') is not None:
        partes['desempenho'] = round(PESOS['desempenho_max'] * (_clamp(desempenho['nota']) - 0.5), 1)
    total = sum(partes.values())
    detalhe = {**partes, 'riscos': list(riscos), 'nota_video': nota_video}
    if produto.get('comissao_origem'):
        detalhe['comissao_origem'] = produto['comissao_origem']
    if 'desempenho' in partes:
        detalhe['desempenho_origem'] = (f"{desempenho.get('videos', 0)} vídeo(s) publicados no nicho, "
                                        f"média de {desempenho.get('viewsMedia', 0)} views")
    if riscos and PESOS['risco_zera']:
        detalhe['motivo_zero'] = 'categoria de risco: ' + ', '.join(riscos)
        return 0.0, detalhe
    return round(_clamp(total, 0, 100), 1), detalhe
