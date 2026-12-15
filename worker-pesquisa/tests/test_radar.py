import json
import unittest
from datetime import datetime, timezone

from arara_pesquisa.radar import sugerir, avaliar_funil, coletores, funil, marketplaces, nichos, pipeline, score
from arara_pesquisa.radar.__main__ import rodar, rodar_amazon, semear, sondar_fonte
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
        self.assertEqual(len(nichos.NICHOS), 15)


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
    def test_semear_envia_os_15(self):
        api = Falsa(); self.assertEqual(semear(api), 15); self.assertEqual(sum(1 for c in api.chamadas if c[0] == 'nicho'), 15)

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
