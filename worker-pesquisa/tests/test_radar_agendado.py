"""Coleta agendada (marco 112): fontes puladas sem credencial, falha isolada, Lumi sobe e desce, fim informado à API;
comissão estimada da Amazon; cache e orçamento do Lumi."""
import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

from arara_pesquisa.radar import agendado, comissao, funil, pipeline, score


class ApiFalsa:
    def __init__(self, vez):
        self.vez, self.chamadas = vez, []

    shopee = False

    def get(self, caminho):
        return {'existe': True} if self.shopee and 'credenciais/shopee' in caminho else {}

    def post(self, caminho, corpo):
        self.chamadas.append((caminho, corpo))
        return self.vez if caminho.endswith('/vez') else {'ok': True}


class Agendado(unittest.TestCase):
    def test_comandos_pulam_fonte_sem_credencial(self):
        c = dict(agendado.comandos(['amazon_br', 'shopee_feed', 'shopee_api', 'youtube'], {'SHOPEE_FEED_URLS': 'x'}, lumi=True))
        self.assertEqual(c['amazon_br'], ['rodar', '--fonte', 'amazon_br', '--profundo', '--lumi'])
        self.assertEqual(c['shopee_feed'][-1], '--lumi')
        self.assertIsNone(c['shopee_api']); self.assertIsNone(c['youtube'])

    def test_shopee_api_liga_com_a_credencial_da_plataforma(self):
        c = dict(agendado.comandos(['shopee_api'], {}, lumi=False, shopee_plataforma=True))
        self.assertEqual(c['shopee_api'], ['rodar', '--fonte', 'shopee_br', '--api'])
        api = ApiFalsa({}); self.assertFalse(agendado.shopee_na_plataforma(api))
        api.shopee = True; self.assertTrue(agendado.shopee_na_plataforma(api))
        self.assertEqual([r for r, _ in agendado.comandos(['amazon_br'], {}, False)], ['semear', 'amazon_br', 'ideias', 'sugerir'])

    def test_rodada_completa_com_falha_isolada(self):
        api = ApiFalsa({'rodar': True, 'fontes': ['amazon_br', 'google_trends', 'shopee_api'], 'lumi': True})
        eventos = []
        def rodar(argv, **kw):
            eventos.append(argv[3:5])
            return subprocess.CompletedProcess(argv, 1 if 'google_trends' in argv else 0)
        st = agendado.rodada(api, 'py', 'teste:1', subir=lambda: eventos.append('sobe') or 'lumi', descer=lambda p: eventos.append(('desce', p)), rodar=rodar)
        self.assertEqual(st, 'PARCIAL')
        self.assertEqual(eventos[0], 'sobe'); self.assertEqual(eventos[-1], ('desce', 'lumi'))
        fim = api.chamadas[-1]
        self.assertEqual(fim[0], '/api/v1/radar/agenda/fim')
        r = fim[1]['resumo']
        prog = [c[1]['progresso'] for c in api.chamadas if c[0].endswith('/progresso')]
        self.assertEqual([x['etapa'] for x in prog], ['semear', 'shopee_api', 'google_trends', 'amazon_br', 'ideias', 'sugerir', None])
        self.assertEqual((prog[2]['indice'], prog[2]['total']), (3, 6)); self.assertEqual(prog[2]['passos']['shopee_api']['status'], 'PULADA')
        self.assertEqual((r['amazon_br']['status'], r['google_trends']['status'], r['shopee_api']['status'], r['lumi']['status']), ('OK', 'ERRO', 'PULADA', 'OK'))

    def test_fora_da_vez_nao_roda(self):
        api = ApiFalsa({'rodar': False})
        self.assertIsNone(agendado.rodada(api, 'py', 'x', subir=self.fail, descer=self.fail, rodar=self.fail))

    def test_lumi_que_nao_sobe_nao_para_a_coleta(self):
        api = ApiFalsa({'rodar': True, 'fontes': ['google_trends'], 'lumi': True})
        argvs = []
        st = agendado.rodada(api, 'py', 'x', subir=lambda: None, descer=lambda p: None,
                             rodar=lambda argv, **kw: argvs.append(argv) or subprocess.CompletedProcess(argv, 0))
        self.assertEqual(st, 'OK')
        self.assertNotIn('--lumi', sum(argvs, []))
        self.assertEqual(api.chamadas[-1][1]['resumo']['lumi']['status'], 'NAO_SUBIU')

    def test_token_do_lumi_gerado_sem_apagar_o_resto(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {'LUMI_API_TOKEN': ''}):
            env = os.path.join(d, '.env')
            open(env, 'w').write('A=1\nLUMI_API_TOKEN=\n')
            from pathlib import Path
            tok = agendado.garantir_token_lumi(Path(env))
            linhas = open(env).read().splitlines()
            self.assertEqual(linhas, ['A=1', f'LUMI_API_TOKEN={tok}']); self.assertGreaterEqual(len(tok), 32)


