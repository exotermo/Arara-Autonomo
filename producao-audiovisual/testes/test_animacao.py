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
from estudio.animacao import ciclismo as C  # noqa: E402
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


class Pedalar(unittest.TestCase):
    """Bicicleta: a perna alcança o pedal sem esticar no limite, rodas e pedivela giram com a distância, a bicicleta
    anda pelo caminho e inclina para dentro da curva."""
    def setUp(self):
        self.s = C.escala_para()

    def test_escala_deixa_a_perna_quase_esticada_embaixo(self):
        self.assertTrue(0.6 < self.s < 0.8, self.s)
        self.assertLessEqual(C.extensao_max(self.s), 0.931)
        self.assertGreater(C.extensao_max(self.s), 0.9)
        self.assertLessEqual(C.extensao_max(self.s, lambda phi: C.raiz_em_pe(self.s, phi)), 0.961)
        self.assertGreater(C.extensao_max(1.0), 1.0, "a bicicleta do acervo sem escala fica grande demais para o boneco")

    def test_em_pe_o_quadril_sai_do_selim_e_vai_para_a_frente(self):
        sent = C.raiz_sentado(self.s)
        for i in range(12):
            r = C.raiz_em_pe(self.s, 2 * math.pi * i / 12)
            self.assertGreater(r[2], sent[2] + 0.02)
            self.assertLess(r[1], sent[1] - 0.1)

    def test_pedais_opostos_e_pe_no_pedal(self):
        for phi in (0.0, 1.0, 2.5):
            e, d = C.pedal(phi, "e", self.s), C.pedal(phi, "d", self.s)
            centro = [c * self.s for c in C.PEDIVELA]
            self.assertAlmostEqual((e[1] + d[1]) / 2, centro[1], places=6)
            self.assertAlmostEqual((e[2] + d[2]) / 2, centro[2], places=6)
        self.assertLess(C.pedal(0.0, "d", self.s)[2], C.pedal(0.0, "e", self.s)[2], "direito começa embaixo")

    def test_volta_no_parque_com_rodas_girando(self):
        cam = C.Caminho(C.oval((0, 1), 3.0, 2.0), fechado=True)
        pl = C.planejar(cam, 1, 24 * 10, 24, self.s, velocidade=2.2, parar=True)
        q = pl["quadros"]
        self.assertGreater(pl["dist"], 0.95 * cam.comprimento, "deu a volta")
        self.assertAlmostEqual(pl["roda"], pl["dist"] / (self.s * C.RODA_R), places=4)
        self.assertAlmostEqual(pl["pedivela"], pl["roda"] / C.RELACAO, places=6)
        self.assertLess(q[24 * 10]["velocidade"], 0.05, "para no fim")
        self.assertLess(q[1]["velocidade"], 0.05, "arranca do zero")
        rumos = [q[f]["bici"][2] for f in sorted(q)]
        self.assertLess(max(abs(a - b) for a, b in zip(rumos, rumos[1:])), 0.2, "sem saltos de rumo")
        # anti-horário: centro da curva à esquerda; a bicicleta inclina para dentro (para o centro)
        f = 24 * 5
        x, y, rumo, incl = q[f]["bici"]
        lado_x = (math.cos(rumo), math.sin(rumo))
        para_centro = (0 - x, 1 - y)
        dentro = lado_x[0] * para_centro[0] + lado_x[1] * para_centro[1]
        self.assertGreater(abs(incl), math.radians(3))
        self.assertEqual(incl > 0, dentro > 0, "inclina para o lado do centro da curva")

    def test_pes_e_maos_acompanham_a_bicicleta(self):
        cam = C.Caminho([(0, 0), (0, -6)])
        pl = C.planejar(cam, 1, 72, 24, self.s, velocidade=2.0, em_pe=[(1.0, 2.0)])
        for f, d in pl["quadros"].items():
            for lado in ("e", "d"):
                ax, ay, az = C.tornozelo(d["pedivela"], lado, self.s)
                px, py, pz = d["pes"][lado]
                self.assertAlmostEqual(px + d["desloc"][0], ax, places=6)
                self.assertAlmostEqual(pz + d["desloc"][2], az, places=6)
                self.assertAlmostEqual(d["maos"][lado][1] + d["desloc"][1], self.s * C.MANOPLAS[lado][1], places=6)
        self.assertGreater(pl["quadros"][37]["em_pe"], 0.99)
        self.assertEqual(pl["quadros"][5]["em_pe"], 0.0)
        self.assertLess(pl["quadros"][72]["raiz"][1], -3.0, "andou para a frente (-Y)")

    def test_caminho_aberto_para_no_fim(self):
        cam = C.Caminho([(0, 0), (2, 0)])
        pl = C.planejar(cam, 1, 24 * 6, 24, self.s, velocidade=3.0, parar=False)
        self.assertAlmostEqual(pl["dist"], cam.comprimento, places=3)


if __name__ == "__main__":
    unittest.main()
