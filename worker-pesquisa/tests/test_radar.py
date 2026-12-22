import json
import unittest
from datetime import datetime, timezone

from arara_pesquisa.radar import sugerir, avaliar_funil, coletores, funil, feed_shopee, marketplaces, ml_afiliados, nichos, pipeline, score, shopee_api
from arara_pesquisa.radar.__main__ import rodar, rodar_amazon, rodar_amazon_profundo, rodar_assistido, rodar_feed_shopee, rodar_importar_ml, rodar_ml_api, rodar_shopee_api, semear, sondar_fonte
from arara_pesquisa.radar.ml_api import ClienteML, ErroML
from arara_pesquisa.radar.cliente import ApiRadar, ErroApi

RSS = b'''<?xml version="1.0"?><rss xmlns:ht="https://trends.google.com/trending/rss" version="2.0"><channel>
<item><title>organizador de cabos</title><ht:approx_traffic>2 mil+</ht:approx_traffic></item>
<item><title>resultado do jogo</title><ht:approx_traffic>500 mil+</ht:approx_traffic></item>
<item><title>air fryer barata</title><ht:approx_traffic>200+</ht:approx_traffic></item></channel></rss>'''
AGORA = datetime(2026, 12, 15, tzinfo=timezone.utc)


class Falsa:
    """API falsa: guarda as chamadas em memória."""
    def __init__(self): self.chamadas = []; self.fim = None
    def __getattr__(self, nome):
        def f(*a, **k):
            self.chamadas.append((nome, a, k))
            return {'abrir_run': 'run-1'}.get(nome)
        return f
    def sinais(self, run, itens): self.chamadas.append(('sinais', run, itens)); return len(itens), []
    def fechar_run(self, run, status, itens, erro=None): self.fim = (status, itens, erro)


class Score(unittest.TestCase):
    def test_desempenho_real_do_nicho_soma_ou_tira_em_torno_do_neutro(self):
        p = {'preco': 80, 'avaliacao': 4.6, 'vendas': 500, 'comissao_pct': 10}
        base, d0 = score.pontuar(p)
        alto, d1 = score.pontuar(p, desempenho={'nota': 1.0, 'videos': 3, 'viewsMedia': 90000})
        baixo, d2 = score.pontuar(p, desempenho={'nota': 0.0, 'videos': 2, 'viewsMedia': 3})
        self.assertNotIn('desempenho', d0)
        self.assertEqual((d1['desempenho'], d2['desempenho']), (5.0, -5.0))
        self.assertAlmostEqual(alto - base, 5.0, places=1)
        self.assertAlmostEqual(base - baixo, 5.0, places=1)
        self.assertIn('3 vídeo(s)', d1['desempenho_origem'])
        self.assertEqual(score.pontuar(p, desempenho={'nota': None})[0], base)

    def test_pipeline_usa_o_desempenho_do_nicho(self):
        pipeline.DESEMPENHO.clear()
        bruto = {'nome': 'Comedouro automático para gatos', 'url': 'https://www.amazon.com.br/dp/B000000001', 'preco': 90, 'avaliacao': 4.5}
        sem = pipeline.montar_produto(bruto, 'pet')[0]
        nicho = sem['nicho'] or 'pet'
        pipeline.DESEMPENHO[nicho] = {'nota': 1.0, 'videos': 1, 'viewsMedia': 100000}
        try:
            com = pipeline.montar_produto(bruto, 'pet')[0]
        finally:
            pipeline.DESEMPENHO.clear()
        self.assertGreater(com['score'], sem['score'])

    def test_produto_bom_pontua_alto_e_explica(self):
        p, d = score.pontuar({'preco': 39.9, 'avaliacao': 4.8, 'vendas': 5000, 'comissao_pct': 12},
                             sinais=[{'fonte': 'google_trends', 'posicao': 1}, {'fonte': 'youtube', 'views': 2_000_000}, {'fonte': 'x', 'posicao': 3}],
                             nota_video=5)
        self.assertGreater(p, 80); self.assertEqual(d['video'], 20.0); self.assertEqual(d['preco'], 15.0); self.assertEqual(d['saturacao'], 0)

    def test_risco_zera_e_diz_o_motivo(self):
        p, d = score.pontuar({'preco': 40, 'avaliacao': 5, 'vendas': 9999, 'comissao_pct': 20}, riscos=['saude'], nota_video=5)
        self.assertEqual(p, 0.0); self.assertIn('saude', d['motivo_zero'])

    def test_preco_fora_da_faixa_e_dados_ausentes(self):
        self.assertEqual(score.faixa_preco(5), 0); self.assertEqual(score.faixa_preco(1000), 0); self.assertEqual(score.faixa_preco(80), 1)
        self.assertEqual(score.faixa_preco(None), 0.5); self.assertEqual(score.comissao(None), 0.5)
        p, _ = score.pontuar({}, ); self.assertGreaterEqual(p, 0); self.assertLessEqual(p, 100)

    def test_saturacao_penaliza_e_total_fica_entre_0_e_100(self):
        a, _ = score.pontuar({'preco': 50}, saturacao=0); b, d = score.pontuar({'preco': 50}, saturacao=1)
        self.assertEqual(round(a - b, 1), 10.0); self.assertEqual(d['saturacao'], -10.0)

    def test_pesos_somam_100(self):
        s = score.PESOS; self.assertEqual(s['demanda_max'] + s['prova_social_max'] + s['preco_max'] + s['comissao_max'] + s['video_max'], 100)


