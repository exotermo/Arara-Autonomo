"""Importa produtos da página "Central de afiliados" do Mercado Livre salva à mão pelo usuário (Ctrl+S), sem automação.

A página embute os cartões como JSON ("polycards"): título, preço, avaliação, vendas e o percentual de ganho do afiliado.
O arquivo salvo pode conter dados da conta; só os cartões são lidos, nada mais é guardado ou impresso.
"""
import json
import re
from urllib.parse import urlsplit

from .nichos import riscos

HOSTS = {'www.mercadolivre.com.br', 'produto.mercadolivre.com.br'}


def _cartoes(texto):
    """Todos os objetos das listas "polycards":[...] da página (a página pode ter mais de uma)."""
    dec, achados = json.JSONDecoder(), []
    for m in re.finditer(r'"polycards"\s*:\s*\[', texto):
        i = m.end() - 1
        try: lista, _ = dec.raw_decode(texto[i:])
        except ValueError: continue
        achados += [c for c in lista if isinstance(c, dict)]
    return achados


def _vendas(alt):
    m = re.search(r'(?:mais de\s*)?(\d+(?:[.,]\d+)?)\s*(mil|milh)', alt or '', re.I) or re.search(r'(?:mais de\s*)?(\d[\d.]*)\s*(?:produtos\s*)?vendidos', alt or '', re.I)
    if not m: return None
    n = float(m.group(1).replace('.', '').replace(',', '.')) if m.lastindex == 1 else float(m.group(1).replace(',', '.'))
    if m.lastindex and m.lastindex >= 2 and m.group(2): n *= 1000 if m.group(2).lower() == 'mil' else 1_000_000
    return int(n)


def _componente(cartao, tipo):
    return next((c.get(tipo) or {} for c in cartao.get('components', []) if c.get('type') == tipo), {})


def _url(meta):
    bruta = meta.get('url') or ''
    p = urlsplit(('https://' + bruta) if not bruta.startswith('http') else bruta)
    if p.scheme != 'https' or p.hostname not in HOSTS or not re.search(r'MLB-?\d{6,}', p.path): return None
    return f'https://{p.hostname}{p.path}'


def _reais(rotulo):
    """'1034 reais com 50 centavos' -> 1034.5; None se não for isso."""
    m = re.search(r'(\d[\d.]*)\s*reais?(?:\s*com\s*(\d+)\s*centavos?)?', rotulo or '', re.I)
    return float(m.group(1).replace('.', '')) + (int(m.group(2)) / 100 if m.group(2) else 0) if m else None


def ler_json(texto):
    """Arquivo arara-ml-*.json gerado pelo bookmarklet (scripts/bookmarklet-ml.txt) na página aberta no seu navegador."""
    try: dados = json.loads(texto)
    except ValueError: return []
    vistos, saida = set(), []
    for c in (dados.get('cartoes') or []) if isinstance(dados, dict) and dados.get('fonte') == 'ml-afiliados' else []:
        if not isinstance(c, dict): continue
        url, nome, txt = _url({'url': c.get('href')}), str(c.get('titulo') or '').strip(), str(c.get('txt') or '')
        atuais = [_reais(x) for x in (c.get('precos') or []) if isinstance(x, str) and not re.match(r'\s*(antes|de)\b', x, re.I)]
        preco = next((p for p in atuais if p), None)
        if preco is None:
            m = re.search(r'R\$\s*([\d.]+(?:,\d{2})?)\s*(?:\d+%|$|ou|em)?', txt.split('GANHOS')[-1]) or re.search(r'R\$\s*([\d.]+(?:,\d{2})?)', txt)
            preco = float(m.group(1).replace('.', '').replace(',', '.')) if m else None
        if not url or url in vistos or len(nome) < 6 or not preco or preco <= 0: continue
        ganho, nota = re.search(r'GANHOS\s*(\d+(?:[.,]\d+)?)\s*%', txt, re.I), re.search(r'(?<![\d.,])(\d[.,]\d)\s*\|', txt)
        img = c.get('img') if isinstance(c.get('img'), str) and urlsplit(c['img']).hostname and urlsplit(c['img']).hostname.endswith('mlstatic.com') and c['img'].startswith('https://') else None
        vistos.add(url)
        saida.append({'posicao': len(saida) + 1, 'nome': nome[:200], 'url': url, 'preco': float(preco), 'avaliacao': float(nota.group(1).replace(',', '.')) if nota else None,
                      'avaliacoes_qtd': None, 'vendas': _vendas(txt), 'comissao_pct': float(ganho.group(1).replace(',', '.')) if ganho else None,
                      'imagem': img, 'mais_vendido': 'MAIS VENDIDO' in txt.upper(), 'extra': False})
    return saida


def ler(texto, posicao_inicial=1):
    """Cartões da página -> produtos brutos do Radar (url única, sem repetição). Cartões sem título, preço ou link são ignorados."""
    if texto.lstrip().startswith('{"fonte"'): return ler_json(texto)
    vistos, saida = set(), []
    for c in _cartoes(texto):
        meta = c.get('metadata') or {}
        url, nome = _url(meta), (_componente(c, 'title').get('text') or '').strip()
        preco = ((_componente(c, 'price').get('current_price') or {}).get('value')) or (((meta.get('tracks') or {}).get('price') or {}).get('price'))
        if not url or url in vistos or len(nome) < 6 or not isinstance(preco, (int, float)) or preco <= 0: continue
        revisao = _componente(c, 'review_compacted'); alt = revisao.get('alt_text') or ''
        nota = re.search(r'(\d(?:[.,]\d)?)\s*de\s*5', alt)
        ganho = re.search(r'(\d+(?:[.,]\d+)?)\s*%', ((_componente(c, 'chip').get('pill') or {}).get('text')) or '')
        figura = (((c.get('pictures') or {}).get('pictures') or [{}])[0]).get('id')
        mais_vendido = any((x.get('highlight') or {}).get('text', '').upper() == 'MAIS VENDIDO' for x in c.get('components', []) if x.get('type') == 'highlight')
        vistos.add(url)
        saida.append({'posicao': len(saida) + posicao_inicial, 'nome': nome[:200], 'url': url, 'preco': float(preco),
                      'avaliacao': float(nota.group(1).replace(',', '.')) if nota else None, 'avaliacoes_qtd': None, 'vendas': _vendas(alt),
                      'comissao_pct': float(ganho.group(1).replace(',', '.')) if ganho else None,
                      'imagem': f'https://http2.mlstatic.com/D_NQ_NP_{figura}-F.webp' if figura and re.fullmatch(r'[\w-]{5,60}', figura) else None,
                      'mais_vendido': mais_vendido, 'extra': str(meta.get('extra_commission')).lower() == 'true'})
    return saida
