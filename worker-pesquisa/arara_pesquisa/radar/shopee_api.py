"""Shopee Affiliate Open API (GraphQL), o caminho oficial para ofertas, vendas e comissão real da Shopee BR.

Credenciais (AppID e Secret) vêm do portal de afiliados da Shopee, nunca do código: SHOPEE_APP_ID e SHOPEE_APP_SECRET no ambiente.
Assinatura e campos conforme descrição pública da API; NÃO foi testado contra a API real (faltavam credenciais em 15/12/2026).
Se a Shopee recusar a assinatura ou um campo, a mensagem de erro vem do servidor e o ajuste é local, em `assinar`/`CAMPOS`.
"""
import hashlib
import json
import re
import time
import urllib.error
import urllib.request

ENDPOINT = 'https://open-api.affiliate.shopee.com.br/graphql'
ORDEM_MAIS_VENDIDOS = 2     # ITEM_SOLD_DESC (1 relevância, 3/4 preço, 5 comissão)
CAMPOS = 'itemId shopId productName price priceMin priceMax sales ratingStar commissionRate imageUrl productLink shopName'


class ErroShopee(RuntimeError):
    """Falha da API oficial; a mensagem nunca leva o AppID, o Secret ou a assinatura."""


def assinar(app_id, segredo, corpo, agora=None):
    """Cabeçalho Authorization: SHA256 Credential=<app>, Timestamp=<s>, Signature=sha256(app+timestamp+corpo+segredo)."""
    ts = str(int(agora if agora is not None else time.time()))
    assinatura = hashlib.sha256((app_id + ts + corpo + segredo).encode()).hexdigest()
    return f'SHA256 Credential={app_id}, Timestamp={ts}, Signature={assinatura}'


def montar_corpo(palavra, pagina=1, limite=50, ordem=ORDEM_MAIS_VENDIDOS):
    consulta = (f'{{ productOfferV2(keyword: {json.dumps(palavra, ensure_ascii=False)}, sortType: {int(ordem)}, page: {int(pagina)}, limit: {int(limite)}) '
                f'{{ nodes {{ {CAMPOS} }} pageInfo {{ page hasNextPage }} }} }}')
    return json.dumps({'query': consulta}, ensure_ascii=False, separators=(',', ':'))


def _post_real(corpo, cabecalho):
    req = urllib.request.Request(ENDPOINT, data=corpo.encode(), method='POST', headers={'Authorization': cabecalho, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read(5_000_000))
    except urllib.error.HTTPError as e:
        raise ErroShopee(f'A API da Shopee respondeu HTTP {e.code}') from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise ErroShopee(f'Falha ao falar com a API da Shopee ({type(e).__name__})') from None


def _num(v):
    try: return float(str(v).replace(',', '.'))
    except (TypeError, ValueError): return None


def _inteiro(v):
    n = _num(v)
    return int(n) if n is not None and n >= 0 else None


def normalizar(no, posicao):
    """Nó da API -> produto bruto do Radar; None se faltar o essencial. A URL é sempre reconstruída no host da Shopee."""
    item, loja, nome = str(no.get('itemId') or ''), str(no.get('shopId') or ''), (no.get('productName') or '').strip()
    if not re.fullmatch(r'\d{1,20}', item) or not re.fullmatch(r'\d{1,20}', loja) or len(nome) < 3: return None
    taxa = _num(no.get('commissionRate'))
    if taxa is not None and taxa <= 1: taxa *= 100          # a API manda fração (0.07 = 7%)
    imagem = no.get('imageUrl') if (no.get('imageUrl') or '').startswith('https://') else None
    nota = _num(no.get('ratingStar'))
    return {'posicao': posicao, 'nome': nome[:200], 'url': f'https://shopee.com.br/product/{loja}/{item}',
            'preco': _num(no.get('price')) or _num(no.get('priceMin')), 'avaliacao': nota if nota and 0 < nota <= 5 else None,
            'avaliacoes_qtd': None, 'vendas': _inteiro(no.get('sales')), 'comissao_pct': round(taxa, 2) if taxa is not None and 0 <= taxa <= 100 else None,
            'imagem': imagem}


TENTATIVAS, ESPERA_S = 6, 2.0


def _erro_transitorio(resposta):
    """O erro 10000 ("System Error") da Shopee aparece de forma intermitente, até na mesma consulta que já funcionou."""
    return any(isinstance(e, dict) and (e.get('extensions') or {}).get('code') == 10000 for e in (resposta.get('errors') or []))


def buscar(app_id, segredo, palavra, pagina=1, limite=50, ordem=ORDEM_MAIS_VENDIDOS, post=_post_real, agora=None, esperar=time.sleep):
    corpo = montar_corpo(palavra, pagina, limite, ordem)
    for tentativa in range(TENTATIVAS):
        resposta = post(corpo, assinar(app_id, segredo, corpo, agora))   # nova assinatura (novo timestamp) a cada tentativa
        if not (resposta.get('errors') and _erro_transitorio(resposta)) or tentativa + 1 == TENTATIVAS: break
        esperar(ESPERA_S * (tentativa + 1))
    if resposta.get('errors'):
        msg = '; '.join(str(e.get('message', 'erro'))[:120] for e in resposta['errors'][:3] if isinstance(e, dict)) or 'erro'
        raise ErroShopee(f'A API da Shopee recusou a consulta: {msg}'.replace(app_id, '***').replace(segredo, '***'))
    nos = (((resposta.get('data') or {}).get('productOfferV2') or {}).get('nodes')) or []
    produtos, vistos = [], set()
    for i, no in enumerate(nos, 1):
        p = normalizar(no, i + (pagina - 1) * limite)
        if p and p['url'] not in vistos: vistos.add(p['url']); produtos.append(p)
    return produtos
