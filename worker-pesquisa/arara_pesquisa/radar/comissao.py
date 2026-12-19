"""Comissão do produto: a informada pela fonte (API da Shopee, central do Mercado Livre) ou, na Amazon, a estimativa
pela tabela pública de Comissão Padrão Fixa por categoria (comissao_amazon.json; o departamento da coleta vira a categoria)."""
import json
from pathlib import Path

TABELA_AMAZON = json.loads((Path(__file__).with_name('comissao_amazon.json')).read_text(encoding='utf-8'))
FONTES_API = {'shopee_br'}            # coletor pela API oficial de afiliados
FONTES_CENTRAL = {'ml_afiliados', 'mercado_livre_br'}


def resolver(bruto, marketplace, fonte):
    """Devolve (pct, origem) com origem API | CENTRAL | TABELA, ou (None, None) quando não se sabe."""
    pct = bruto.get('comissao_pct')
    if pct is not None:
        return pct, ('CENTRAL' if marketplace == 'MERCADO_LIVRE' else 'API')
    if marketplace == 'AMAZON':
        dep = bruto.get('departamento')
        return TABELA_AMAZON['por_departamento'].get(dep, TABELA_AMAZON['outros']), 'TABELA'
    return None, None
