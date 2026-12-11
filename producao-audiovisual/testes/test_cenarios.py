"""Presets de cenário (acervo/cenarios/*.json): só ativos do catálogo, âncoras existentes,
luz válida, planos geral/medio/close, marca do protagonista e figurino conhecido. Sem bpy."""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

BLENDER = Path(__file__).resolve().parents[1] / "blender"
sys.path.insert(0, str(BLENDER))


def _carregar(nome, caminho):
    spec = importlib.util.spec_from_file_location(nome, caminho)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


preset = _carregar("preset_cenarios", BLENDER / "acervo/preset.py")   # sem passar pelo acervo/__init__ (bpy)
from estudio import figurinos  # noqa: E402

CATALOGO = json.loads((BLENDER / "acervo/catalogo.json").read_text(encoding="utf-8"))
ATIVOS = {a["nome"]: a for a in CATALOGO["ativos"]}
ESPERADOS = {"cozinha", "escritorio", "sala", "banheiro", "garagem", "parque", "quarto"}


class TestCenarios(unittest.TestCase):
    def test_todos_os_cenarios_existem(self):
        self.assertTrue(ESPERADOS <= set(preset.listar()), preset.listar())

    def test_presets_validos(self):
        for nome in preset.listar():
            with self.subTest(cenario=nome):
                erros = preset.validar(preset.carregar(nome), ATIVOS, figurinos.FIGURINOS)
                self.assertEqual(erros, [], f"{nome}: {erros}")

    def test_validador_pega_erros(self):
        ruim = {"comodo": {"ativo": "nao_existe"},
                "objetos": [{"ativo": "abajur", "sobre": "criado.tampo"},
                            {"ativo": "mesa", "pos": [0, 0, 0], "params": {"cor": 1}},
                            {"ativo": "mesa", "pos": [1, 0, 0]}],
                "luz": {"preset": "boate"}, "planos": {"geral": {"posicao": [0, 0], "alvo": [0, 0, 0], "lente": 26}},
                "marcas": {}, "figurino": "fantasia"}
        erros = " | ".join(preset.validar(ruim, ATIVOS, figurinos.FIGURINOS))
        for trecho in ("cômodo desconhecido", "não vem antes", "parâmetros desconhecidos", "duplicada",
                       "luz inválido", "falta o plano 'medio'", "incompleto", "marca 'protagonista'",
                       "figurino desconhecido"):
            self.assertIn(trecho, erros)

    def test_catalogo_lista_os_cenarios(self):
        nomes = {c["nome"] for c in CATALOGO.get("cenarios", [])}
        self.assertEqual(nomes, set(preset.listar()), "regenerar acervo/catalogo.json")
        for c in CATALOGO["cenarios"]:
            self.assertIn("geral", c["planos"])

    def test_ativos_com_assento(self):
        for nome in ("sofa", "cadeira_escritorio", "banco_praca", "vaso_sanitario"):
            self.assertIn("assento", ATIVOS[nome]["ancoras"], nome)


if __name__ == "__main__":
    unittest.main()