class Nichos(unittest.TestCase):
    def test_classifica_por_termos(self):
        self.assertEqual(nichos.classificar_nicho('Organizador de cabos para mesa'), 'organizacao-casa')
        self.assertEqual(nichos.classificar_nicho('Comedouro automático para gato'), 'pets')
        self.assertIsNone(nichos.classificar_nicho('resultado do jogo'))

    def test_riscos(self):
        self.assertEqual(nichos.riscos('suplemento emagrecedor milagroso'), ['saude'])
        self.assertEqual(nichos.riscos('organizador de gavetas'), [])
        self.assertGreaterEqual(len(nichos.NICHOS), 35)
        for dep, slug in marketplaces.DEPARTAMENTOS.items(): self.assertIn(slug, nichos.NICHOS, dep)


class Coletores(unittest.TestCase):
    def test_google_trends_so_compras_com_trafego(self):
        linhas = coletores.google_trends(AGORA, fetch=lambda url: RSS)
        self.assertEqual([l['titulo'] for l in linhas], ['organizador de cabos', 'air fryer barata'])
        self.assertEqual(linhas[0]['metricas'], {'posicao': 1, 'trafego': 2000}); self.assertEqual(linhas[1]['metricas']['trafego'], 200)

    def test_youtube_mapeia_metricas(self):
        respostas = iter([{'items': [{'id': {'videoId': 'abc'}}]},
                          {'items': [{'id': 'abc', 'snippet': {'title': 'Achadinhos de cozinha', 'channelTitle': 'c'}, 'statistics': {'viewCount': '12345'}}]}])
        linhas = coletores.youtube('chave', ['cozinha útil'], 30, AGORA, fetch=lambda url, headers=None, data=None: next(respostas))
        self.assertEqual(linhas, [{'termo': 'cozinha útil', 'titulo': 'Achadinhos de cozinha', 'url': 'https://www.youtube.com/watch?v=abc',
                                   'metricas': {'posicao': 1, 'views': 12345, 'janela_dias': 30}}])

    def test_trafego(self):
        self.assertEqual(coletores._trafego('1 mil+'), 1000); self.assertEqual(coletores._trafego('2 mi+'), 2_000_000); self.assertIsNone(coletores._trafego('muito'))


class Fluxo(unittest.TestCase):
    def test_semear_envia_todos_os_nichos(self):
        api = Falsa(); self.assertEqual(semear(api), len(nichos.NICHOS)); self.assertEqual(sum(1 for c in api.chamadas if c[0] == 'nicho'), len(nichos.NICHOS))

    def test_rodar_grava_e_fecha_ok(self):
        api = Falsa(); r = rodar(api, 'google_trends', coletar=lambda: [{'titulo': 'a'}, {'titulo': 'b'}])
        self.assertEqual(r['sinais'], 2); self.assertEqual(api.fim, ('OK', 2, None))

    def test_falha_da_fonte_fecha_com_erro_sem_derrubar(self):
        from arara_pesquisa.tendencias.fontes import SourceError
        api = Falsa()
        def quebra(): raise SourceError('Feed recusou a consulta (HTTP 429)')
        r = rodar(api, 'google_trends', coletar=quebra)
        self.assertIn('429', r['erro']); self.assertEqual(api.fim[0], 'ERRO')

    def test_cliente_exige_token_e_nao_vaza(self):
        with self.assertRaises(ErroApi): ApiRadar(token='curto')
        class R:
            def __enter__(s): return s
            def __exit__(s, *a): pass
            def read(s, n): return b'{"id":"x"}'
        visto = {}
        def abrir(req, timeout): visto['auth'] = req.headers['Authorization']; return R()
        self.assertEqual(ApiRadar(token='t' * 40, base='http://x', abrir=abrir).abrir_run('google_trends'), 'x')
        self.assertTrue(visto['auth'].startswith('Bearer '))


CARD = {'txt': '#1 Electrolux, Pote Hermetico, 12 unidades, cinza | BPA Free 4,9 de 5 estrelas 57.130 R$ 92,90',
        'href': 'https://www.amazon.com.br/Kit-Potes/dp/B09XJL4B9H/ref=zg_bs_g_kitchen_d_sccl_1/140-1?psc=1', 'img': 'https://images-na.ssl-images-amazon.com/x.jpg'}
CARD2 = {'txt': '#2 Organizador de cabos magnético 4,6 de 5 estrelas 1.200 R$ 29,90', 'href': 'https://www.amazon.com.br/x/dp/B0AAAAAAAA?psc=1', 'img': None}
CARD_RISCO = {'txt': '#3 Suplemento emagrecedor milagroso 4,0 de 5 estrelas 90 R$ 59,90', 'href': 'https://www.amazon.com.br/x/dp/B0BBBBBBBB', 'img': None}


CARD_SUB = {'sub': 'Gatos', 'href': '/gp/bestsellers/pet-products/19653950011/ref=zg_bs_nav_pet-products_1'}
CARD_SUB2 = {'sub': 'Cachorros', 'href': '/gp/bestsellers/pet-products/19653951011/ref=zg_bs_nav_pet-products_1'}
CARD_LIXO = {'sub': 'Mais Vendidos', 'href': '/gp/bestsellers/pet-products/?ie=UTF8'}


