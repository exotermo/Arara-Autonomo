"""Coletores de páginas públicas de marketplaces (Playwright). Só leitura de páginas abertas, sem login.

Regra: se a página pedir verificação, captcha ou negar o acesso, a coleta PARA com `Bloqueado` (status BLOQUEADO no painel).
Nunca tentamos contornar detecção, resolver captcha ou usar conta. Para Shopee e Mercado Livre o caminho estável é a API
oficial de afiliados; as páginas públicas deles bloqueiam navegador automatizado (confirmado em 15/12/2026).
"""
import re
import time
from pathlib import Path
from urllib.parse import quote, urlsplit

AMAZON_HOST = 'www.amazon.com.br'

# Departamento da Amazon BR (lista de Mais vendidos) que melhor representa cada nicho do Radar.
CATEGORIAS_AMAZON = {
    'organizacao-casa': 'home', 'cozinha': 'kitchen', 'limpeza': 'home', 'pets': 'pet-products', 'carro': 'automotive',
    'ferramentas': 'hi', 'tecnologia-acessorios': 'electronics', 'escritorio-home-office': 'office',
    'beleza-cuidados': 'beauty', 'bebe-infantil': 'baby-products', 'fitness-bem-estar': 'sports',
    'jardim-varanda': 'lawn-and-garden', 'decoracao-iluminacao': 'home', 'banheiro': 'home',
}
# Departamentos da Amazon BR com lista pública de mais vendidos -> nicho padrão (o título e o Lumi refinam o nicho de cada produto).
# Ficam de fora os que exigem cuidado ou não combinam com vídeo 3D de produto: saúde, alimentos, livros, mídia, apps, gift cards.
DEPARTAMENTOS = {
    'home': 'organizacao-casa', 'kitchen': 'cozinha', 'pet-products': 'pets', 'automotive': 'carro', 'hi': 'ferramentas',
    'electronics': 'tecnologia-acessorios', 'computers': 'informatica', 'office': 'escritorio-home-office', 'beauty': 'beleza-cuidados',
    'baby-products': 'bebe-infantil', 'sports': 'fitness-bem-estar', 'lawn-and-garden': 'jardim-varanda', 'toys': 'brinquedos',
    'appliances': 'eletrodomesticos', 'videogames': 'games', 'musical-instruments': 'instrumentos-musicais', 'furniture': 'moveis',
    'fashion': 'moda-acessorios',
}
LISTAS = {'bestsellers': 'gp/bestsellers', 'new-releases': 'gp/new-releases', 'movers-and-shakers': 'gp/movers-and-shakers'}
JS_SUBS = """() => [...document.querySelectorAll('a[href*="/gp/"]')].map(a => ({sub: a.innerText.trim(), href: a.getAttribute('href')})).filter(x => x.sub)"""
JS_CARDS = """() => [...document.querySelectorAll('#gridItemRoot')].map(e => ({
  txt: e.innerText.replace(/\\s+/g, ' ').trim(), href: (e.querySelector('a[href*="/dp/"]') || {}).href || null,
  img: (e.querySelector('img') || {}).src || null}))"""


# Navegação assistida (Shopee e Mercado Livre): perfil próprio e persistente por fonte, janela visível. O humano entra na conta
# e resolve qualquer verificação UMA vez (comando `abrir`); depois a coleta reusa esse perfil, devagar, só leitura. Sem disfarce
# de automação: se o site voltar a pedir verificação, a coleta para (BLOQUEADO) e o humano repete o `abrir`.
PERFIL_RAIZ = Path.home() / '.local/share/arara/radar'
ENTRADA = {'shopee_br': 'https://shopee.com.br/', 'mercado_livre_br': 'https://www.mercadolivre.com.br/mais-vendidos'}
JS_ANCHORS = """() => { const seen = new Set(), out = [];
  for (const a of document.querySelectorAll('a[href]')) {
    const h = a.href; if (!/(MLB-?\\d{6,}|-i\\.\\d+\\.\\d+)/.test(h)) continue;
    let e = a; for (let i = 0; i < 5 && e.parentElement && !/R\\$/.test(e.innerText); i++) e = e.parentElement;
    const k = h.split('?')[0]; if (seen.has(k)) continue; seen.add(k);
    out.push({txt: e.innerText.replace(/\\s+/g, ' ').trim().slice(0, 400), href: h, img: (e.querySelector('img') || {}).src || null}); }
  return out; }"""
