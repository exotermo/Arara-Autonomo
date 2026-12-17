"""Checagens que precisam do Blender (pula se ele não estiver instalado): corpo como obstáculo da mão,
produto preso na mão e detecção de interpenetração."""
import json
import math
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent


@unittest.skipUnless(shutil.which("blender"), "blender não instalado")
class Corpo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = dict(os.environ)
        ocio = subprocess.run([str(AQUI.parent / "blender/ocio.sh")], capture_output=True, text=True)
        if ocio.returncode == 0 and ocio.stdout.strip():
            env["BLENDER_OCIO"] = ocio.stdout.strip()
        with tempfile.TemporaryDirectory() as d:
            saida = Path(d) / "corpo.json"
            r = subprocess.run(["blender", "-b", "--factory-startup", "--python", str(AQUI / "blender_corpo.py"), "--",
                                str(saida)], capture_output=True, text=True, timeout=600, env=env)
            if not saida.exists():
                raise AssertionError(r.stdout[-2000:] + r.stderr[-2000:])
            cls.r = json.loads(saida.read_text())

    def test_alvo_no_peito_vai_para_a_superficie(self):
        self.assertLess(self.r["alvo_peito_y"], -0.18)
        self.assertGreaterEqual(self.r["ajustes_mao"], 1)

    def test_produto_preso_na_mao_e_de_frente(self):
        self.assertLess(self.r["dist_mao_produto_var_mm"], 1.0)
        self.assertGreater(self.r["produto_virado_para_camera"], 0.95)

    def test_lateral_positivo_vai_para_o_lado_da_mao(self):
        self.assertGreater(self.r["lateral_lado_da_mao"], 0.1)

    def test_produto_fora_de_alcance_da_erro(self):
        self.assertIn("alcance", self.r["longe_erro"] or "")

    def test_cotovelos_nao_apontam_para_dentro(self):
        self.assertEqual(self.r["cotovelos_frente"], 0)

    def test_interpenetracao(self):
        self.assertEqual(self.r["interpenetracao_corrigida"], 0)
        self.assertGreater(self.r["interpenetracao_forcada"], 0)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(shutil.which("blender"), "blender não instalado")
class ProdutoEmUso(unittest.TestCase):
    """Rolo de velcro, close do produto em uso (acima da legenda) e braço que baixa dobrado e não congela."""
    @classmethod
    def setUpClass(cls):
        env = dict(os.environ)
        ocio = subprocess.run([str(AQUI.parent / "blender/ocio.sh")], capture_output=True, text=True)
        if ocio.returncode == 0 and ocio.stdout.strip():
            env["BLENDER_OCIO"] = ocio.stdout.strip()
        with tempfile.TemporaryDirectory() as d:
            saida = Path(d) / "produto.json"
            r = subprocess.run(["blender", "-b", "--factory-startup", "--python", str(AQUI / "blender_produto.py"), "--",
                                str(saida)], capture_output=True, text=True, timeout=600, env=env)
            if not saida.exists():
                raise AssertionError(r.stdout[-2000:] + r.stderr[-2000:])
            cls.r = json.loads(saida.read_text())

    def test_rolo_de_fita_estreita_com_velcro(self):
        self.assertIn("produto_gancho", self.r["rolo_mats"])
        self.assertIn("produto_felpa", self.r["rolo_mats"])
        self.assertGreater(self.r["rolo_razao_diametro_largura"], 4.0)   # fita, não papel toalha
        self.assertGreater(self.r["tira_vertices"], 100)

    def test_close_poe_rosto_e_produto_acima_da_legenda(self):
        self.assertLess(self.r["close_rosto_do_topo"], 0.5)
        self.assertLess(self.r["close_produto_do_topo"], 0.5)
        self.assertTrue(0.05 < self.r["close_produto_x"] < 0.95)

    def test_braco_baixa_dobrado_e_nao_congela(self):
        self.assertLess(self.r["angulo_cotovelo_baixado_max"], 150)
        self.assertEqual(self.r["braco_duro"], [])
        self.assertEqual(self.r["interpenetracao"], 0)
        self.assertEqual(self.r["cotovelos"], 0)

    def test_checagem_pega_braco_esticado_e_congelado(self):
        self.assertTrue(any("esticado" in x for x in self.r["braco_forcado"]))
        self.assertTrue(any("congelado" in x for x in self.r["braco_forcado"]))