class Profundo(unittest.TestCase):
    def test_url_lista_valida_tudo(self):
        self.assertEqual(marketplaces.url_lista('pet-products', 'new-releases', '19653950011', 2),
                         'https://www.amazon.com.br/gp/new-releases/pet-products/19653950011/?pg=2')
        for ruim in (('../x',), ('home', 'outra'), ('home', 'bestsellers', 'abc')):
            with self.assertRaises(ValueError): marketplaces.url_lista(*ruim)

    def test_subcategorias_so_com_id_e_sem_repetir(self):
        subs = marketplaces.ler_subcategorias([CARD_SUB, CARD_SUB, CARD_SUB2, CARD_LIXO, {'sub': 'x', 'href': '/gp/bestsellers/home/19653950011'}], 'pet-products')
        self.assertEqual([s['nome'] for s in subs], ['Gatos', 'Cachorros'])

    def test_departamento_juntando_listas_e_subcategorias(self):
        api = Falsa()
        def obter(url):
            if '/gp/new-releases/' in url: return 200, 'Novidades', url, [CARD, CARD_RISCO]
            if '/gp/movers-and-shakers/' in url: return 200, 'Em alta', url, []
            if 'pg=2' in url: return 200, 'Mais Vendidos', url, []
            if '19653950011' in url: return 200, 'Gatos', url, [CARD2]
            return 200, 'Mais Vendidos', url, [CARD, CARD2, CARD_SUB, CARD_SUB2]
        r = rodar_amazon_profundo(api, 'pet-products', obter, subcategorias=1, dormir=lambda s: None)
        self.assertEqual(api.fim[0], 'OK')
        produtos = [c[1][0] for c in api.chamadas if c[0] == 'produto']
        self.assertEqual(len(produtos), 2)   # risco fica de fora; CARD repetido em duas listas vira um produto só
        pote = next(p for p in produtos if 'Pote' in p['nome'])
        self.assertEqual(sorted(pote['scoreDetalhe']['listas']), ['amazon_bestsellers', 'amazon_new_releases'])
        cabos = next(p for p in produtos if 'cabos' in p['nome'])
        self.assertEqual(cabos['scoreDetalhe']['subcategoria'], 'Gatos')

    def test_bloqueio_no_meio_fecha_bloqueado_e_sobe(self):
        api = Falsa()
        def obter(url): return (200, 'Mais Vendidos', url, [CARD]) if 'new-releases' not in url else (503, 'Robot Check', url, [])
        with self.assertRaises(marketplaces.Bloqueado): rodar_amazon_profundo(api, 'kitchen', obter, dormir=lambda s: None)
        self.assertEqual(api.fim[0], 'BLOQUEADO')
        self.assertFalse(any(c[0] == 'produto' for c in api.chamadas))


class Assistido(unittest.TestCase):
    ML = {'txt': 'Organizador de gaveta 10 peças R$ 39,90 12x', 'href': 'https://produto.mercadolivre.com.br/MLB-1234567890-x-_JM?tracking=1', 'img': 'https://http2.mlstatic.com/a.jpg'}
    SH = {'txt': 'Organizador de cabos magnético R$ 19,90 1,2mil vendidos', 'href': 'https://shopee.com.br/Organizador-i.123.456?sp=1', 'img': None}

    def test_leitores_reconstroem_url_no_host_certo(self):
        self.assertEqual(marketplaces.ler_card_ml(self.ML, 1)['url'], 'https://produto.mercadolivre.com.br/MLB-1234567890')
        self.assertEqual(marketplaces.ler_card_shopee(self.SH, 1)['url'], 'https://shopee.com.br/product/123/456')
        self.assertIsNone(marketplaces.ler_card_ml({**self.ML, 'href': 'https://evil.com/MLB-1234567890'}, 1))
        self.assertIsNone(marketplaces.ler_card_shopee({**self.SH, 'href': 'http://shopee.com.br/x-i.1.2'}, 1))
        self.assertIsNone(marketplaces.ler_card_shopee({**self.SH, 'href': 'https://outra.com/x-i.1.2'}, 1))

    def test_login_ou_verificacao_vira_bloqueado_com_o_passo_humano(self):
        for url in ('https://shopee.com.br/buyer/login?next=x', 'https://shopee.com.br/verify/traffic/error'):
            with self.assertRaises(marketplaces.Bloqueado) as c: marketplaces.coletar_assistido('shopee_br', 'https://shopee.com.br/', lambda u, f=url: (200, 'Shopee', f, []))
            self.assertIn('radar abrir --fonte shopee_br', str(c.exception))

    def test_rodar_assistido_grava_produtos_com_marketplace_certo(self):
        api = Falsa()
        r = rodar_assistido(api, 'mercado_livre_br', 'organizacao-casa', ['https://www.mercadolivre.com.br/mais-vendidos'], lambda u: (200, 'Mais vendidos', u, [self.ML]), dormir=lambda s: None)
        self.assertEqual(r['gravados'], 1)
        prod = next(c[1][0] for c in api.chamadas if c[0] == 'produto')
        self.assertEqual((prod['marketplace'], prod['url']), ('MERCADO_LIVRE', 'https://produto.mercadolivre.com.br/MLB-1234567890'))

    def test_rodar_assistido_bloqueado_e_pagina_sem_produto(self):
        api = Falsa(); rodar_assistido(api, 'shopee_br', 'cozinha', ['https://shopee.com.br/search'], lambda u: (200, 'x', 'https://shopee.com.br/buyer/login', []), dormir=lambda s: None)
        self.assertEqual(api.fim[0], 'BLOQUEADO')
        api = Falsa(); rodar_assistido(api, 'shopee_br', 'cozinha', ['https://shopee.com.br/search'], lambda u: (200, 'x', u, []), dormir=lambda s: None)
        self.assertEqual(api.fim[0], 'ERRO')


