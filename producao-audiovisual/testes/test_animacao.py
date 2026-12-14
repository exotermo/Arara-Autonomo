"""Testes sem Blender da lógica da biblioteca de animação (visemas, piscadas, caminhada).

python3 -m unittest discover -s producao-audiovisual/testes -v
"""
import math
import sys
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "blender"))

from estudio import estilo  # noqa: E402
from estudio.animacao import logica  # noqa: E402


class Visemas(unittest.TestCase):
    def test_unidades_portugues(self):
        self.assertEqual(logica.unidades("cabo"), ["A", "M", "U"])          # 'o' final átono -> U
        self.assertEqual(logica.unidades("bateria"), ["M", "A", "E", "I", "A"])
        self.assertEqual(logica.unidades("quero"), ["E", "U"])               # 'qu' antes de e não abre U
        self.assertEqual(logica.unidades("também"), ["A", "M", "E"])         # 'm' final nasal não fecha
        self.assertEqual(logica.unidades("café"), ["A", "F", "E"])           # acento: E aberto mantido
        self.assertEqual(logica.unidades("Oi,"), ["O", "I"])

    def test_chaves_ordenadas_espacadas_e_fecham(self):
        pal = [{"palavra": "o", "inicio": 0.0, "fim": 0.08}, {"palavra": "meu", "inicio": 0.1, "fim": 0.3},
               {"palavra": "cabo", "inicio": 0.32, "fim": 0.7}, {"palavra": "acabou", "inicio": 1.5, "fim": 2.0}]
        ch = logica.visemas(pal, atraso=0.35)
        ts = [t for t, _, _ in ch]
        self.assertEqual(ts, sorted(ts))
        passo = estilo.FALA["min_quadros"] / estilo.FPS
        self.assertTrue(all(b - a >= passo - 1e-9 for a, b in zip(ts, ts[1:])))
        self.assertGreaterEqual(ts[0], 0.35)
        self.assertIsNone(ch[-1][1])                                          # termina em repouso
        # pausa de 0,8 s entre "cabo" e "acabou" fecha a boca no meio
        meio = [v for t, v, _ in ch if 0.7 + 0.35 < t < 1.5 + 0.35]
        self.assertIn(None, meio)

    def test_intensidade_limita_peso(self):
        ch = logica.visemas([{"palavra": "aaa", "inicio": 0, "fim": 0.3}], intensidade=3.0)
        self.assertTrue(all(p <= 1.0 for _, _, p in ch))


class BocaSoDoPersonagem(unittest.TestCase):
    def test_trechos_ignoram_narrador_e_unem_proximos(self):
        ws = [{"palavra": "a", "inicio": 0.0, "fim": 0.4, "quem": "narrador"},
              {"palavra": "b", "inicio": 1.0, "fim": 1.3, "quem": "personagem"},
              {"palavra": "c", "inicio": 1.4, "fim": 1.8, "quem": "personagem"},
              {"palavra": "d", "inicio": 3.0, "fim": 3.2, "quem": "narrador"}]
        self.assertEqual([[round(a, 2), round(b, 2)] for a, b in logica.trechos_de_fala(ws, 0.35)], [[1.2, 2.3]])

    def test_sem_quem_e_tudo_fala_dele(self):
        ws = [{"palavra": "a", "inicio": 0.0, "fim": 0.4}]
        self.assertEqual(len(logica.trechos_de_fala(ws, 0.0)), 1)


class Piscadas(unittest.TestCase):
    def test_respeita_bloqueios_e_intervalo(self):
        ts = logica.agenda_piscadas(0, 30, semente=7, bloqueios=[(10, 14)])
        self.assertTrue(ts)
        self.assertFalse(any(9.88 <= t <= 14.12 for t in ts))
        gaps = [b - a for a, b in zip(ts, ts[1:])]
        self.assertTrue(all(g >= estilo.PISCADA["intervalo"][0] - 1e-9 for g in gaps if g < 6))

    def test_deterministico(self):
        self.assertEqual(logica.agenda_piscadas(0, 20, 3), logica.agenda_piscadas(0, 20, 3))


class Andar(unittest.TestCase):
    CAMINHO = [(0.0, 0.0), (1.2, 0.0), (1.2, 1.0)]

    def setUp(self):
        self.plano = logica.planejar_andar(self.CAMINHO, 1.0)

    def test_pe_apoiado_nao_desliza(self):
        q = self.plano["quadros"]
        fs = sorted(q)
        for lado in ("e", "d"):
            for f0, f1 in zip(fs, fs[1:]):
                b0, b1 = q[f0]["balanca"], q[f1]["balanca"]
                if (b0 and b0[0] == lado) or (b1 and b1[0] == lado):
                    continue
                self.assertEqual(q[f0]["pes"][lado], q[f1]["pes"][lado], (lado, f0))

    def test_plantas_no_chao_e_chegada_no_fim(self):
        for lado in ("e", "d"):
            for _, pos in self.plano["plantas"][lado]:
                self.assertAlmostEqual(pos[2], 0.11)
        ultimo = self.plano["quadros"][max(self.plano["quadros"])]
        x, y, z, r = ultimo["raiz"]
        self.assertAlmostEqual(x, 1.2, places=6)
        self.assertAlmostEqual(y, 1.0, places=6)
        self.assertAlmostEqual(z, 0.0, places=6)
        # pés lado a lado no fim, separados ~2 x 0,095 e simétricos em relação à raiz
        pe, pd = ultimo["pes"]["e"], ultimo["pes"]["d"]
        self.assertAlmostEqual(math.dist(pe[:2], pd[:2]), 0.19, places=3)
        self.assertAlmostEqual(r, logica.rumo_de(0, 1))

    def test_pe_que_balanca_sobe(self):
        alturas = [d["pes"][d["balanca"][0]][2] for d in self.plano["quadros"].values() if d["balanca"]]
        self.assertGreater(max(alturas), 0.11 + 0.05)

    def test_para_local_inverte_rumo(self):
        raiz = (1.0, 2.0, 0.0, math.radians(90))
        lx, ly, lz = logica.para_local(raiz, (1.0, 2.0 - 0.5, 0.11))
        self.assertAlmostEqual(lz, 0.11)
        self.assertAlmostEqual(math.hypot(lx, ly), 0.5)

    def test_rumo_de(self):
        self.assertAlmostEqual(logica.rumo_de(0, -1), 0.0)               # frente padrão: -Y
        self.assertAlmostEqual(logica.rumo_de(1, 0), math.pi / 2)


if __name__ == "__main__":
    unittest.main()
