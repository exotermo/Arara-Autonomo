import json
import math
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "esteira"), str(RAIZ / "worker")]
import midia  # noqa: E402
import worker  # noqa: E402


def wav_seno(caminho, segundos_som, segundos_silencio, taxa=24000):
    with wave.open(str(caminho), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(taxa)
        som = [int(12000 * math.sin(2 * math.pi * 300 * i / taxa)) for i in range(int(segundos_som * taxa))]
        w.writeframes(struct.pack(f"<{len(som)}h", *som) + b"\0\0" * int(segundos_silencio * taxa))


class MidiaTest(unittest.TestCase):
    def test_blocos_juntam_destaques_do_mesmo_texto(self):
        ev = [{"ini": 0.4, "fim": 0.7, "texto": "Ufa,"}, {"ini": 0.7, "fim": 1.0, "texto": "Vulto do\nBanheiro", "destaque": [0, 5]},
              {"ini": 1.0, "fim": 1.1, "texto": "Vulto do\nBanheiro", "destaque": [6, 8]}, {"ini": 5.0, "fim": 5.5, "texto": "Vulto do\nBanheiro"}]
        b = midia.blocos_legenda(ev)
        self.assertEqual([(x["ini"], x["fim"], x["texto"]) for x in b], [(0.4, 0.7, "Ufa,"), (0.7, 1.1, "Vulto do Banheiro"), (5.0, 5.5, "Vulto do Banheiro")])

    def test_fala_junta_palavras_proximas_e_aplica_atraso(self):
        pal = [{"inicio": 0.0, "fim": 0.3}, {"inicio": 0.4, "fim": 0.8}, {"inicio": 3.0, "fim": 3.4}]
        self.assertEqual(midia.trechos_fala(pal, 0.35), [[0.35, 1.15], [3.35, 3.75]])

    def test_picos_seguem_o_som_com_atraso(self):
        with tempfile.TemporaryDirectory() as t:
            w = Path(t) / "n.wav"; wav_seno(w, 1.0, 1.0)
            p = midia.picos(w, atraso=0.5, duracao_video=3.0)
        self.assertEqual(len(p), 3 * midia.PICOS_POR_S + 1)
        self.assertLess(max(p[:20]), 5)                    # antes do atraso: silêncio
        self.assertGreater(min(p[30:70]), 80)              # durante o som
        self.assertLess(max(p[85:]), 5)                    # depois do som: silêncio

    def test_worker_publica_uma_vez_por_pacote(self):
        class Api:
            def __init__(self): self.vistos = []
            def editor_midia(self, pid, corpo): self.vistos.append((pid, sorted(corpo)))
        with tempfile.TemporaryDirectory() as t:
            pid = "11111111-1111-1111-1111-111111111111"
            pasta = Path(t) / f"{pid}-v2"; saida = pasta / "saida"; saida.mkdir(parents=True)
            (pasta / "pacote.json").write_text(json.dumps({"visual": {"atraso": 0.35}}))
            (saida / "placa.mov").write_bytes(b"x")
            (saida / "legendas_eventos.json").write_text(json.dumps([{"ini": 0.4, "fim": 0.7, "texto": "Oi"}]))
            (saida / "palavras.json").write_text(json.dumps({"duracao": 1.0, "palavras": [{"palavra": "Oi", "inicio": 0.05, "fim": 0.35}]}))
            wav_seno(saida / "narracao.wav", 1.0, 0.0)
            api = Api()
            self.assertEqual(worker.publicar_midia(api, t, lambda *_: None), 1)
            self.assertEqual(worker.publicar_midia(api, t, lambda *_: None), 0)   # marcador impede repetir
            self.assertEqual(api.vistos, [(pid, ["atraso", "fala", "legendas", "picos"])])


if __name__ == "__main__":
    unittest.main()


class LegendaTextoTest(unittest.TestCase):
    ASS = ("[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
           "Dialogue: 0,0:00:00.50,0:00:00.80,Fala,,0,0,0,,{\\c&H0000E6FF&}Oi {\\c&H00FFFFFF&}gente\n"
           "Dialogue: 0,0:00:00.80,0:00:01.50,Fala,,0,0,0,,Oi {\\c&H0000E6FF&}gente\n"
           "Dialogue: 0,0:00:03.00,0:00:04.00,Fala,,0,0,0,,outra fala\n")

    def test_troca_junta_as_falas_do_bloco_e_preserva_as_outras(self):
        import editar
        r = editar.ass_com_textos(self.ASS, [(0.5, 1.5, "Olá, pessoal")])
        falas = [ln for ln in r.splitlines() if ln.startswith("Dialogue:")]
        self.assertEqual(len(falas), 2)
        self.assertTrue(any(ln.endswith(",,Olá, pessoal") and "0:00:00.50,0:00:01.50" in ln for ln in falas))
        self.assertTrue(any(ln.endswith("outra fala") for ln in falas))

    def test_edl_valida_legenda_texto(self):
        import edl
        ok = edl.validar({"versao": 1, "itens": [{"id": "a", "tipo": "legenda_texto", "bloco": 2, "texto": "  Novo   texto "}]}, 28.0)
        self.assertEqual(ok["itens"][0]["texto"], "Novo texto")
        for ruim in ({"bloco": -1, "texto": "x"}, {"bloco": 1, "texto": ""}, {"bloco": 1, "texto": "{\\an8}oi"}, {"bloco": 1, "texto": "a" * 121}, {"bloco": "1", "texto": "x"}):
            with self.assertRaises(edl.ErroEDL):
                edl.validar({"versao": 1, "itens": [{"id": "a", "tipo": "legenda_texto", **ruim}]}, 28.0)
        with self.assertRaises(edl.ErroEDL):   # dois itens para o mesmo bloco
            edl.validar({"versao": 1, "itens": [{"id": "a", "tipo": "legenda_texto", "bloco": 1, "texto": "x"}, {"id": "b", "tipo": "legenda_texto", "bloco": 1, "texto": "y"}]}, 28.0)

    def test_trocas_do_worker_usam_os_blocos_do_painel(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "legendas_eventos.json").write_text(json.dumps([{"ini": 0.4, "fim": 0.7, "texto": "Ufa,"}, {"ini": 0.7, "fim": 1.0, "texto": "Oi gente"}]))
            edl_ = {"itens": [{"id": "a", "tipo": "legenda_texto", "bloco": 1, "texto": "Fala, gente"}, {"id": "b", "tipo": "legenda_texto", "bloco": 9, "texto": "fora"}]}
            self.assertEqual(worker.trocas_de_legenda(t, edl_), [(0.7, 1.0, "Fala, gente")])


class AmostrasTest(unittest.TestCase):
    def test_publica_musicas_e_efeitos_uma_vez(self):
        class Api:
            def __init__(self): self.env = []
            def editor_amostra(self, tipo, ident, caminho, sha, tamanho):
                assert Path(caminho).stat().st_size == tamanho
                self.env.append((tipo, ident, tamanho))
        with tempfile.TemporaryDirectory() as t:
            mus = Path(t) / "musica"; mus.mkdir()
            wav_seno(mus / "a.wav", 3.0, 0.0)
            (mus / "catalogo.json").write_text(json.dumps({"faixas": [{"id": "faixa-a", "nome": "A", "arquivo": "a.wav", "licenca": "teste"},
                                                                       {"id": "sem-licenca", "nome": "B", "arquivo": "a.wav", "licenca": ""}]}))
            original = worker.pasta_musicas
            worker.pasta_musicas = lambda: mus
            try:
                api = Api()
                n = worker.publicar_amostras(api, Path(t) / "prod", lambda *_: None)
                self.assertEqual(n, 1 + 5)                                   # 1 música liberada + 5 efeitos; a sem licença fica de fora
                self.assertEqual(sorted(x[1] for x in api.env if x[0] == "musica"), ["faixa-a"])
                self.assertTrue(all(x[2] < 3 << 20 for x in api.env))
                self.assertEqual(worker.publicar_amostras(api, Path(t) / "prod", lambda *_: None), 0)   # nada mudou: não reenvia
            finally:
                worker.pasta_musicas = original
