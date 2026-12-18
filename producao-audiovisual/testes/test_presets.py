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


class PainelEGateway(unittest.TestCase):
    def test_presets_do_painel_existem(self):
        """As prévias do painel (web/src/presets.ts, mapa slug → emoji) apontam para presets do sistema que existem."""
        import re
        fonte = (RAIZ_AV.parent / "web/src/presets.ts").read_text(encoding="utf-8")
        mapa = re.search(r"previas[^{]*\{[^{]*\{([^}]*)\}", fonte)
        self.assertTrue(mapa, "mapa de prévias não encontrado no painel")
        slugs = re.findall(r"([a-z0-9_]+):", mapa.group(1))
        self.assertTrue(slugs)
        self.assertEqual([s for s in slugs if s not in PR.listar()], [])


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
            "cenario": ({"cenario": "lua"}, "cenario: valor 'lua'"),
            "figurino": ({"figurino": "armadura"}, "figurino: valor 'armadura'"),
            "cenario de outro motor": ({"cenario": "fachada"}, "cenario desconhecido para o motor 3d_cartoon"),
            "motor": ({"motor": "massinha"}, "motor deve"),
            "cor": ({"visual": {"paleta": {"fundo": "azul"}}}, "visual.paleta.fundo: formato"),
            "subcampo extra": ({"legendas": {"tamanho": 9}}, "legendas: campos desconhecidos"),
            "corte rápido demais": ({"camera": {"corte_s": 0.2}}, "camera.corte_s"),
            "voz da Microsoft": ({"narracao": {"voz": "francisca"}}, "narracao.voz"),
            "instruções longas": ({"claude": "sempre", "instrucoes_claude": "x" * 1501}, "instrucoes_claude"),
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


class PresetV2(unittest.TestCase):
    def test_v1_vira_3d_cartoon(self):
        p = PR.carregar("caos_total")
        self.assertEqual((p["versao"], p["motor"]), (2, "3d_cartoon"))
        self.assertEqual(p["legendas"]["posicao"], "baixo")

    def test_padrao_do_2d_papel(self):
        p = PR.completo({"motor": "2d_papel", "camera": {"corte_s": 1.8}})
        self.assertEqual(p["camera"], {"corte_s": 1.8, "zoom_lento": 0.05})
        self.assertEqual((p["legendas"]["posicao"], p["legendas"]["caixa_palavra_chave"]), ("topo", True))
        self.assertTrue(p["graficos"]["lupa"])
        self.assertEqual([e for e in PR.validar({"motor": "2d_papel", "cenario": "fachada"}) if "em construção" not in e], [])

    def test_todos_os_motores_prontos(self):
        self.assertEqual(sorted(PR.motores_prontos()), sorted(PR.MOTORES))

    def test_instrucoes_so_com_claude_sempre(self):
        self.assertIn("só vale com claude", " | ".join(PR.validar({"instrucoes_claude": "faça chover"})))
        self.assertEqual(PR.validar({"claude": "sempre", "instrucoes_claude": "faça chover"}), [])

    def test_custo(self):
        self.assertEqual(PR.custo({}), 1)
        self.assertEqual(PR.custo(PR.carregar("claude_livre")), 2)
        self.assertEqual(PR.custo({"motor": "2d_papel"}), 1)

    def test_schema_nao_e_preset(self):
        self.assertNotIn("schema", PR.listar())

    def test_schema_bate_com_o_acervo(self):
        """As listas do schema.json (que a API também usa) precisam ser as do acervo de verdade."""
        cen3d = sorted(p.stem for p in PR.CENARIOS.glob("*.json"))
        self.assertEqual(sorted(PR.MOTORES["3d_cartoon"]["cenarios"]), cen3d)
        enum_cen = {c for c in PR.SCHEMA["properties"]["cenario"]["enum"] if c}
        self.assertEqual(enum_cen, {c for m in PR.MOTORES.values() for c in m["cenarios"]})
        self.assertEqual({f for f in PR.SCHEMA["properties"]["figurino"]["enum"] if f}, set(figurinos.FIGURINOS))
        self.assertEqual(set(PR.PADRAO_MOTOR), set(PR.MOTORES))

    def test_api_usa_o_mesmo_schema(self):
        """A API (build em api/) carrega uma cópia do schema; ela precisa ser idêntica à da esteira."""
        copia = RAIZ_AV.parent / "api/src/main/resources/preset-schema.json"
        self.assertEqual(copia.read_bytes(), (PR.PASTA / "schema.json").read_bytes(),
                         "rode: cp producao-audiovisual/presets/schema.json api/src/main/resources/preset-schema.json")

    def test_sementes_do_banco_sao_os_arquivos(self):
        """V37 semeia os presets do sistema com o conteúdo dos arquivos (o preset_lifecycle confere pela API)."""
        import re
        migracoes = RAIZ_AV.parent / "api/src/main/resources/db/migration"
        sql = "".join((migracoes / f).read_text(encoding="utf-8") for f in ("V37__presets_cliente.sql", "V38__preset_papel_2d.sql", "V39__presets_explicativo_quiz.sql"))
        sementes = {m[0]: json.loads(m[1].replace("''", "'")) for m in re.findall(r"\('([a-z0-9_-]+)', '[^']*', '[a-z0-9_]+', '(.*?)'::jsonb\)", sql)}
        for nome, spec in sementes.items():
            with self.subTest(nome):
                self.assertEqual(spec, json.loads((PR.PASTA / f"{nome}.json").read_text(encoding="utf-8")))
        self.assertEqual(set(sementes), {"padrao", "caos_total", "demonstracao_calma", "claude_livre", "papel_2d", "explicativo_natal", "quiz_lowpoly"})

    def test_padroes_validos_em_todos_os_motores(self):
        for motor in PR.MOTORES:
            with self.subTest(motor):
                erros = [e for e in PR.validar(PR.completo({"motor": motor})) if "em construção" not in e]
                self.assertEqual(erros, [])


if __name__ == "__main__":
    unittest.main()
