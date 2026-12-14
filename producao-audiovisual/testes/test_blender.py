"""Checagens que precisam do Blender (pula se ele não estiver instalado): corpo como obstáculo da mão,
produto preso na mão e detecção de interpenetração."""
import json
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