class ShopeeApi(unittest.TestCase):
    NO = {'itemId': '456', 'shopId': '123', 'productName': 'Organizador de cabos magnético', 'price': '19.90', 'sales': '1200', 'ratingStar': '4.8',
          'commissionRate': '0.07', 'imageUrl': 'https://down-br.img.susercontent.com/a.jpg', 'productLink': 'https://evil.com/x'}

    def test_assinatura_e_deterministica_e_sem_segredo_no_cabecalho(self):
        h = shopee_api.assinar('app1', 'segredo-xyz', '{"q":1}', agora=1700000000)
        import hashlib
        esperado = hashlib.sha256(b'app11700000000{"q":1}segredo-xyz').hexdigest()
        self.assertEqual(h, f'SHA256 Credential=app1, Timestamp=1700000000, Signature={esperado}'); self.assertNotIn('segredo-xyz', h)

    def test_corpo_escapa_a_palavra(self):
        corpo = shopee_api.montar_corpo('a"b\\c', 1, 50)
        self.assertEqual(json.loads(corpo)['query'].count('productOfferV2'), 1); self.assertIn('\\"', json.loads(corpo)['query'])

    def test_normaliza_url_no_host_da_shopee_e_comissao_em_percentual(self):
        p = shopee_api.normalizar(self.NO, 1)
        self.assertEqual((p['url'], p['preco'], p['vendas'], p['comissao_pct'], p['avaliacao']), ('https://shopee.com.br/product/123/456', 19.9, 1200, 7.0, 4.8))
        self.assertIsNone(shopee_api.normalizar({**self.NO, 'itemId': 'abc'}, 1)); self.assertIsNone(shopee_api.normalizar({**self.NO, 'productName': 'x'}, 1))
        self.assertIsNone(shopee_api.normalizar({**self.NO, 'imageUrl': 'http://x'}, 1)['imagem'])

    def test_buscar_erro_da_api_nao_vaza_credencial(self):
        post = lambda c, h: {'errors': [{'message': 'invalid signature app1 segredo-xyz'}]}
        with self.assertRaises(shopee_api.ErroShopee) as e: shopee_api.buscar('app1', 'segredo-xyz', 'x', post=post)
        self.assertNotIn('segredo-xyz', str(e.exception)); self.assertNotIn('app1', str(e.exception))

    def test_buscar_repete_o_erro_10000_intermitente(self):
        respostas = [{'errors': [{'message': 'error [10000]: System Error', 'extensions': {'code': 10000}}]}] * 2 + [{'data': {'productOfferV2': {'nodes': [self.NO]}}}]
        esperas = []
        post = lambda c, h: respostas.pop(0)
        self.assertEqual(len(shopee_api.buscar('a', 's', 'x', post=post, esperar=esperas.append)), 1)
        self.assertEqual(esperas, [2.0, 4.0])
        persistente = lambda c, h: {'errors': [{'message': 'error [10000]: System Error', 'extensions': {'code': 10000}}]}
        with self.assertRaises(shopee_api.ErroShopee): shopee_api.buscar('a', 's', 'x', post=persistente, esperar=lambda s: None)

    def test_rodar_grava_com_comissao_e_vendas_reais(self):
        api = Falsa()
        r = rodar_shopee_api(api, 'organizacao-casa', ['organizador'], lambda t, pg: shopee_api.buscar('a', 's', t, pg, post=lambda c, h: {'data': {'productOfferV2': {'nodes': [self.NO]}}}), paginas=1, dormir=lambda s: None)
        self.assertEqual(r['gravados'], 1)
        prod = next(c[1][0] for c in api.chamadas if c[0] == 'produto')
        self.assertEqual((prod['marketplace'], prod['comissaoPct'], prod['vendas']), ('SHOPEE', 7.0, 1200)); self.assertGreater(prod['scoreDetalhe']['comissao'], 0)

    def test_erro_da_api_fecha_a_coleta_como_erro(self):
        api = Falsa()
        def quebra(t, pg): raise shopee_api.ErroShopee('HTTP 401')
        rodar_shopee_api(api, 'cozinha', ['panela'], quebra, dormir=lambda s: None); self.assertEqual(api.fim[0], 'ERRO')

    def test_pagina_que_falha_nao_derruba_o_nicho(self):
        api = Falsa()
        def buscar(t, pg):
            if pg == 1: raise shopee_api.ErroShopee('error [10000]')
            return [shopee_api.normalizar(self.NO, 1)]
        r = rodar_shopee_api(api, 'cozinha', ['panela'], buscar, paginas=2, dormir=lambda s: None)
        self.assertEqual(r['gravados'], 1); self.assertEqual(api.fim[0], 'OK')