JS_CATEGORIAS_ML = """() => [...new Set([...document.querySelectorAll('a[href*="/mais-vendidos/MLB"]')].map(a => a.href.split('?')[0]))]"""
ML_HOSTS = {'www.mercadolivre.com.br', 'produto.mercadolivre.com.br'}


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
    return status in (403, 429, 503) or any(s in t for s in ('captcha', 'robot check', 'verify/traffic', 'buyer/login', 'account/login', 'verifique que você', 'sorry! something went wrong', 'não é um robô'))


def url_lista(departamento, lista='bestsellers', sub=None, pagina=1):
    """URL pública de uma lista da Amazon BR. Só aceita nomes e ids conhecidos (nada do HTML entra na URL sem validação)."""
    if lista not in LISTAS or not re.fullmatch(r'[a-z0-9-]{2,40}', departamento): raise ValueError('lista ou departamento inválido')
    if sub is not None and not re.fullmatch(r'\d{6,14}', sub): raise ValueError('subcategoria inválida')
    return f'https://{AMAZON_HOST}/{LISTAS[lista]}/{departamento}/' + (f'{sub}/' if sub else '') + ('?pg=2' if pagina == 2 else '')


def ler_subcategorias(cards, departamento):
    """Links de subcategoria da coluna lateral (/gp/bestsellers/<dep>/<id>): [{id, nome}] sem repetição."""
    vistos, subs = set(), []
    for c in cards:
        m = re.search(rf'/gp/bestsellers/{re.escape(departamento)}/(\d{{6,14}})', c.get('href') or '') if c.get('sub') else None
        nome = ' '.join((c.get('sub') or '').split())[:80]
        if m and nome and m.group(1) not in vistos:
            vistos.add(m.group(1)); subs.append({'id': m.group(1), 'nome': nome})
    return subs


def coletar_lista(url, obter, limite=50):
    """obter(url) -> (status, titulo, url_final, cards). Devolve (produtos, subcategorias)."""
    status, titulo, final, cards = obter(url)
    if eh_bloqueio(status, titulo, final): raise Bloqueado(f'Amazon pediu verificação ou negou acesso (HTTP {status})')
    vistos, produtos = set(), []
    for c in cards:
        p = ler_card_amazon(c)
        if p and p['url'] not in vistos:
            vistos.add(p['url']); produtos.append(p)
        if len(produtos) >= limite: break
    return produtos, ler_subcategorias(cards, url.split('/')[5] if url.count('/') >= 5 else '')


def coletar_amazon(departamento, obter, limite=30, pausa=0):
    """Compatível com o uso simples: só os mais vendidos do departamento, no máximo `limite`."""
    produtos, _ = coletar_lista(url_lista(departamento), obter, limite)
    if pausa: time.sleep(pausa)
    return produtos


def _preco_nome(txt):
    preco = re.search(r'R\$\s*([\d.]+(?:,\d{2})?)', txt)
    nome = (txt[:preco.start()] if preco else txt).strip(' -|')
    return nome, (_num_br(preco.group(1)) if preco else None)


def ler_card_ml(card, posicao):
    """Card do Mercado Livre: URL canônica MLB-<número> no host do ML (sem rastreio); None se não servir."""
    href = card.get('href') or ''
    p = urlsplit(href); m = re.search(r'MLB-?(\d{6,})', p.path)
    if p.scheme != 'https' or p.hostname not in ML_HOSTS or not m: return None
    nome, preco = _preco_nome(card.get('txt') or '')
    if len(nome) < 6: return None
    return {'posicao': posicao, 'nome': nome[:200], 'url': f'https://produto.mercadolivre.com.br/MLB-{m.group(1)}', 'preco': preco,
            'avaliacao': None, 'avaliacoes_qtd': None, 'imagem': card.get('img') if (card.get('img') or '').startswith('https://') else None}