@unittest.skipUnless(shutil.which("blender"), "blender não instalado")
class ReacoesSemAtravessar(unittest.TestCase):
    def test_nenhuma_reacao_atravessa_o_corpo(self):
        env = dict(os.environ)
        ocio = subprocess.run([str(AQUI.parent / "blender/ocio.sh")], capture_output=True, text=True)
        if ocio.returncode == 0 and ocio.stdout.strip():
            env["BLENDER_OCIO"] = ocio.stdout.strip()
        with tempfile.TemporaryDirectory() as d:
            saida = Path(d) / "reacoes.json"
            r = subprocess.run(["blender", "-b", "--factory-startup", "--python", str(AQUI / "blender_reacoes.py"), "--",
                                str(saida)], capture_output=True, text=True, timeout=900, env=env)
            if not saida.exists():
                raise AssertionError(r.stdout[-2000:] + r.stderr[-2000:])
            res = json.loads(saida.read_text())
        self.assertEqual({k: v for k, v in res.items() if v}, {})


@unittest.skipUnless(shutil.which("blender"), "blender não instalado")
class Pedalar(unittest.TestCase):
    """Bicicleta no Blender (demo_pedalar.py): pés nos pedais e mãos no guidão em todo quadro montado, a bicicleta e
    o boneco andam juntos pelo parque, e desce/monta de volta."""
    @classmethod
    def setUpClass(cls):
        env = dict(os.environ)
        ocio = subprocess.run([str(AQUI.parent / "blender/ocio.sh")], capture_output=True, text=True)
        if ocio.returncode == 0 and ocio.stdout.strip():
            env["BLENDER_OCIO"] = ocio.stdout.strip()
        with tempfile.TemporaryDirectory() as d:
            saida = Path(d) / "pedalar.json"
            r = subprocess.run(["blender", "-b", "--factory-startup", "--python", str(AQUI / "demo_pedalar.py"), "--",
                                "--json", str(saida), "--sem-render"], capture_output=True, text=True, timeout=600, env=env)
            if not saida.exists():
                raise AssertionError(r.stdout[-2000:] + r.stderr[-2000:])
            cls.r = json.loads(saida.read_text())

    def test_pes_nos_pedais_e_maos_no_guidao(self):
        montado = [m for m in self.r["medidas"] if m["montado"]]
        self.assertGreater(len(montado), 15)
        for m in montado:
            for lado in ("e", "d"):
                self.assertLess(abs(m["pe_pedal"][lado] - 0.1), 0.02, m)     # tornozelo a 10 cm do pedal (planta do pé)
                self.assertLess(m["mao_guidao"][lado], 0.06, m)

    def test_anda_pelo_parque_junto_com_a_bicicleta(self):
        ms = [m for m in self.r["medidas"] if m["nome"].startswith("q")]
        andou = sum(math.dist(a["raiz"][:2], b["raiz"][:2]) for a, b in zip(ms, ms[1:]))
        self.assertGreater(andou, 10.0)
        for m in ms:
            if m["montado"]:
                self.assertLess(math.dist(m["raiz"][:2], m["bici"][:2]), 0.3)

    def test_desce_e_fica_de_pe_ao_lado(self):
        desceu = next(m for m in self.r["medidas"] if m["nome"] == "desceu")
        self.assertFalse(desceu["montado"])
        self.assertLess(abs(desceu["raiz"][2]), 0.02)
        self.assertGreater(math.dist(desceu["raiz"][:2], desceu["bici"][:2]), 0.3)

