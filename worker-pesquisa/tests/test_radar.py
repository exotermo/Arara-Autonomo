import json
import unittest
from datetime import datetime, timezone

from arara_pesquisa.radar import coletores, nichos, score
from arara_pesquisa.radar.__main__ import rodar, semear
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


if __name__ == '__main__':
    unittest.main()