def ler_card_shopee(card, posicao):
    """Card da Shopee: URL canônica https://shopee.com.br/product/<loja>/<item> a partir do padrão -i.<loja>.<item>."""
    p = urlsplit(card.get('href') or ''); m = re.search(r'-i\.(\d+)\.(\d+)', p.path)
    if p.scheme != 'https' or p.hostname != 'shopee.com.br' or not m: return None
    nome, preco = _preco_nome(card.get('txt') or '')
    nome = re.sub(r'^(?:\S{0,12}%\s*|Shopee Choice\s*|Frete Grátis\s*)+', '', nome).strip(' -|')
    if len(nome) < 6: return None
    return {'posicao': posicao, 'nome': nome[:200], 'url': f'https://shopee.com.br/product/{m.group(1)}/{m.group(2)}', 'preco': preco,
            'avaliacao': None, 'avaliacoes_qtd': None, 'imagem': card.get('img') if (card.get('img') or '').startswith('https://') else None}


LEITORES = {'shopee_br': ler_card_shopee, 'mercado_livre_br': ler_card_ml}


def coletar_assistido(fonte, url, obter, limite=60):
    """Uma página pública pelo perfil assistido. Verificação ou login pedido de novo => Bloqueado com o passo humano."""
    status, titulo, final, cards = obter(url)
    if eh_bloqueio(status, titulo, final):
        raise Bloqueado(f'O site pediu verificação ou login (HTTP {status}). Rode: radar abrir --fonte {fonte}, resolva na janela e tente de novo')
    vistos, produtos = set(), []
    for i, c in enumerate(cards, 1):
        p = LEITORES[fonte](c, i)
        if p and p['url'] not in vistos:
            vistos.add(p['url']); produtos.append(p)
        if len(produtos) >= limite: break
    return produtos


def urls_shopee(termos):
    return [f'https://shopee.com.br/search?keyword={quote(t)}&sortBy=sales' for t in termos]


def sondar(url, obter):
    """Uma única visita educada a uma página pública; levanta Bloqueado se negar. Usado para Shopee e Mercado Livre."""
    status, titulo, final, _ = obter(url)
    if eh_bloqueio(status, titulo, final): raise Bloqueado(f'Página pública bloqueou o navegador automatizado (HTTP {status}); use a API oficial de afiliados')
    return status


def abrir_navegador(headless=True, perfil=None, js_cards=None):
    """Devolve (obter, fechar). Sem `perfil`: contexto novo e isolado, sem cookies nem login. Com `perfil` (nome da fonte):
    perfil persistente em PERFIL_RAIZ e janela visível, para a navegação assistida; idioma pt-BR."""
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    if perfil:
        pasta = PERFIL_RAIZ / perfil; pasta.mkdir(parents=True, exist_ok=True); pasta.chmod(0o700)
        ctx = pw.chromium.launch_persistent_context(str(pasta), headless=False, locale='pt-BR', viewport={'width': 1366, 'height': 900}, accept_downloads=False)
        browser = ctx
    else:
        browser = pw.chromium.launch(headless=headless)
        ctx = browser.new_context(locale='pt-BR', viewport={'width': 1366, 'height': 900})
    js_cards = js_cards or JS_CARDS

    def obter(url):
        pg = ctx.new_page()
        try:
            r = pg.goto(url, wait_until='domcontentloaded', timeout=30000)
            pg.wait_for_timeout(2500)
            antes = -1
            for _ in range(8):   # a lista carrega por rolagem (30 -> 50 itens); para quando para de crescer
                n = pg.evaluate("document.querySelectorAll('#gridItemRoot').length")
                if n == antes: break
                antes = n; pg.evaluate('window.scrollBy(0, 1400)'); pg.wait_for_timeout(700)
            cards = pg.evaluate(js_cards) + (pg.evaluate(JS_SUBS) if js_cards is JS_CARDS else [{'href': h, 'cat': True} for h in pg.evaluate(JS_CATEGORIAS_ML)])
            return (r.status if r else 0), pg.title(), pg.url, cards
        finally:
            pg.close()

    def fechar():
        browser.close(); pw.stop()
    return obter, fechar


def abrir_para_humano(fonte):
    """Abre a janela no perfil da fonte para o humano entrar na conta e resolver verificações. Não lê nada da página."""
    from playwright.sync_api import sync_playwright
    pasta = PERFIL_RAIZ / fonte; pasta.mkdir(parents=True, exist_ok=True); pasta.chmod(0o700)
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(str(pasta), headless=False, locale='pt-BR', accept_downloads=False)
        try:
            ctx.new_page().goto(ENTRADA[fonte], wait_until='domcontentloaded')
            input('Entre na conta, resolva qualquer verificação até ver os produtos e pressione Enter para fechar: ')
        finally:
            ctx.close()