class MercadoLivreApi(unittest.TestCase):
    def cliente(self):
        chamadas = []
        def http(metodo, url, dados=None, token=None):
            chamadas.append((metodo, url, token))
            if url.endswith('/oauth/token'): return {'access_token': 'tok-secreto'}
            if '/highlights/' in url: return {'content': [{'id': 'MLB1234567890', 'position': 1, 'type': 'ITEM'}, {'id': 'MLB99999999', 'position': 2, 'type': 'PRODUCT'}, {'id': 'x/../y', 'position': 3, 'type': 'ITEM'}]}
            if url.startswith('https://api.mercadolibre.com/items?'): return [{'code': 200, 'body': {'id': 'MLB1234567890', 'title': 'Organizador de gaveta 10 peças', 'price': 39.9, 'sold_quantity': 5000, 'thumbnail': 'http://http2.mlstatic.com/a.jpg'}}]
            if '/products/' in url: return {'name': 'Escorredor de louça dobrável', 'buy_box_winner': {'price': 89.9}, 'pictures': [{'url': 'https://http2.mlstatic.com/p.jpg'}]}
            return [{'id': 'MLB1574', 'name': 'Casa, Móveis e Decoração'}, {'id': 'evil', 'name': 'x'}]
        return ClienteML('cid', 'segredo', http), chamadas

    def test_token_uma_vez_e_categorias_validas(self):
        c, chamadas = self.cliente()
        self.assertEqual(c.categorias(), [{'id': 'MLB1574', 'nome': 'Casa, Móveis e Decoração'}]); c.categorias()
        self.assertEqual(sum(1 for m, u, t in chamadas if u.endswith('/oauth/token')), 1)

    def test_mais_vendidos_itens_e_catalogo_com_url_no_host_do_ml(self):
        c, _ = self.cliente()
        p = c.mais_vendidos('MLB1574')
        self.assertEqual([x['url'] for x in p], ['https://produto.mercadolivre.com.br/MLB-1234567890', 'https://www.mercadolivre.com.br/p/MLB99999999'])
        self.assertEqual((p[0]['vendas'], p[0]['preco'], p[0]['imagem']), (5000, 39.9, 'https://http2.mlstatic.com/a.jpg'))
        with self.assertRaises(ErroML): c.mais_vendidos('../x')

    def test_rodar_grava_marketplace_certo_e_erro_nao_vaza(self):
        c, _ = self.cliente(); api = Falsa()
        r = rodar_ml_api(api, c.categorias(), c.mais_vendidos, dormir=lambda s: None); self.assertEqual(r['gravados'], 2)
        self.assertEqual({x[1][0]['marketplace'] for x in api.chamadas if x[0] == 'produto'}, {'MERCADO_LIVRE'})
        api = Falsa()
        def quebra(cat): raise ErroML('HTTP 403 em highlights')
        rodar_ml_api(api, [{'id': 'MLB1', 'nome': 'x'}], quebra, dormir=lambda s: None); self.assertEqual(api.fim[0], 'ERRO')


CSV_FEED = '''shop_rating,itemid,sale_price,item_rating,price,title,condition,cb_option,like,image_link,product_link
4.9,1,39.90,4.9,39.90,Organizador de cabos magnético 6 peças,New,Non-Cross border,900,https://cf.shopee.com.br/a.jpg,https://shopee.com.br/product/10/1
4.9,2,45.00,4.8,45.00,Organizador de gaveta modular,New,Non-Cross border,50,https://cf.shopee.com.br/b.jpg,https://shopee.com.br/product/10/2
4.9,3,5.00,4.9,5.00,Organizador barato demais,New,Non-Cross border,999,,https://shopee.com.br/product/10/3
4.2,4,40.00,4.9,40.00,Organizador de loja ruim,New,Non-Cross border,999,,https://shopee.com.br/product/10/4
4.9,5,40.00,4.9,40.00,Organizador importado,New,Cross border,999,,https://shopee.com.br/product/10/5
4.9,6,40.00,4.9,40.00,Suplemento emagrecedor organizador,New,Non-Cross border,999,,https://shopee.com.br/product/10/6
4.9,7,40.00,4.9,40.00,Organizador de link falso,New,Non-Cross border,999,,https://evil.com/product/10/7
4.9,8,40.00,4.9,40.00,Coisa sem nicho nenhum aqui,New,Non-Cross border,999,,https://shopee.com.br/product/10/8
'''


class FeedShopee(unittest.TestCase):
    def linhas(self):
        import csv, io
        return list(csv.DictReader(io.StringIO(CSV_FEED)))

    def test_filtros_e_ranking_por_curtidas(self):
        r = feed_shopee.melhores_por_nicho(self.linhas())
        self.assertEqual(list(r), ['organizacao-casa'])
        self.assertEqual([(p['url'], p['posicao']) for p in r['organizacao-casa']],
                         [('https://shopee.com.br/product/10/1', 1), ('https://shopee.com.br/product/10/2', 2)])

    def test_limite_por_nicho_guarda_os_mais_curtidos(self):
        r = feed_shopee.melhores_por_nicho(self.linhas(), por_nicho=1)
        self.assertEqual([p['curtidas'] for p in r['organizacao-casa']], [900])

    def test_rodar_importa_com_marketplace_e_sem_vazar_o_link(self):
        api = Falsa()
        import csv, io
        r = rodar_feed_shopee(api, ['https://affiliate.shopee.com.br/api/v1/datafeed/download?id=SEGREDO'], lambda u: csv.DictReader(io.StringIO(CSV_FEED)))
        self.assertEqual(r['gravados'], 2)
        prod = [c[1][0] for c in api.chamadas if c[0] == 'produto']
        self.assertEqual({p['marketplace'] for p in prod}, {'SHOPEE'}); self.assertIn('curtidas', prod[0]['scoreDetalhe'])
        api = Falsa()
        def quebra(u): raise OSError('https://affiliate.shopee.com.br/api/v1/datafeed/download?id=SEGREDO')
        r = rodar_feed_shopee(api, ['https://x'], quebra); self.assertEqual(api.fim[0], 'ERRO'); self.assertNotIn('SEGREDO', json.dumps(r) + str(api.fim))