class Comissao(unittest.TestCase):
    def test_amazon_estimada_pela_tabela(self):
        self.assertEqual(comissao.resolver({'departamento': 'beauty'}, 'AMAZON', 'amazon_br'), (13, 'TABELA'))
        self.assertEqual(comissao.resolver({'departamento': 'desconhecido'}, 'AMAZON', 'amazon_br'), (7, 'TABELA'))
        self.assertEqual(comissao.resolver({'comissao_pct': 9.5}, 'SHOPEE', 'shopee_br'), (9.5, 'API'))
        self.assertEqual(comissao.resolver({'comissao_pct': 12}, 'MERCADO_LIVRE', 'ml_afiliados'), (12, 'CENTRAL'))
        self.assertEqual(comissao.resolver({}, 'SHOPEE', 'shopee_br'), (None, None))

    def test_estimada_pesa_menos_que_a_real(self):
        real = score.comissao(12); est = score.comissao(12, estimada=True)
        self.assertEqual(real, 1.0); self.assertLess(est, real); self.assertGreater(est, score.comissao(None))

    def test_produto_amazon_sai_com_origem(self):
        corpo, _ = pipeline.montar_produto({'nome': 'Organizador de gaveta', 'url': 'https://www.amazon.com.br/dp/B000000001', 'preco': 50.0,
                                            'avaliacao': 4.6, 'avaliacoes_qtd': 300, 'departamento': 'home'}, 'organizacao-casa')
        self.assertEqual((corpo['comissaoPct'], corpo['comissaoOrigem']), (8, 'TABELA'))
        self.assertEqual(corpo['scoreDetalhe']['comissao_origem'], 'TABELA')


class CacheLumi(unittest.TestCase):
    def test_cache_e_orcamento(self):
        chamadas = []
        def fetch(pedido):
            ts = json.loads(pedido['messages'][1]['content'])['titulos']; chamadas.append(len(ts))
            return {'choices': [{'message': {'content': json.dumps({'itens': [{'id': t['id'], 'produto': 'coisa', 'nicho': None, 'nota_video': 4} for t in ts]})}}]}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {'ARARA_LUMI_CACHE': os.path.join(d, 'c.json'), 'ARARA_LUMI_ORCAMENTO': '12'}):
            funil._CACHE.update(arquivo=None, dados=None, gastos=0)
            r = funil.classificar([f'produto {i}' for i in range(15)], fetch=fetch)
            self.assertEqual(sum(chamadas), 12); self.assertEqual(sum(x is not None for x in r), 12)
            funil._CACHE.update(arquivo=None, dados=None, gastos=0)
            chamadas.clear()
            r = funil.classificar([f'produto {i}' for i in range(15)], fetch=fetch)
            self.assertEqual(sum(chamadas), 3, 'só os 3 que faltavam'); self.assertTrue(all(r))
        funil._CACHE.update(arquivo=None, dados=None, gastos=0)


class TempoDoLumi(unittest.TestCase):
    def test_para_de_chamar_o_lumi_depois_do_limite(self):
        chamadas, relogio = [], [100.0]
        def fetch(pedido):
            ts = json.loads(pedido['messages'][1]['content'])['titulos']; chamadas.append(len(ts)); relogio[0] += 50
            return {'choices': [{'message': {'content': json.dumps({'itens': [{'id': t['id'], 'produto': 'coisa', 'nicho': None, 'nota_video': 3} for t in ts]})}}]}
        with mock.patch.dict(os.environ, {'ARARA_LUMI_LIMITE_S': '60', 'ARARA_LUMI_CACHE': '', 'ARARA_LUMI_ORCAMENTO': '0'}), \
             mock.patch.object(funil.time, 'monotonic', lambda: relogio[0]):
            funil._CACHE.update(arquivo=None, dados=None, gastos=0, inicio=None)
            r = funil.classificar([f't{i}' for i in range(35)], fetch=fetch)
            funil._CACHE.update(inicio=None)
        self.assertEqual((len(chamadas), sum(x is not None for x in r), len(r)), (2, 20, 35))


