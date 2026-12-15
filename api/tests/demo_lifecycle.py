"""Teste opt-in da vitrine pública (marco 086): vídeos de exemplo e amostra do Radar, sem conta.

Na raiz do repositório: python3 api/tests/demo_lifecycle.py   (Docker, Java 21 e porta 18093 livre)
"""
import os, sys, tempfile, urllib.error, urllib.request, uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auth_lifecycle as A
import radar_lifecycle as R

A.NAME = 'arara-demo-test-' + uuid.uuid4().hex[:10]
A.PORT = 18093
A.BASE = f'http://127.0.0.1:{A.PORT}'
http = A.http
PASTA = Path(tempfile.mkdtemp(prefix='arara-demo-'))
FORA = Path(tempfile.mkdtemp(prefix='arara-fora-')) / 'segredo.mp4'
A.EXTRA_ENV = {'ARARA_DEMO_DIR': str(PASTA)}


def bruto(caminho, cab=None):
    req = urllib.request.Request(A.BASE + caminho, headers=cab or {})
    try:
        with urllib.request.urlopen(req, timeout=15) as r: return r.status, r.read(), r.headers
    except urllib.error.HTTPError as e: return e.code, e.read(), e.headers


def cenario():
    (PASTA / 'exemplo-um.mp4').write_bytes(b'0123456789' * 100)
    (PASTA / 'Maiuscula.mp4').write_bytes(b'x'); (PASTA / 'notas.txt').write_bytes(b'x'); FORA.write_bytes(b'segredo')
    (PASTA / 'link.mp4').symlink_to(FORA)
    # vídeos: só nomes válidos, sem login
    st, v, _ = http('/api/v1/public/demo/videos'); assert st == 200 and v['items'] == [{'arquivo': 'exemplo-um.mp4', 'titulo': 'Exemplo um'}], v
    st, corpo, h = bruto('/api/v1/public/demo/videos/exemplo-um.mp4'); assert st == 200 and len(corpo) == 1000 and h['Content-Type'] == 'video/mp4' and h['X-Content-Type-Options'] == 'nosniff'
    st, corpo, h = bruto('/api/v1/public/demo/videos/exemplo-um.mp4', {'Range': 'bytes=0-9'}); assert st == 206 and corpo == b'0123456789', (st, corpo)
    for ruim in ('link.mp4', 'Maiuscula.mp4', 'notas.txt', '..%2fsegredo.mp4', '..', 'nao-existe.mp4'):
        assert bruto('/api/v1/public/demo/videos/' + ruim)[0] in (400, 404), ruim
    assert b'segredo' not in bruto('/api/v1/public/demo/videos/link.mp4')[1], 'link simbólico para fora da pasta'
    # radar: nicho semente com 3+ produtos pontuados; o 4º (nota 0) e os de outro nicho ficam de fora
    assert http('/api/v1/radar/niches', {'slug': 'cozinha', 'nome': 'Cozinha', 'origem': 'SEED', 'score': 50}, bearer=True, method='PUT')[0] == 200
    assert http('/api/v1/radar/niches', {'slug': 'poucos', 'nome': 'Poucos', 'origem': 'SEED', 'score': 50}, bearer=True, method='PUT')[0] == 200
    assert http('/api/v1/radar/niches', {'slug': 'sugerido-x', 'nome': 'Sugerido', 'origem': 'SUGERIDO', 'score': 50}, bearer=True, method='PUT')[0] == 200
    base = {'marketplace': 'SHOPEE', 'preco': 30.0, 'avaliacao': 4.7, 'vendas': 10, 'comissaoPct': 9, 'sinaisIds': None}
    for i, (nota, img) in enumerate([(90, None), (80, 'https://exemplo.com/a.jpg'), (70, 'https://exemplo.com/b.jpg'), (60, 'https://exemplo.com/c.jpg'), (0, 'https://exemplo.com/d.jpg')]):
        assert http('/api/v1/radar/products', {**base, 'nicho': 'cozinha', 'nome': f'Produto {i}', 'url': f'https://shopee.com.br/p{i}', 'score': nota, 'imagemUrl': img,
                                               'scoreDetalhe': {'demanda': 30, 'prova_social': 20, 'preco': 10, 'video': 15}}, bearer=True, method='PUT')[0] == 200
    assert http('/api/v1/radar/products', {**base, 'nicho': 'poucos', 'nome': 'Solitário', 'url': 'https://shopee.com.br/s1', 'score': 80}, bearer=True, method='PUT')[0] == 200
    st, n, _ = http('/api/v1/public/demo/nichos'); assert st == 200 and [x['slug'] for x in n['items']] == ['cozinha'], n
    st, r, _ = http('/api/v1/public/demo/radar?nicho=cozinha'); assert st == 200 and len(r['items']) == 3 and r['total'] == 4, r
    assert [i['nome'] for i in r['items']] == ['Produto 1', 'Produto 2', 'Produto 3'], 'com imagem primeiro, depois a nota'
    assert set(r['items'][0]) == {'nome', 'marketplace', 'preco', 'avaliacao', 'imagemUrl', 'score', 'partes'}, 'sem url, comissão nem id'
    assert r['items'][0]['partes'] == {'demanda': 30.0, 'provaSocial': 20.0, 'preco': 10.0, 'video': 15.0}
    assert http('/api/v1/public/demo/radar?nicho=sugerido-x')[0] == 404 and http('/api/v1/public/demo/radar?nicho=NAO%20SLUG')[0] == 400 and http('/api/v1/public/demo/radar?nicho=nenhum')[0] == 404
    assert http('/api/v1/radar/niches', cookie=None)[0] == 401, 'o resto continua fechado'
    print('OK: vitrine pública (vídeos sem sair da pasta, Range, amostra de 3 produtos sem link) e o resto fechado')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