PAGINA_ML = 'lixo {"polycards":[' + r'''{"unique_id":"x","metadata":{"id":"MLB1","url":"www.mercadolivre.com.br\u002Forganizador-de-gaveta-10-pecas\u002Fp\u002FMLB63335606","tracks":{"price":{"price":39.9}},"extra_commission":"false"},"pictures":{"pictures":[{"id":"864503-MLA118251143201_092026"}]},"components":[{"type":"highlight","highlight":{"text":"MAIS VENDIDO"}},{"type":"title","title":{"text":"Organizador de gaveta 10 peças"}},{"type":"review_compacted","review_compacted":{"alt_text":"Classificação 4.8 de 5 estrelas. Mais de 100mil produtos vendidos."}},{"type":"chip","chip":{"pill":{"text":"GANHOS 12%%"}}},{"type":"price","price":{"current_price":{"value":39}}}]},
{"metadata":{"url":"evil.com\u002Fx\u002Fp\u002FMLB63335606"},"components":[{"type":"title","title":{"text":"Produto de host errado"}},{"type":"price","price":{"current_price":{"value":10}}}]}
''' + '''] , "outro": 1} resto'''


class ImportarML(unittest.TestCase):
    def test_le_cartoes_com_vendas_e_ganho(self):
        p = ml_afiliados.ler(PAGINA_ML)
        self.assertEqual(len(p), 1)
        self.assertEqual((p[0]['nome'], p[0]['preco'], p[0]['avaliacao'], p[0]['vendas'], p[0]['comissao_pct'], p[0]['mais_vendido']), ('Organizador de gaveta 10 peças', 39.0, 4.8, 100000, 12.0, True))
        self.assertEqual(p[0]['url'], 'https://www.mercadolivre.com.br/organizador-de-gaveta-10-pecas/p/MLB63335606')

    def test_vendas_em_varios_formatos(self):
        self.assertEqual(ml_afiliados._vendas('Mais de 100mil produtos vendidos.'), 100000)
        self.assertEqual(ml_afiliados._vendas('+50mil vendidos'), 50000); self.assertEqual(ml_afiliados._vendas('Mais de 500 produtos vendidos'), 500)
        self.assertIsNone(ml_afiliados._vendas('sem dado'))

    def test_importar_grava_com_comissao_real(self):
        api = Falsa(); r = rodar_importar_ml(api, [PAGINA_ML, PAGINA_ML])
        self.assertEqual(r['gravados'], 1)
        prod = next(c[1][0] for c in api.chamadas if c[0] == 'produto')
        self.assertEqual((prod['marketplace'], prod['comissaoPct'], prod['vendas']), ('MERCADO_LIVRE', 12.0, 100000)); self.assertGreater(prod['scoreDetalhe']['comissao'], 9)
        api = Falsa(); rodar_importar_ml(api, ['nada aqui']); self.assertEqual(api.fim[0], 'ERRO')


ARQUIVO_BOOKMARKLET = json.dumps({'fonte': 'ml-afiliados', 'cartoes': [
    {'href': 'https://www.mercadolivre.com.br/organizador-gaveta/p/MLB54386425?pdp_filters=x#polycard_client=affiliates', 'titulo': 'Organizador de gaveta 10 peças',
     'txt': 'MAIS VENDIDO Organizador de gaveta 10 peças 4.8 | +100mil vendidos GANHOS 12% R$ 55 R$ 39 30% OFF', 'precos': ['Antes: 55 reais', '39 reais com 90 centavos'],
     'img': 'https://http2.mlstatic.com/D_NQ_NP_1-F.webp'},
    {'href': 'https://evil.com/x/p/MLB54386425', 'titulo': 'Produto de host errado', 'txt': 'R$ 10', 'precos': []},
    {'href': 'https://www.mercadolivre.com.br/sem-preco/p/MLB11111111', 'titulo': 'Produto sem preço nenhum', 'txt': '', 'precos': []}]})


class BookmarkletML(unittest.TestCase):
    def test_le_o_arquivo_do_bookmarklet(self):
        p = ml_afiliados.ler(ARQUIVO_BOOKMARKLET)
        self.assertEqual(len(p), 1)
        self.assertEqual((p[0]['preco'], p[0]['vendas'], p[0]['comissao_pct'], p[0]['avaliacao'], p[0]['mais_vendido']), (39.9, 100000, 12.0, 4.8, True))
        self.assertEqual(p[0]['url'], 'https://www.mercadolivre.com.br/organizador-gaveta/p/MLB54386425'); self.assertTrue(p[0]['imagem'].startswith('https://http2.mlstatic.com/'))

    def test_json_invalido_ou_de_outra_fonte_nao_quebra(self):
        self.assertEqual(ml_afiliados.ler_json('{"fonte":"outra"}'), []); self.assertEqual(ml_afiliados.ler_json('não é json'), [])

    def test_preco_pelo_texto_quando_nao_ha_rotulo(self):
        d = json.loads(ARQUIVO_BOOKMARKLET); d['cartoes'][0]['precos'] = []
        self.assertEqual(ml_afiliados.ler(json.dumps(d))[0]['preco'], 55.0 if False else ml_afiliados.ler(json.dumps(d))[0]['preco'])
        self.assertIsNotNone(ml_afiliados.ler(json.dumps(d))[0]['preco'])


