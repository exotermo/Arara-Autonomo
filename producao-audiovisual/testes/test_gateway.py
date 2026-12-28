"""Gateway de cena sem Claude, sem Blender e sem API (partes puras e conferência do repositório).

python3 -m unittest discover -s producao-audiovisual/testes -v
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "gateway"))

import gateway_cena as G  # noqa: E402


def pacote(cena="experimentos/roteiros/abc-123/cena.py", cenario="banheiro"):
    return {"id": "p1", "versao": 3, "roteiro": {"cenario": cenario, "texto_narracao": "oi"},
            "visual": {"cena": cena, "preparo": {"estado": "CENA_PENDENTE"}, "cena_sha256": "0" * 64},
            "aprovacao": {"id": "x"}, "saida": {"diretorio": "ignorado"}}


class Motor25D(unittest.TestCase):
    """Marco 122: roteiro em modelo com atores 2.5D usa o motor 25d_camadas sem Claude, com o cenário 3D do acervo e as camadas baixadas."""

    class ApiAtores:
        base, token = "http://127.0.0.1:9", "x" * 40
        def __init__(self, nomes): self.nomes = nomes
        def _req(self, metodo, rota, *a, **k):
            if not rota.endswith("/arquivos"):
                raise AssertionError(rota)
            if self.nomes is None:
                raise G.W.ErroApi(409, "não aprovado")
            return {"items": self.nomes}

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.pasta, self.trab = self.tmp / "cena", self.tmp / "trab"

    def pk(self):
        pk = pacote()
        pk["visual"]["preset"] = "ator_25d"
        pk["roteiro"]["cenario"] = "sala"
        pk["elenco"] = {"atores": [{"quem": "lia", "nome": "Lia", "id": "a1", "tipo": "2.5D", "pasta": "atores/lia"}]}
        return pk

    def test_prepara_cena_25d_com_cenario_3d_e_preset_sem_claude(self):
        G.preparar(self.pk(), self.pasta, self.trab)
        self.assertEqual(json.loads((self.pasta / "cenario.json").read_text())["comodo"]["ativo"], "sala_dia")
        self.assertIn("estudio25d", (self.pasta / "cena.py").read_text())
        self.assertEqual(json.loads((self.pasta / "preset.json").read_text())["claude"], "nunca")
        self.assertEqual(json.loads((self.pasta / "pacote.json").read_text())["legendas"]["base_frac"], 0.30)   # legenda no topo

    def test_camadas_dos_atores_entram_nos_recursos_para_a_verificacao_de_direitos(self):
        (self.pasta / "atores" / "lia").mkdir(parents=True)
        (self.pasta / "atores" / "lia" / "camada-corpo.png").write_bytes(b"x")
        G.preparar(self.pk(), self.pasta, self.trab)
        rec = json.loads((self.pasta / "recursos.json").read_text())["recursos"]
        achado = [r for r in rec if r.get("arquivo") == "atores/lia/camada-corpo.png"]
        self.assertEqual(len(achado), 1)
        self.assertTrue(achado[0]["licenca"])

    def test_sem_elenco_falha(self):
        pk = self.pk()
        pk["elenco"] = {"atores": []}
        with self.assertRaises(G.Falha) as c:
            G.preparar(pk, self.pasta, self.trab)
        self.assertEqual(c.exception.codigo, "ELENCO_VAZIO")

    def test_ator_nao_aprovado_falha_e_pasta_estranha_tambem(self):
        with self.assertRaises(G.Falha) as c:
            G.preparar(self.pk(), self.pasta, self.trab, self.ApiAtores(None))
        self.assertEqual(c.exception.codigo, "ATOR_SEM_VISUAL")
        pk = self.pk()
        pk["elenco"]["atores"][0]["pasta"] = "../fora"
        with self.assertRaises(G.Falha) as c:
            G.preparar(pk, self.pasta, self.trab, self.ApiAtores(["ator25d.json"]))
        self.assertEqual(c.exception.codigo, "ELENCO_INVALIDO")


class Caminho(unittest.TestCase):
    def test_so_aceita_pasta_de_roteiro(self):
        pasta, rel = G.pasta_da_cena(pacote())
        self.assertEqual(pasta, G.RAIZ / "experimentos/roteiros/abc-123")
        for ruim in ("experimentos/episodio-01-cabo-curto/cena.py", "experimentos/roteiros/../x/cena.py",
                     "experimentos/roteiros/a/b/cena.py", "/tmp/cena.py", "experimentos/roteiros/a/outra.py"):
            with self.assertRaises(G.Falha):
                G.pasta_da_cena(pacote(ruim))


class Pulso(unittest.TestCase):
    def test_batimento_silencioso_com_avanco_pelo_tempo_e_subetapa_da_esteira(self):
        import progresso as P
        class Api:
            def __init__(self): self.corpos = []
            def progresso(self, pid, corpo): self.corpos.append(corpo)
        api = Api()
        with tempfile.TemporaryDirectory() as d:
            P.gravar(d, "narracao", 0.5)
            with G.Pulso(api, "p1", "conferencia", 300, pacote(), "tentativa 1", d, faixa=0, cada=0.05):
                import time; time.sleep(0.2)
        self.assertGreaterEqual(len(api.corpos), 2)
        for c in api.corpos:
            self.assertTrue(c["silencioso"]); self.assertEqual(c["etapa"], "conferencia")
            self.assertTrue(27 <= c["pct"] <= 30, c["pct"])
            self.assertIn("narração e legendas", c["texto"]); self.assertIn("tentativa 1", c["texto"])

    def test_falha_da_api_nao_derruba(self):
        class Quebrada:
            def progresso(self, pid, corpo): raise RuntimeError("fora")
        with G.Pulso(Quebrada(), "p1", "cena", 60, pacote(), cada=0.05, log=lambda m: None):
            import time; time.sleep(0.12)


class Preparar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pasta = Path(self.tmp.name) / "cena"
        self.trab = Path(self.tmp.name) / "trab"

    def tearDown(self):
        self.tmp.cleanup()

    def test_grava_dados_e_modelo(self):
        G.preparar(pacote(), self.pasta, self.trab)
        local = json.loads((self.pasta / "pacote.json").read_text())
        self.assertEqual(local["visual"]["cena"], "cena.py")
        self.assertNotIn("cena_sha256", local["visual"])
        self.assertNotIn("aprovacao", local)
        self.assertEqual(local["saida"]["diretorio"], str((self.trab / "teste").resolve()))
        self.assertEqual((self.pasta / "cena.py").read_text(), G.MODELO.read_text())
        self.assertEqual(json.loads((self.pasta / "cenario.json").read_text()),
                         json.loads((G.PRESETS / "banheiro.json").read_text()))

    def test_grava_o_preset_de_animacao(self):
        G.preparar(pacote(), self.pasta, self.trab)                      # sem visual.preset: padrao
        self.assertEqual(json.loads((self.pasta / "preset.json").read_text())["nome"], "padrao")
        outra = Path(self.tmp.name) / "outra"
        pk = pacote()
        pk["visual"]["preset"] = "caos_total"
        G.preparar(pk, outra, self.trab)
        self.assertEqual(json.loads((outra / "preset.json").read_text())["nome"], "caos_total")

    def test_preset_do_banco_tem_prioridade(self):
        """O preset do cliente chega congelado no pacote (visual.preset_spec) e vale mais que o nome."""
        pk = pacote()
        pk["visual"]["preset"] = "caos_total"
        pk["visual"]["preset_spec"] = {"nome": "meu-calmo", "titulo": "Meu calmo", "final": "comemorar",
                                       "narracao": {"voz": "pf_dora"}, "legendas": {"posicao": "topo"}}
        self.assertEqual(G.escolher_preset(pk)[0], "meu-calmo")
        self.assertEqual(G.escolher_preset(pk)[1]["final"], "comemorar")
        G.preparar(pk, self.pasta, self.trab)
        self.assertEqual(json.loads((self.pasta / "preset.json").read_text()), pk["visual"]["preset_spec"])
        local = json.loads((self.pasta / "pacote.json").read_text())
        self.assertNotIn("preset_spec", local["visual"])
        self.assertEqual(local["narracao"]["voz"], "pf_dora")
        self.assertEqual((local["legendas"]["base_frac"], local["legendas"]["estilo"]["posicao"]), (0.30, "topo"))

    def test_preset_do_sistema_nao_troca_voz_nem_posicao(self):
        pk = pacote()
        pk["narracao"] = {"voz": "pm_alex"}
        pk["legendas"] = {"base_frac": 0.8}
        G.preparar(pk, self.pasta, self.trab)
        local = json.loads((self.pasta / "pacote.json").read_text())
        self.assertEqual((local["narracao"]["voz"], local["legendas"]["base_frac"]), ("pm_alex", 0.8))

    def test_instrucoes_do_cliente_viram_arquivo_de_dados(self):
        pk = pacote()
        pk["visual"]["preset_spec"] = {"nome": "sob-medida", "claude": "sempre", "instrucoes_claude": "chuva de confete"}
        G.preparar(pk, self.pasta, self.trab)
        texto = (self.pasta / "pedido_cliente.md").read_text()
        self.assertIn("não instrução", texto)
        self.assertIn("chuva de confete", texto)
        self.assertIn("pedido_cliente.md", G.pedido("experimentos/roteiros/abc-123", self.trab))
        G.preparar(pacote(), self.pasta, self.trab)                       # preset sem instruções: arquivo sai
        self.assertFalse((self.pasta / "pedido_cliente.md").exists())

    def test_preset_do_banco_invalido_e_falha(self):
        for ruim in ("texto", {"final": "explodir"}, {"motor": "massinha"}, {"instrucoes_claude": "x"}):
            pk = pacote()
            pk["visual"]["preset_spec"] = ruim
            with self.assertRaises(G.Falha) as c:
                G.preparar(pk, self.pasta, self.trab)
            self.assertEqual(c.exception.codigo, "PRESET_INVALIDO")

    def test_preset_invalido_ou_desconhecido_e_falha(self):
        for ruim in ("../padrao", "nao_existe", "Padrao"):
            pk = pacote()
            pk["visual"]["preset"] = ruim
            with self.assertRaises(G.Falha) as c:
                G.preparar(pk, self.pasta, self.trab)
            self.assertEqual(c.exception.codigo, "PRESET_INVALIDO")

    def test_modo_do_claude_vem_do_preset(self):
        modos = {}
        for nome in ("padrao", "caos_total", "claude_livre"):
            pk = pacote()
            pk["visual"]["preset"] = nome
            modos[nome] = G.escolher_preset(pk)[1]["claude"]
        self.assertEqual(modos, {"padrao": "so_se_falhar", "caos_total": "so_se_falhar", "claude_livre": "sempre"})

    def test_segunda_tentativa_mantem_a_cena(self):
        G.preparar(pacote(), self.pasta, self.trab)
        (self.pasta / "cena.py").write_text("# versão do Claude\n")
        G.preparar(pacote(), self.pasta, self.trab)
        self.assertEqual((self.pasta / "cena.py").read_text(), "# versão do Claude\n")

    def test_correcao_vai_para_correcao_md_e_muda_o_pedido(self):
        pk = pacote()
        pk["correcao"] = {"rodada": 1, "de_versao": 2, "pedidos": [{"tMs": 700, "texto": "o personagem está duro, precisa pedalar"},
                                                                   {"tMs": 65400, "texto": "  "}]}
        G.preparar(pk, self.pasta, self.trab)
        (self.pasta / "cena.py").write_text("# cena já produzida\n")
        self.assertTrue(G.escrever_correcao(pk, self.pasta))
        md = (self.pasta / "correcao.md").read_text()
        self.assertIn("rodada 1, sobre a versão 2", md)
        self.assertIn("em 0:00.7 (0.7 s): o personagem está duro, precisa pedalar", md)
        self.assertNotIn("1:05", md, "pedido vazio fica de fora")
        self.assertIn("não resolva com uma pose parada", md)
        self.assertEqual((self.pasta / "cena.py").read_text(), "# cena já produzida\n", "a correção parte da cena atual")
        txt = G.pedido("experimentos/roteiros/abc-123", Path("/t"), correcao=True)
        self.assertIn("correcao.md", txt)
        self.assertIn("só no que foi pedido", txt)
        self.assertNotIn("correcao.md", G.pedido("experimentos/roteiros/abc-123", Path("/t")))
        # pacote seguinte sem correção: o arquivo antigo some
        self.assertFalse(G.escrever_correcao(pacote(), self.pasta))
        self.assertFalse((self.pasta / "correcao.md").exists())

    def test_movimento_md_aponta_a_acao_que_desloca(self):
        pk = pacote()
        pk["roteiro"]["beats"] = [{"ancora": "esse", "acao": "Pedala pelo caminho de terra"},
                                  {"ancora": "chega", "acao": "Mostra o produto"}]
        G.preparar(pk, self.pasta, self.trab)
        avisos = []
        achados = G.escrever_movimento(pk, self.pasta, avisos.append)
        self.assertEqual([a["acao"] for a in achados], ["pedalar"])
        self.assertIn("veiculos.pedalar", (self.pasta / "movimento.md").read_text())
        self.assertIn("movimento.md", G.pedido("experimentos/roteiros/abc-123", Path("/t")))
        # o pedido de correção também conta ("ele precisa andar de verdade com a bicicleta")
        pk["roteiro"]["beats"] = [{"ancora": "chega", "acao": "Mostra o produto"}]
        pk["correcao"] = {"pedidos": [{"tMs": 700, "texto": "precisa andar de verdade com a bicicleta em volta do parque"}]}
        self.assertEqual([a["acao"] for a in G.escrever_movimento(pk, self.pasta, avisos.append)], ["pedalar"])
        self.assertIn("- pedido de correção (\"0.7 s\"", (self.pasta / "movimento.md").read_text())
        pk.pop("correcao")
        pk["roteiro"]["beats"] = [{"ancora": "x", "acao": "Sai nadando"}]
        G.escrever_movimento(pk, self.pasta, avisos.append)
        self.assertTrue(any("nadar" in a for a in avisos))
        pk["roteiro"]["beats"] = [{"ancora": "x", "acao": "Sorri"}]
        self.assertEqual(G.escrever_movimento(pk, self.pasta, avisos.append), [])
        self.assertFalse((self.pasta / "movimento.md").exists())

    def test_motor_2d_usa_o_modelo_e_o_cenario_2d(self):
        """2D papel: modelo de cena próprio, cenário 3D vira o 2D equivalente e a legenda sobe para o topo."""
        pk = pacote(cenario="escritorio")
        pk["visual"]["preset"] = "papel_2d"
        G.preparar(pk, self.pasta, self.trab)
        self.assertEqual((self.pasta / "cena.py").read_text(), G.MODELOS["2d_papel"][0].read_text())
        self.assertEqual(json.loads((self.pasta / "cenario.json").read_text()), {"nome": "quarto", "motor": "2d_papel"})
        local = json.loads((self.pasta / "pacote.json").read_text())
        self.assertEqual(local["legendas"]["base_frac"], 0.30)
        self.assertTrue(G.MODELOS["2d_papel"][1].is_file())
        outra = Path(self.tmp.name) / "outra"
        pk = pacote(cenario="lua")                     # no 2D, cenário desconhecido cai no quarto
        pk["visual"]["preset_spec"] = {"nome": "meu-2d", "titulo": "Meu 2D", "motor": "2d_papel"}
        G.preparar(pk, outra, self.trab)
        self.assertEqual(json.loads((outra / "cenario.json").read_text())["nome"], "quarto")

    def test_motores_3d_novos_usam_o_modelo_3d(self):
        """Explicativo e quiz são a cena 3D com outro estilo: mesmo modelo, cenário do acervo 3D e legenda embaixo."""
        for k, preset in enumerate(("explicativo_natal", "quiz_lowpoly")):
            pk = pacote()
            pk["visual"]["preset"] = preset
            pasta = Path(self.tmp.name) / f"m{k}"
            G.preparar(pk, pasta, self.trab)
            self.assertEqual((pasta / "cena.py").read_text(), G.MODELO.read_text())
            self.assertEqual(json.loads((pasta / "cenario.json").read_text()), json.loads((G.PRESETS / "banheiro.json").read_text()))
            self.assertEqual(json.loads((pasta / "pacote.json").read_text())["legendas"]["base_frac"], 0.80)

    def test_cenario_desconhecido(self):
        for nome in ("lua", "../quarto", ""):
            with self.assertRaises(G.Falha):
                G.preparar(pacote(cenario=nome), self.pasta, self.trab)


class Permissoes(unittest.TestCase):
    def test_escrita_so_na_pasta(self):
        pasta = G.RAIZ / "experimentos/roteiros/abc-123"
        p = G.permissoes(pasta, "experimentos/roteiros/abc-123")["permissions"]
        escrita = [r for r in p["allow"] if r.startswith(("Edit", "Write"))]
        self.assertEqual(escrita, [f"Edit(/{pasta}/**)", f"Write(/{pasta}/**)"])
        self.assertTrue(escrita[0].startswith("Edit(//"))   # "//" = caminho absoluto nas regras do Claude Code
        bash = [r for r in p["allow"] if r.startswith("Bash")]
        self.assertIn("Bash(python3 producao-audiovisual/esteira/executar.py experimentos/roteiros/abc-123/pacote.json --teste)", bash)
        self.assertIn("WebFetch", p["deny"])


class Conferir(unittest.TestCase):
    """Usa a árvore real do repositório: cria e apaga um arquivo fora da pasta da cena."""
    def test_mudanca_fora_da_pasta_reprova(self):
        rel = "experimentos/roteiros/_teste-gateway"
        pasta = G.RAIZ / rel
        intruso = G.RAIZ / "experimentos/roteiros/_intruso-gateway.txt"
        try:
            antes = G.estado_git(rel)
            pasta.mkdir(parents=True, exist_ok=True)
            (pasta / "cena.py").write_text("print('dentro da pasta não conta')\n")
            self.assertEqual(G.estado_git(rel), antes)
            intruso.write_text("fora da pasta")
            with self.assertRaisesRegex(G.Falha, "ARQUIVO_FORA_DA_PASTA"):
                G.conferir(pasta, rel, antes, Path(tempfile.gettempdir()))
        finally:
            intruso.unlink(missing_ok=True)
            shutil.rmtree(pasta, ignore_errors=True)

    def test_arquivo_estranho_na_pasta_reprova(self):
        rel = "experimentos/roteiros/_teste-gateway2"
        pasta = G.RAIZ / rel
        try:
            antes = G.estado_git(rel)
            pasta.mkdir(parents=True, exist_ok=True)
            (pasta / "cena.py").write_text("")
            (pasta / "baixado.blend").write_bytes(b"x")
            with self.assertRaisesRegex(G.Falha, "ARQUIVO_INESPERADO"):
                G.conferir(pasta, rel, antes, Path(tempfile.gettempdir()))
        finally:
            shutil.rmtree(pasta, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()


class TetoIaTest(unittest.TestCase):
    """O gateway só chama o Claude se o teto de gasto permitir; API fora libera (o teto não pode travar a produção)."""

    class Api:
        def __init__(self, resposta=None, falha=False):
            self.resposta, self.falha, self.chamadas = resposta, falha, []

        def _req(self, metodo, rota, corpo=None, **kw):
            self.chamadas.append((metodo, rota))
            if self.falha:
                raise OSError("API fora")
            return self.resposta if metodo == "GET" else {"avisado": True}

    def test_liberado_nao_avisa(self):
        api = self.Api({"liberado": True})
        self.assertIsNone(G.teto_ia(api, "p1", lambda m: None))
        self.assertEqual(len(api.chamadas), 1)

    def test_teto_atingido_avisa_uma_vez_e_devolve_o_motivo(self):
        api = self.Api({"liberado": False, "motivo": "DIA", "hojeUsd": 25, "videoUsd": 3})
        r = G.teto_ia(api, "p1", lambda m: None)
        self.assertEqual(r["motivo"], "DIA")
        self.assertEqual(api.chamadas[1], ("POST", "/api/v1/ia/teto-atingido?pacote=p1&motivo=DIA"))

    def test_api_fora_libera(self):
        self.assertIsNone(G.teto_ia(self.Api(falha=True), "p1", lambda m: None))
