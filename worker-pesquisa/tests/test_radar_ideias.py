import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from arara_pesquisa.radar import ideias


class FakeApi:
    def __init__(self, itens): self.itens, self.gravadas = itens, []
    urgentes = None
    def ideias_pendentes(self, limite, urgentes=False):
        self.urgentes = urgentes
        return self.itens[:limite]
    def gravar_ideia(self, i, uso, ideia): self.gravadas.append((i, uso, ideia))
    cfg = None
    def ideias_config(self):
        if self.cfg == 'erro': raise RuntimeError('fora')
        return self.cfg


class Ideias(unittest.TestCase):
    def test_resposta_valida(self):
        r = ideias.ler_resposta('texto {"uso": "Organiza cabos soltos na mesa de trabalho", "ideia": "Fio enrolado no teclado atrapalha a reunião até o organizador entrar"} fim')
        self.assertEqual(r['uso'], 'Organiza cabos soltos na mesa de trabalho')

    def test_resposta_invalida(self):
        for t in ['', 'sem json', '{"uso": 1, "ideia": 2}', '{"uso": "curto", "ideia": "curto"}',
                  '{"uso": "Organiza cabos da mesa de trabalho", "ideia": "Só R$ 29 hoje para organizar tudo na sua mesa"}',
                  '{"uso": "Organiza cabos da mesa de trabalho", "ideia": "Garantido: cura a bagunça de uma vez por todas"}']:
            self.assertIsNone(ideias.ler_resposta(t), t)

    def test_foto_rejeita_http_e_rede_interna(self):
        for u in ['http://exemplo.com/a.jpg', 'https://127.0.0.1/a.jpg', 'https://localhost/a.jpg', 'https://10.0.0.5/a.jpg', 'ftp://x/a.jpg']:
            self.assertFalse(ideias.foto_valida(u), u)

    def test_baixar_foto_limites(self):
        class R:
            def __init__(s, tipo, dados): s.headers, s._d = {'Content-Type': tipo}, dados
            def read(s, n): return s._d[:n]
            def __enter__(s): return s
            def __exit__(s, *a): return False
        with tempfile.TemporaryDirectory() as d, mock.patch.object(ideias, 'foto_valida', return_value=True):
            self.assertIsNone(ideias.baixar_foto('https://x.test/a', d, abrir=lambda *a, **k: R('text/html', b'<html>')))
            self.assertIsNone(ideias.baixar_foto('https://x.test/a', d, abrir=lambda *a, **k: R('image/jpeg', b'x' * (ideias.MAX_FOTO + 5))))
            arq = ideias.baixar_foto('https://x.test/a', d, abrir=lambda *a, **k: R('image/png', b'\x89PNG'))
            self.assertEqual(arq.suffix, '.png')

    def test_gerar_usa_claude_com_leitura_da_foto(self):
        chamadas = []
        def exe(cmd, **k):
            chamadas.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, json.dumps({'result': '{"uso": "Mantém o café quente por horas na mesa", "ideia": "A xícara esfria três vezes durante a reunião até a caneca térmica salvar o café"}'}), '')
        r = ideias.gerar({'nome': 'Caneca térmica'}, Path('/tmp/x/produto.jpg'), executar=exe, cmd=['claude'])
        self.assertIn('café', r['ideia'])
        self.assertIn('--allowedTools', chamadas[0]); self.assertIn('Read', chamadas[0]); self.assertIn('/tmp/x', chamadas[0])
        self.assertEqual(chamadas[0][chamadas[0].index('--model') + 1], 'sonnet')

    def test_gerar_falha_devolve_none(self):
        self.assertIsNone(ideias.gerar({'nome': 'x'}, Path('/tmp/a.jpg'), executar=lambda c, **k: subprocess.CompletedProcess(c, 1, '{}', 'erro'), cmd=['claude']))
        def estoura(c, **k): raise subprocess.TimeoutExpired(c, 1)
        self.assertIsNone(ideias.gerar({'nome': 'x'}, Path('/tmp/a.jpg'), executar=estoura, cmd=['claude']))

    def test_rodar_isola_falhas_e_respeita_limite(self):
        api = FakeApi([{'id': f'p{i}', 'nome': f'Produto {i}', 'imagemUrl': 'https://x.test/i.jpg'} for i in range(5)])
        def gerar(p, foto, **k): return None if p['id'] == 'p1' else {'uso': 'Serve para algo útil no dia a dia', 'ideia': f"Ideia específica do {p['nome']} no dia a dia"}
        baixar = lambda url, pasta: Path(pasta) / 'f.jpg' if url else None
        with mock.patch.dict(os.environ, {'RADAR_IDEIAS_MAX': '3'}):
            self.assertEqual(ideias.rodar(api, gerar_ideia=gerar, baixar=baixar), (2, 3))
        self.assertEqual([g[0] for g in api.gravadas], ['p0', 'p2'])

    def test_fila_urgente_pede_so_urgentes_e_nao_fala_quando_vazia(self):
        api = FakeApi([])
        self.assertEqual(ideias.rodar(api, limite=3, urgentes=True), (0, 0))
        self.assertTrue(api.urgentes)

    def test_fila_urgente_do_agendado_sobrevive_a_erro(self):
        import threading
        from arara_pesquisa.radar import agendado
        parar, chamadas = threading.Event(), []
        def ideias_falhando(api, limite=None, urgentes=False):
            chamadas.append((limite, urgentes))
            if len(chamadas) == 1: raise RuntimeError('fora')
            parar.set()
        agendado.fila_urgente(object(), parar, intervalo=0, rodar_ideias=ideias_falhando)
        self.assertEqual(chamadas, [(3, True), (3, True)])

    def test_desligado_na_plataforma(self):
        api = FakeApi([{'id': 'p', 'nome': 'x', 'imagemUrl': 'https://x.test/i.jpg'}]); api.cfg = {'ativo': False}
        self.assertEqual(ideias.rodar(api), (0, 0))

    def test_configuracao_da_plataforma_vai_para_o_modelo(self):
        api = FakeApi([{'id': 'p0', 'nome': 'x', 'imagemUrl': 'https://x.test/i.jpg'}] * 5)
        api.cfg = {'ativo': True, 'maxPorRodada': 2, 'modelo': 'opus', 'tom': 'sério e direto', 'orientacoes': 'Evite humor com crianças'}
        vistos = []
        def gerar(p, foto, **k): vistos.append(k); return {'uso': 'Serve para algo útil no dia a dia', 'ideia': 'Ideia específica do produto no dia a dia'}
        self.assertEqual(ideias.rodar(api, gerar_ideia=gerar, baixar=lambda u, d: Path(d) / 'f.jpg'), (2, 2))
        self.assertEqual(vistos[0], {'modelo': 'opus', 'tom': 'sério e direto', 'orientacoes': 'Evite humor com crianças'})

    def test_sem_api_usa_ambiente(self):
        api = FakeApi([]); api.cfg = 'erro'
        with mock.patch.dict(os.environ, {'RADAR_IDEIAS': 'false'}):
            self.assertFalse(ideias.configuracao(api)['ativo'])

    def test_prompt_leva_tom_e_orientacoes(self):
        chamadas = []
        def exe(cmd, **k): chamadas.append(cmd); return subprocess.CompletedProcess(cmd, 1, '{}', '')
        ideias.gerar({'nome': 'x'}, Path('/tmp/a.jpg'), executar=exe, cmd=['claude'], modelo='haiku', tom='sério', orientacoes='Evite humor com crianças')
        pedido = chamadas[0][chamadas[0].index('-p') + 1]
        self.assertIn('Tom do vídeo: sério.', pedido); self.assertIn('Evite humor com crianças', pedido)
        self.assertEqual(chamadas[0][chamadas[0].index('--model') + 1], 'haiku')


if __name__ == '__main__':
    unittest.main()
