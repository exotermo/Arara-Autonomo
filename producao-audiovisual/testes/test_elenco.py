"""Testes sem Blender do protagonista, dos figurinos e das folhas.

python3 -m unittest discover -s producao-audiovisual/testes -v
"""
import sys
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "blender"))

from estudio import figurinos  # noqa: E402
from estudio.folha import _escapar  # noqa: E402


class Figurinos(unittest.TestCase):
    def test_validos(self):
        self.assertEqual(figurinos.validar(), [])

    def test_pedidos_pelo_usuario(self):
        for nome in ("moletom", "pijama", "camiseta_bermuda", "social"):
            self.assertIn(nome, figurinos.FIGURINOS)
        self.assertIn("avental", figurinos.AVENTAL["descricao"].lower())

    def test_ficha_inexistente(self):
        with self.assertRaises(KeyError) as ctx:
            figurinos.ficha("smoking")
        self.assertIn("moletom", str(ctx.exception))

    def test_resumo_sem_cores_e_com_avental(self):
        r = figurinos.resumo()
        self.assertIn("+avental", r)
        self.assertNotIn("cores", r["social"])

    def test_identidade_sem_bpy(self):
        texto = (AQUI.parent / "blender/estudio/protagonista.py").read_text()
        self.assertIn("elenco/apelidos.json", texto)
        self.assertIn('rig="completo"', texto)


class Folha(unittest.TestCase):
    def test_escapa_rotulo_do_drawtext(self):
        self.assertEqual(_escapar("punho: +60°"), "punho\\: +60°")
        self.assertNotIn("'", _escapar("d'água"))


if __name__ == "__main__":
    unittest.main()


class Apelidos(unittest.TestCase):
    def setUp(self):
        import json
        self.dados = json.loads((AQUI.parent / "elenco/apelidos.json").read_text())
        self.lista = self.dados["apelidos"]

    def test_lista_do_usuario(self):
        self.assertEqual(len(self.lista), 20)
        nomes = [a["apelido"] for a in self.lista]
        self.assertEqual(len(set(nomes)), len(nomes))
        self.assertIn("Encosto de Air Fryer", nomes)

    def test_campos(self):
        cenarios = {p.stem for p in (AQUI.parent / "blender/acervo/cenarios").glob("*.json")}
        for a in self.lista:
            self.assertIn(a["artigo"], ("o", "a"), a["apelido"])
            self.assertNotRegex(a["apelido"], r"\d", "números por extenso (Kokoro)")
            for palavra in a.get("pronuncia", {}):
                self.assertIn(palavra, a["apelido"].split(), a["apelido"])
            if "cenario" in a:
                self.assertIn(a["cenario"], cenarios, a["apelido"])
