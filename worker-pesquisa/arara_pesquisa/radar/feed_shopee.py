"""Feed de produto da Shopee (portal de afiliados > Criativo > Feed de produto): CSV oficial, atualizado todo dia.

Colunas usadas: itemid, title, price/sale_price, item_rating, shop_rating, like, condition, cb_option, image_link, product_link.
O feed não traz vendas nem comissão: `like` (curtidas) entra como proxy de popularidade. O link de download é ligado à conta
(segredo, fica no .env). O arquivo é lido em streaming (200 MB) e só ficam os melhores candidatos de cada nicho.
"""
import csv
import heapq
import io
import re
import urllib.request

from .nichos import NICHOS, classificar_nicho, riscos

URL_PRODUTO = re.compile(r'https://shopee\.com\.br/product/(\d{1,20})/(\d{1,20})')


def ler_linhas(url, abrir=urllib.request.urlopen, timeout=120):
    """Gera as linhas do CSV (dict). O download redireciona para um endereço assinado; nada disso é registrado em log."""
    with abrir(urllib.request.Request(url, headers={'Accept': '*/*'}), timeout=timeout) as r:
        yield from csv.DictReader(io.TextIOWrapper(r, encoding='utf-8-sig', newline=''))


def _f(v):
    try: return float(str(v).replace(',', '.'))
    except (TypeError, ValueError): return None


def bruto(linha):
    """Linha do feed -> produto bruto, ou None se não servir (usado, importado, sem nota, preço fora da faixa, risco)."""
    m = URL_PRODUTO.fullmatch((linha.get('product_link') or '').strip())
    titulo = (linha.get('title') or '').strip()
    preco, nota, loja = _f(linha.get('sale_price')) or _f(linha.get('price')), _f(linha.get('item_rating')), _f(linha.get('shop_rating'))
    if not m or len(titulo) < 6 or preco is None or not (15 <= preco <= 300): return None
    if (linha.get('condition') or '').lower() != 'new' or (linha.get('cb_option') or '') != 'Non-Cross border': return None
    if nota is None or nota < 4.6 or loja is None or loja < 4.5 or riscos(titulo): return None
    curtidas = _f(linha.get('like'))
    imagem = linha.get('image_link') if (linha.get('image_link') or '').startswith('https://') else None
    return {'nome': titulo[:200], 'url': f'https://shopee.com.br/product/{m.group(1)}/{m.group(2)}', 'preco': preco, 'avaliacao': nota,
            'curtidas': int(curtidas) if curtidas and curtidas >= 0 else 0, 'imagem': imagem, 'avaliacoes_qtd': None}


def melhores_por_nicho(linhas, por_nicho=100):
    """{nicho: [produtos]} com os `por_nicho` mais curtidos de cada nicho (nicho só por regra de palavra-chave no título)."""
    heaps = {}
    for i, linha in enumerate(linhas):
        p = bruto(linha)
        if not p: continue
        nicho = classificar_nicho(p['nome'])
        if nicho not in NICHOS: continue
        h = heaps.setdefault(nicho, [])
        item = (p['curtidas'], -i, p)
        if len(h) < por_nicho: heapq.heappush(h, item)
        elif item > h[0]: heapq.heapreplace(h, item)
    out = {}
    for nicho, h in heaps.items():
        ordenados = sorted(h, reverse=True)
        out[nicho] = [{**p, 'posicao': pos} for pos, (_, _, p) in enumerate(ordenados, 1)]
    return out
