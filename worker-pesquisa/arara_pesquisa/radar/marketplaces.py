"""Coletores de páginas públicas de marketplaces (Playwright). Só leitura de páginas abertas, sem login.

Regra: se a página pedir verificação, captcha ou negar o acesso, a coleta PARA com `Bloqueado` (status BLOQUEADO no painel).
Nunca tentamos contornar detecção, resolver captcha ou usar conta. Para Shopee e Mercado Livre o caminho estável é a API
oficial de afiliados; as páginas públicas deles bloqueiam navegador automatizado (confirmado em 15/12/2026).
"""
import re
import time
from urllib.parse import urlsplit

AMAZON_HOST = 'www.amazon.com.br'

# Departamento da Amazon BR (lista de Mais vendidos) que melhor representa cada nicho do Radar.
CATEGORIAS_AMAZON = {
    'organizacao-casa': 'home', 'cozinha': 'kitchen', 'limpeza': 'home', 'pets': 'pet-products', 'carro': 'automotive',
    'ferramentas': 'hi', 'tecnologia-acessorios': 'electronics', 'escritorio-home-office': 'office',
    'beleza-cuidados': 'beauty', 'bebe-infantil': 'baby-products', 'fitness-bem-estar': 'sports',
    'jardim-varanda': 'lawn-and-garden', 'decoracao-iluminacao': 'home', 'banheiro': 'home',
}
JS_CARDS = """() => [...document.querySelectorAll('#gridItemRoot')].map(e => ({
  txt: e.innerText.replace(/\\s+/g, ' ').trim(), href: (e.querySelector('a[href*="/dp/"]') || {}).href || null,
  img: (e.querySelector('img') || {}).src || null}))"""


class Bloqueado(RuntimeError):
    """A página negou o acesso ou pediu verificação humana."""


def _num_br(texto):
    return float(texto.replace('.', '').replace(',', '.'))


def https_limpo(url, host):
    """Mantém só https no host esperado, sem parâmetros de rastreio; devolve None se não servir."""
    if not url: return None
    p = urlsplit(url)
    return f'https://{host}{p.path}' if p.scheme == 'https' and p.hostname == host else None


def asin_url(href):
    m = re.search(r'/dp/([A-Z0-9]{10})', href or '')
    return f'https://{AMAZON_HOST}/dp/{m.group(1)}' if m else None


def ler_card_amazon(card):
    """Extrai {posicao, nome, preco, avaliacao, avaliacoes_qtd, url, imagem} do texto do card; None se não for produto."""
    txt, url = card.get('txt') or '', asin_url(card.get('href'))
    m = re.match(r'#(\d{1,3})\s+(.+)$', txt)
    if not m or not url: return None
    posicao, resto = int(m.group(1)), m.group(2)
    nota = re.search(r'(\d,\d) de 5 estrelas(?:\s+([\d.]+))?', resto)
    preco = re.search(r'R\$\s*([\d.]+,\d{2})', resto)
    nome = (resto[:nota.start()] if nota else resto[:preco.start()] if preco else resto).strip(' -|')
    imagem = card.get('img') if (card.get('img') or '').startswith('https://') else None
    if len(nome) < 2: return None
    return {'posicao': posicao, 'nome': nome[:200], 'url': url, 'imagem': imagem,
            'preco': _num_br(preco.group(1)) if preco else None,
            'avaliacao': _num_br(nota.group(1)) if nota else None,
            'avaliacoes_qtd': int(nota.group(2).replace('.', '')) if nota and nota.group(2) else None}


def eh_bloqueio(status, titulo, url, texto=''):
    t = f'{titulo} {url} {texto[:300]}'.lower()
    return status in (403, 429, 503) or any(s in t for s in ('captcha', 'robot check', 'verify/traffic', 'verifique que você', 'sorry! something went wrong', 'não é um robô'))


def coletar_amazon(departamento, obter, limite=30, pausa=0):
    """obter(url) -> (status, titulo, url_final, cards). Devolve produtos lidos, no máximo `limite`."""
    url = f'https://{AMAZON_HOST}/gp/bestsellers/{departamento}/'
    status, titulo, final, cards = obter(url)
    if eh_bloqueio(status, titulo, final): raise Bloqueado(f'Amazon pediu verificação ou negou acesso (HTTP {status})')
    vistos, produtos = set(), []
    for c in cards:
        p = ler_card_amazon(c)
        if p and p['url'] not in vistos:
            vistos.add(p['url']); produtos.append(p)
        if len(produtos) >= limite: break
    if pausa: time.sleep(pausa)
    return produtos


def sondar(url, obter):
    """Uma única visita educada a uma página pública; levanta Bloqueado se negar. Usado para Shopee e Mercado Livre."""
    status, titulo, final, _ = obter(url)
    if eh_bloqueio(status, titulo, final): raise Bloqueado(f'Página pública bloqueou o navegador automatizado (HTTP {status}); use a API oficial de afiliados')
    return status


def abrir_navegador(headless=True):
    """Devolve (obter, fechar). Perfil novo e isolado a cada execução, sem cookies nem login; idioma pt-BR."""
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    browser = pw.chromium.launch(headless=headless)
    ctx = browser.new_context(locale='pt-BR', viewport={'width': 1366, 'height': 900})

    def obter(url):
        pg = ctx.new_page()
        try:
            r = pg.goto(url, wait_until='domcontentloaded', timeout=30000)
            pg.wait_for_timeout(3000)
            pg.evaluate('window.scrollTo(0, document.body.scrollHeight)'); pg.wait_for_timeout(1500)
            cards = pg.evaluate(JS_CARDS)
            return (r.status if r else 0), pg.title(), pg.url, cards
        finally:
            pg.close()

    def fechar():
        browser.close(); pw.stop()
    return obter, fechar