class TempoDaColeta(unittest.TestCase):
    def test_amazon_por_ultimo_e_sugerir_sempre_roda(self):
        ordem = agendado.comandos(['amazon_br', 'google_trends'], {}, False)
        self.assertEqual([r for r, _ in ordem], ['semear', 'google_trends', 'amazon_br', 'ideias', 'sugerir'])
        vistos = {}
        def rodar(argv, timeout, env, **kw):
            vistos[argv[3]] = (argv, timeout, env)
            return subprocess.CompletedProcess(argv, 0)
        r = agendado.executar(ordem, 'py', rodar=rodar, limite_s=200)   # menos que a reserva do "sugerir"
        self.assertEqual(r['google_trends']['status'], 'SEM_TEMPO')
        self.assertEqual(r['sugerir']['status'], 'OK')
        vistos.clear(); agendado.executar(ordem, 'py', rodar=rodar)
        _, timeout, env = vistos['rodar']
        self.assertLessEqual(timeout, 2 * 3600 - 300); self.assertEqual(env['ARARA_AMAZON_LIMITE_S'], '4500')

    def test_rodizio_comeca_pelo_que_faltou(self):
        from pathlib import Path
        from arara_pesquisa.radar.__main__ import rodizio_amazon
        with tempfile.TemporaryDirectory() as d:
            arq, relogio, feitos = Path(d) / 'r.json', [1000.0], []
            def fazer(dep):
                feitos.append(dep); relogio[0] += 40
            for _ in range(2):
                rodizio_amazon(arq, ['a', 'b', 'c'], fazer, limite_s=60, agora=lambda: relogio[0])
            self.assertEqual(feitos, ['a', 'b', 'c', 'a'])
            self.assertEqual(rodizio_amazon(arq, ['a', 'b', 'c'], lambda d: False), [])

    def test_comando_amazon_profundo_percorre_o_rodizio(self):
        from arara_pesquisa.radar import __main__ as cli
        feitos = []
        class ApiNula:
            def desempenho(self): return {}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {'ARARA_AMAZON_RODIZIO': os.path.join(d, 'r.json')}), \
             mock.patch.object(cli, 'ApiRadar', ApiNula), mock.patch.object(cli.marketplaces, 'abrir_navegador', lambda: (None, lambda: None)), \
             mock.patch.object(cli, 'rodar_amazon_profundo', lambda api, dep, obter, classificar=None: feitos.append(dep)):
            cli.main(['rodar', '--fonte', 'amazon_br', '--profundo'])
        self.assertEqual(sorted(feitos), sorted(cli.marketplaces.DEPARTAMENTOS))


if __name__ == '__main__':
    unittest.main()


class ClienteTentaDeNovo(unittest.TestCase):
    def test_api_reiniciando_nao_derruba_a_coleta(self):
        import io, urllib.error
        from arara_pesquisa.radar.cliente import ApiRadar, ErroApi
        falhas = [urllib.error.URLError('recusada'), urllib.error.HTTPError('u', 502, 'x', {}, None)]
        class Resp(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self, *a): pass
        def abrir(req, timeout):
            if falhas: raise falhas.pop(0)
            return Resp(b'{"ok": true}')
        api = ApiRadar(token='x' * 40, base='http://teste', abrir=abrir); api.ESPERA = 0
        self.assertEqual(api._chamar('GET', '/x'), {'ok': True})
        def recusa(req, timeout): raise urllib.error.HTTPError('u', 400, 'x', {}, None)
        api = ApiRadar(token='x' * 40, base='http://teste', abrir=recusa); api.ESPERA = 0
        with self.assertRaises(ErroApi): api._chamar('GET', '/x')