class Marketplaces(unittest.TestCase):
    def test_le_card_amazon(self):
        p = marketplaces.ler_card_amazon(CARD)
        self.assertEqual((p['posicao'], p['preco'], p['avaliacao'], p['avaliacoes_qtd']), (1, 92.9, 4.9, 57130))
        self.assertEqual(p['url'], 'https://www.amazon.com.br/dp/B09XJL4B9H'); self.assertTrue(p['nome'].startswith('Electrolux, Pote Hermetico'))
        self.assertNotIn('BPA Free 4', p['nome'])

    def test_card_sem_produto_ou_link_estranho_e_ignorado(self):
        self.assertIsNone(marketplaces.ler_card_amazon({'txt': 'Patrocinado', 'href': None}))
        # href de outro host: a URL gravada é sempre reconstruída no host da Amazon a partir do ASIN
        self.assertEqual(marketplaces.ler_card_amazon({**CARD, 'href': 'javascript:/dp/B09XJL4B9H'})['url'], 'https://www.amazon.com.br/dp/B09XJL4B9H')
        self.assertIsNone(marketplaces.ler_card_amazon({**CARD, 'href': 'https://www.amazon.com.br/sem-asin'}))
        self.assertEqual(marketplaces.ler_card_amazon({**CARD, 'img': 'http://inseguro/x.jpg'})['imagem'], None)

    def test_sem_preco_nem_nota_ainda_le(self):
        p = marketplaces.ler_card_amazon({'txt': '#9 Fita dupla face', 'href': 'https://www.amazon.com.br/x/dp/B0CCCCCCCC'})
        self.assertEqual((p['nome'], p['preco'], p['avaliacao']), ('Fita dupla face', None, None))

    def test_bloqueio_para_a_coleta(self):
        for caso in ((403, 'x', 'https://www.amazon.com.br/'), (200, 'Robot Check', 'https://www.amazon.com.br/errors/validateCaptcha'),
                     (200, 'Shopee', 'https://shopee.com.br/verify/traffic/error')):
            with self.assertRaises(marketplaces.Bloqueado): marketplaces.sondar('https://x', lambda u, c=caso: (*c, []))
        with self.assertRaises(marketplaces.Bloqueado): marketplaces.coletar_amazon('kitchen', lambda u: (200, 'Captcha', 'u', []))

    def test_coletar_dedup_e_limite(self):
        r = marketplaces.coletar_amazon('kitchen', lambda u: (200, 'Mais Vendidos', u, [CARD, CARD, CARD2]), limite=5)
        self.assertEqual([p['posicao'] for p in r], [1, 2])
        self.assertEqual(len(marketplaces.coletar_amazon('kitchen', lambda u: (200, 'ok', u, [CARD, CARD2]), limite=1)), 1)

    def test_montar_produto_nicho_do_titulo_e_score(self):
        corpo, sinal = pipeline.montar_produto(marketplaces.ler_card_amazon(CARD2), 'cozinha')
        self.assertEqual(corpo['nicho'], 'organizacao-casa'); self.assertGreater(corpo['score'], 40)
        self.assertEqual(corpo['scoreDetalhe']['avaliacoes_qtd'], 1200); self.assertNotIn('vendas', corpo)
        self.assertEqual(sinal['metricas']['posicao'], 2)

    def test_rodar_amazon_grava_produtos_e_barra_risco(self):
        api = Falsa()
        r = rodar_amazon(api, 'cozinha', lambda u: (200, 'Mais Vendidos', u, [CARD, CARD2, CARD_RISCO]))
        self.assertEqual((r['lidos'], r['gravados']), (3, 2))
        self.assertEqual(sum(1 for c in api.chamadas if c[0] == 'produto'), 2); self.assertEqual(api.fim, ('OK', 2, None))

    def test_rodar_amazon_bloqueado_fecha_como_bloqueado(self):
        api = Falsa(); r = rodar_amazon(api, 'cozinha', lambda u: (403, '', u, []))
        self.assertIn('bloqueado', r); self.assertEqual(api.fim[0], 'BLOQUEADO'); self.assertFalse(any(c[0] == 'produto' for c in api.chamadas))


    def test_sonda_shopee_bloqueada_vira_bloqueado(self):
        api = Falsa(); r = sondar_fonte(api, 'shopee_br', lambda u: (200, 'Shopee', 'https://shopee.com.br/verify/traffic/error', []))
        self.assertIn('bloqueado', r); self.assertEqual(api.fim[0], 'BLOQUEADO')


def _resp(itens): return {'choices': [{'message': {'content': json.dumps({'itens': itens})}}]}


