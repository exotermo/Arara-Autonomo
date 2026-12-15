"""Mercado Livre pela API oficial (app registrado no portal de desenvolvedores): mais vendidos por categoria (/highlights).

Credenciais: ML_CLIENT_ID e ML_CLIENT_SECRET no ambiente (grant client_credentials, só leitura pública). A comissão de afiliado do
Mercado Livre não tem API pública, então fica desconhecida (neutra no score). Escrito conforme a documentação pública da API;
NÃO foi testado com credenciais reais em 15/12/2026. Se o ML recusar um endpoint (a busca pública exige app aprovado), o erro vem do servidor.
"""
import json
import re
import urllib.error
import urllib.parse
import urllib.request

BASE = 'https://api.mercadolibre.com'
SITE = 'MLB'


class ErroML(RuntimeError):
    """Falha da API do Mercado Livre; a mensagem nunca leva o client_id, o secret nem o token."""


def _http(metodo, url, dados=None, token=None):
    cab = {'Accept': 'application/json'}
    if token: cab['Authorization'] = 'Bearer ' + token
    corpo = None
    if dados is not None:
        corpo = urllib.parse.urlencode(dados).encode(); cab['Content-Type'] = 'application/x-www-form-urlencoded'
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=corpo, headers=cab, method=metodo), timeout=30) as r:
            return json.loads(r.read(5_000_000))
    except urllib.error.HTTPError as e:
        raise ErroML(f'O Mercado Livre respondeu HTTP {e.code} em {urllib.parse.urlsplit(url).path.split("/")[1] or "api"}') from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise ErroML(f'Falha ao falar com o Mercado Livre ({type(e).__name__})') from None


class ClienteML:
    def __init__(self, client_id, secret, http=_http):
        self.client_id, self.secret, self.http, self._token = client_id, secret, http, None

    def token(self):
        if not self._token:
            r = self.http('POST', f'{BASE}/oauth/token', {'grant_type': 'client_credentials', 'client_id': self.client_id, 'client_secret': self.secret})
            self._token = r.get('access_token')
            if not self._token: raise ErroML('O Mercado Livre não devolveu token de acesso')
        return self._token

    def get(self, caminho):
        return self.http('GET', BASE + caminho, None, self.token())

    def categorias(self):
        return [{'id': c['id'], 'nome': c['name']} for c in self.get(f'/sites/{SITE}/categories') if re.fullmatch(r'MLB\d{1,8}', str(c.get('id', '')))]

    def mais_vendidos(self, categoria, limite=20):
        """[{posicao, nome, url, preco, vendas, imagem}] do destaque de mais vendidos da categoria (itens e produtos de catálogo)."""
        if not re.fullmatch(r'MLB\d{1,8}', categoria): raise ErroML('categoria inválida')
        conteudo = (self.get(f'/highlights/{SITE}/category/{categoria}').get('content') or [])[:limite]
        itens = [c for c in conteudo if c.get('type') == 'ITEM' and re.fullmatch(r'MLB\d{6,14}', str(c.get('id')))]
        produtos = []
        detalhes = {}
        if itens:
            ids = ','.join(c['id'] for c in itens)
            for r in self.get(f'/items?ids={ids}&attributes=id,title,price,permalink,thumbnail,sold_quantity'):
                if r.get('code') == 200 and isinstance(r.get('body'), dict): detalhes[r['body'].get('id')] = r['body']
        for c in conteudo:
            posicao, cid = c.get('position'), str(c.get('id'))
            if c.get('type') == 'ITEM' and cid in detalhes:
                d = detalhes[cid]; m = re.search(r'MLB-?(\d{6,14})', cid)
                nome, preco, vendas, img = d.get('title'), d.get('price'), d.get('sold_quantity'), d.get('thumbnail')
                url = f'https://produto.mercadolivre.com.br/MLB-{m.group(1)}' if m else None
            elif c.get('type') == 'PRODUCT' and re.fullmatch(r'MLB\d{6,14}', cid):
                d = self.get(f'/products/{cid}')
                nome, vendas = d.get('name'), None
                preco = ((d.get('buy_box_winner') or {}).get('price'))
                img = ((d.get('pictures') or [{}])[0]).get('url'); url = f'https://www.mercadolivre.com.br/p/{cid}'
            else: continue
            if not nome or not url or len(str(nome)) < 3: continue
            produtos.append({'posicao': posicao if isinstance(posicao, int) else len(produtos) + 1, 'nome': str(nome)[:200], 'url': url,
                             'preco': float(preco) if isinstance(preco, (int, float)) else None, 'avaliacao': None, 'avaliacoes_qtd': None,
                             'vendas': vendas if isinstance(vendas, int) and vendas >= 0 else None,
                             'imagem': img.replace('http://', 'https://') if isinstance(img, str) and img.startswith(('http://', 'https://')) else None})
        return produtos
