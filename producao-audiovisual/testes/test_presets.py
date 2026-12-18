"""Presets de animação (presets/*.json): formato, valores e referências ao acervo. Sem bpy."""
import json
import sys
import unittest
from pathlib import Path

RAIZ_AV = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_AV / "presets"))
sys.path.insert(0, str(RAIZ_AV / "blender"))

import presets as PR  # noqa: E402
from estudio import figurinos  # noqa: E402


class PresetsDoRepositorio(unittest.TestCase):
    def test_existem_os_tres_presets(self):
        self.assertTrue({"padrao", "caos_total", "demonstracao_calma"} <= set(PR.listar()), PR.listar())

    def test_todos_validos(self):
        for nome in PR.listar():
            with self.subTest(nome):
                spec = json.loads((PR.PASTA / f"{nome}.json").read_text(encoding="utf-8"))
                self.assertEqual(spec["nome"], nome)
                self.assertEqual(PR.validar(spec, figurinos.FIGURINOS), [])

    def test_padrao_reproduz_o_comportamento_antigo(self):
        p = PR.carregar("padrao")
        self.assertEqual(p["gags"]["reacoes"], ["susto", "sei_la", "facepalm", "comemorar"])
        self.assertEqual((p["gags"]["plano"], p["produto"]["baixa_apos_s"], p["final"]), ("personagem", 2.0, "olhar_camera"))
        self.assertEqual(p["claude"], "so_se_falhar")

    def test_carregar_completa_o_que_falta(self):
        p = PR.carregar("caos_total")
        self.assertEqual(p["gags"]["reacoes"][1], "raiva")
        self.assertEqual(p["gags"]["plano"], "personagem")             # padrão
        self.assertEqual(p["produto"]["ocupacao_close"], 0.42)          # padrão
        self.assertTrue(p["gags"]["tremor"]["ativo"])


class Estilo(unittest.TestCase):
    def test_padrao_e_3d_e_recorte_e_2d(self):
        self.assertEqual(PR.carregar("padrao")["estilo"], "3d")
        self.assertEqual(PR.carregar("recorte_2d")["estilo"], "2d")

    def test_estilo_desconhecido_reprova(self):
        self.assertIn("estilo", " ".join(PR.validar({"nome": "teste", "estilo": "aquarela"})))

    def test_render_le_o_estilo_do_preset_ao_lado_da_cena(self):
        """render.estilo() roda no Blender; aqui só confere que o campo que ele lê é o mesmo do preset."""
        fonte = (RAIZ_AV / "blender/estudio/render.py").read_text(encoding="utf-8")
        self.assertIn('"preset.json"', fonte)
        self.assertIn('.get("estilo", "3d")', fonte)


class PainelEGateway(unittest.TestCase):
    def test_presets_do_painel_existem(self):
        """Os ids do assistente (web/src/presets.ts) marcados como prontos precisam ter arquivo aqui."""
        import re
        fonte = (RAIZ_AV.parent / "web/src/presets.ts").read_text(encoding="utf-8")
        prontos = re.findall(r"id: '([a-z0-9_-]+)',[^\n]*pronto: true", fonte)
        self.assertTrue(prontos, "nenhum preset pronto encontrado no assistente")
        self.assertEqual([p for p in prontos if p not in PR.listar()], [])


class Validacao(unittest.TestCase):
    def erros(self, **campos):
        return " | ".join(PR.validar({"nome": "teste", **campos}, figurinos.FIGURINOS))

    def test_aceita_so_o_nome(self):
        self.assertEqual(PR.validar({"nome": "teste"}), [])

    def test_rejeita_valores_ruins(self):
        casos = {
            "reacao inexistente": ({"gags": {"reacoes": ["voar"]}}, "gags.reacoes"),
            "lista vazia": ({"gags": {"reacoes": []}}, "gags.reacoes"),
            "modo do claude": ({"claude": "talvez"}, "claude deve"),
            "plano": ({"abertura": {"plano": "drone"}}, "abertura.plano"),
            "tremor demais": ({"gags": {"tremor": {"intensidade": 0.5}}}, "intensidade"),
            "baixa cedo demais": ({"produto": {"baixa_apos_s": 0.2}}, "baixa_apos_s"),
            "final": ({"final": "explodir"}, "final deve"),
            "cenario": ({"cenario": "lua"}, "cenario desconhecido"),
            "figurino": ({"figurino": "armadura"}, "figurino desconhecido"),
            "campo extra": ({"preco": 1}, "campos desconhecidos"),
        }
        for nome, (campos, trecho) in casos.items():
            with self.subTest(nome):
                self.assertIn(trecho, self.erros(**campos))

    def test_nomes_so_com_letras_minusculas(self):
        for ruim in ("../x", "Maiuscula", "a b", "x"):
            with self.subTest(ruim):
                self.assertIn("nome", " | ".join(PR.validar({"nome": ruim})))
        for ruim in ("../x", "inexistente", "", None):
            with self.subTest(ruim):
                with self.assertRaises(ValueError):
                    PR.carregar(ruim)

    def test_merge_nao_altera_o_padrao(self):
        PR.completo({"gags": {"reacoes": ["susto"]}})
        self.assertEqual(len(PR.PADRAO["gags"]["reacoes"]), 4)


if __name__ == "__main__":
    unittest.main()