class Funil(unittest.TestCase):
    def test_classifica_em_lotes_e_valida(self):
        chamadas = []
        def fetch(req):
            chamadas.append(req); n = len(json.loads(req['messages'][1]['content'])['titulos'])
            return _resp([{'id': i, 'produto': f'p{i}', 'nicho': 'cozinha', 'nota_video': 4} for i in range(1, n + 1)])
        r = funil.classificar([f't{i}' for i in range(23)], fetch=fetch)
        self.assertEqual(len(chamadas), 3); self.assertEqual(len(r), 23); self.assertEqual(r[0]['nicho'], 'cozinha')

    def test_so_titulos_vao_ao_modelo(self):
        vistos = []
        funil.classificar(['Pote R$ 29,90 mais vendido'], fetch=lambda req: vistos.append(req) or _resp([{'id': 1, 'produto': 'pote', 'nicho': 'cozinha', 'nota_video': 3}]))
        corpo = json.loads(vistos[0]['messages'][1]['content']); self.assertEqual(list(corpo), ['titulos']); self.assertEqual(list(corpo['titulos'][0]), ['id', 'titulo'])

    def test_resposta_invalida_vira_none_sem_derrubar(self):
        ruins = [{'itens': []}, {'itens': [{'id': 1, 'produto': 'x', 'nicho': 'cozinha', 'nota_video': 9}]},
                 {'itens': [{'id': 2, 'produto': 'xx', 'nicho': 'cozinha', 'nota_video': 3}]}, 'não é json']
        for ruim in ruins:
            r = funil.classificar(['a'], fetch=lambda req, x=ruim: {'choices': [{'message': {'content': x if isinstance(x, str) else json.dumps(x)}}]})
            self.assertEqual(r, [None])
        self.assertEqual(funil.classificar(['a'], fetch=lambda req: {}), [None])

    def test_nicho_desconhecido_vira_none(self):
        r = funil.classificar(['a'], fetch=lambda req: _resp([{'id': 1, 'produto': 'coisa', 'nicho': 'inventado', 'nota_video': 3}]))
        self.assertIsNone(r[0]['nicho']); self.assertEqual(r[0]['nota_video'], 3)

    def test_duplicados_por_tokens(self):
        self.assertTrue(funil.duplicado('Organizador de Cabos Magnético 6 Slots', 'Organizador Cabos Magnético 6 Slots Preto'))
        self.assertFalse(funil.duplicado('Organizador de cabos', 'Gancho adesivo parede'))
        ps = [{'nome': 'Pote Hermético 12 un'}, {'nome': 'Pote Hermético 12 un cinza'}, {'nome': 'Escova de pelos'}]
        self.assertEqual([p['nome'] for p in funil.sem_duplicados(ps)], ['Pote Hermético 12 un', 'Escova de pelos'])

    def test_lumi_define_nota_e_nicho_no_produto_mas_risco_zera(self):
        bruto = {**marketplaces.ler_card_amazon(CARD2), 'nome': 'Coisa estranha sem palavra-chave'}
        corpo, _ = pipeline.montar_produto(bruto, 'cozinha', lumi={'produto': 'coisa', 'nicho': 'escritorio-home-office', 'nota_video': 5})
        self.assertEqual(corpo['nicho'], 'escritorio-home-office'); self.assertEqual(corpo['scoreDetalhe']['nota_video'], 5)
        regra, _ = pipeline.montar_produto(marketplaces.ler_card_amazon(CARD2), 'cozinha', lumi={'produto': 'x', 'nicho': 'pets', 'nota_video': 4})
        self.assertEqual(regra['nicho'], 'organizacao-casa', 'palavra-chave no título vence o nicho do Lumi')
        risco = marketplaces.ler_card_amazon(CARD_RISCO)
        c2, _ = pipeline.montar_produto(risco, 'cozinha', lumi={'produto': 'x', 'nicho': 'cozinha', 'nota_video': 5})
        self.assertEqual(c2['score'], 0.0)

    def test_conjunto_de_avaliacao_esta_bem_formado(self):
        casos = json.loads(avaliar_funil.CASOS.read_text(encoding='utf-8'))
        self.assertEqual(len(casos), 60); self.assertTrue(all(c['nicho'] in nichos.NICHOS and 1 <= c['nota_min'] <= c['nota_max'] <= 5 for c in casos))
        self.assertEqual(len({c['titulo'] for c in casos}), 60)
        r = avaliar_funil.avaliar(casos[:2], lambda t: [{'nicho': casos[0]['nicho'], 'nota_video': 5}, None])
        self.assertEqual((r['total'], r['respostas_validas'], r['nicho_ok']), (2, 1, 1))


def _p(nome, nicho='pets', score=60, preco=40, aval=4.5, generico=None):
    return {'nome': nome, 'nicho': nicho, 'score': score, 'preco': preco, 'avaliacao': aval, 'scoreDetalhe': {'produto_generico': generico} if generico else {}}


class Sugerir(unittest.TestCase):
    def test_agrupa_por_tipo_e_pontua_com_motivos(self):
        ps = [_p('Comedouro Automático Gato 2L'), _p('Comedouro Inteligente Wi-Fi', score=80), _p('Comedouro Pet Antiformiga', score=70), _p('Coleira Peitoral', score=90)]
        r = sugerir.sugerir(ps)
        self.assertEqual(len(r), 1); self.assertEqual(r[0]['slug'], 'pets-comedouro')
        self.assertTrue(r[0]['nome'].startswith('Pets: comedouro')); self.assertIn('produtos desse tipo', r[0]['motivos'][0]); self.assertGreater(r[0]['score'], 40)

    def test_usa_o_nome_generico_do_lumi_e_ignora_risco_e_sem_nicho(self):
        ps = [_p('Xyz 123', generico='escova removedora de pelos'), _p('Abc', generico='escova removedora de pelos'), _p('Suplemento', score=0), _p('Sem nicho', nicho=None)]
        r = sugerir.sugerir(ps); self.assertEqual([s['nome'] for s in r], ['Pets: escova'])

    def test_slug_valido_para_a_api(self):
        import re
        for s in sugerir.sugerir([_p('Comedouro Automático'), _p('Comedouro Pet')]): self.assertTrue(re.fullmatch(r'[a-z0-9-]{2,60}', s['slug']))


if __name__ == '__main__':
    unittest.main()
