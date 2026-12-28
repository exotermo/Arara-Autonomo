"""Testes do ator 2.5D: contrato, conferência da arte, serviço de ponta a ponta (API falsa + Blender real).

  python3 -m unittest producao-audiovisual.testes.test_ator25d     (da raiz; o teste do Blender leva ~20 s)
"""
import json
import shutil
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ator25d import contrato, figura, gerar_simulado, rasterizar, servico  # noqa: E402


def pasta_simulada(nome="Lampião Zumbi"):
    d = Path(tempfile.mkdtemp(prefix="t-a25-"))
    gerar_simulado.gerar({"nome": nome}, d)
    return d


class Contrato(unittest.TestCase):
    def setUp(self):
        self.d = pasta_simulada()
        self.addCleanup(shutil.rmtree, self.d, True)

    def manifesto(self):
        return json.loads((self.d / "camadas.json").read_text())

    def grava(self, m):
        (self.d / "camadas.json").write_text(json.dumps(m))

    def test_simulado_ordena_do_fundo_para_a_frente(self):
        cam = contrato.ler_manifesto(self.d)
        zs = [contrato.PAPEIS[c["papel"]][0] for c in cam]
        self.assertEqual(zs, sorted(zs))
        self.assertEqual(cam[0]["papel"], "sombra")
        self.assertEqual(cam[-1]["papel"], "braco_frente")

    def test_papel_que_falta_papel_repetido_e_pivo_ausente(self):
        m = self.manifesto()
        self.grava({"camadas": [c for c in m["camadas"] if c["papel"] != "boca_aberta"]})
        with self.assertRaisesRegex(contrato.ContratoInvalido, "boca_aberta"):
            contrato.ler_manifesto(self.d)
        self.grava({"camadas": m["camadas"] + [{"papel": "corpo", "arquivo": "corpo.svg", "pivo": [1, 1]}]})
        with self.assertRaisesRegex(contrato.ContratoInvalido, "duas vezes"):
            contrato.ler_manifesto(self.d)
        self.grava({"camadas": [{k: v for k, v in c.items() if k != "pivo"} if c["papel"] == "cabeca" else c for c in m["camadas"]]})
        with self.assertRaisesRegex(contrato.ContratoInvalido, "falta o pivo"):
            contrato.ler_manifesto(self.d)

    def test_arquivo_fora_da_pasta_papel_inventado_e_pivo_fora_da_tela(self):
        m = self.manifesto()
        for mudanca, esperado in ((lambda c: c.update(arquivo="../x.svg"), "sem subpastas"), (lambda c: c.update(papel="capa"), "não existe"),
                                  (lambda c: c.update(pivo=[5000, 1]), "dentro da tela"), (lambda c: c.update(arquivo="sumiu.svg"), "não existe")):
            m2 = json.loads(json.dumps(m))
            mudanca(m2["camadas"][3])
            self.grava(m2)
            with self.assertRaisesRegex(contrato.ContratoInvalido, esperado):
                contrato.ler_manifesto(self.d)


class Conferencia(unittest.TestCase):
    def setUp(self):
        self.d = pasta_simulada()
        self.addCleanup(shutil.rmtree, self.d, True)

    def prontas(self):
        return rasterizar.rasterizar(self.d, contrato.ler_manifesto(self.d))

    def test_arte_simulada_passa(self):
        self.assertEqual(rasterizar.conferir(self.prontas())[0], [])

    def test_svg_com_script_ou_imagem_e_barrado(self):
        (self.d / "corpo.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024"><script>x</script></svg>')
        with self.assertRaisesRegex(contrato.ContratoInvalido, "script"):
            self.prontas()
        (self.d / "corpo.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024"><image href="http://x/y.png"/></svg>')
        with self.assertRaisesRegex(contrato.ContratoInvalido, "image"):
            self.prontas()
        (self.d / "corpo.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="5" height="5"/></svg>')
        with self.assertRaisesRegex(contrato.ContratoInvalido, "viewBox"):
            self.prontas()

    def test_camada_vazia_cobrindo_tudo_e_rosto_desalinhado(self):
        base = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">{}</svg>'
        (self.d / "boca.svg").write_text(base.format(""))
        erros, _ = rasterizar.conferir(self.prontas())
        self.assertTrue(any('"boca"' in e and "vazia" in e for e in erros), erros)
        gerar_simulado.gerar({"nome": "X"}, self.d)
        (self.d / "corpo.svg").write_text(base.format('<rect width="1024" height="1024" fill="red"/>'))
        erros, _ = rasterizar.conferir(self.prontas())
        self.assertTrue(any('"corpo"' in e and "quase toda" in e for e in erros), erros)
        gerar_simulado.gerar({"nome": "X"}, self.d)
        (self.d / "boca_aberta.svg").write_text(base.format('<ellipse cx="200" cy="900" rx="40" ry="30"/>'))
        erros, _ = rasterizar.conferir(self.prontas())
        self.assertTrue(any("mesmo lugar" in e for e in erros), erros)

    def test_cabeca_abaixo_do_corpo_e_personagem_cortado(self):
        base = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">{}</svg>'
        (self.d / "cabeca.svg").write_text(base.format('<circle cx="512" cy="900" r="100" fill="#fa0"/>'))
        erros, _ = rasterizar.conferir(self.prontas())
        self.assertTrue(any("acima do corpo" in e for e in erros), erros)
        gerar_simulado.gerar({"nome": "X"}, self.d)
        (self.d / "corpo.svg").write_text(base.format('<rect x="0" y="520" width="500" height="320" fill="#0a0"/>'))
        erros, _ = rasterizar.conferir(self.prontas())
        self.assertTrue(any("borda" in e for e in erros), erros)
        gerar_simulado.gerar({"nome": "X"}, self.d)
        (self.d / "acessorio.svg").write_text(base.format('<rect x="340" y="30" width="340" height="60" fill="#a0a"/>'))   # 30 px do topo: passava com 8, não passa com 48
        erros, _ = rasterizar.conferir(self.prontas())
        self.assertTrue(any("48 px" in e for e in erros), erros)


class Medidas(unittest.TestCase):
    def test_figura_e_caixas_saem_dos_pngs_e_completar_grava_no_json(self):
        d = pasta_simulada()
        self.addCleanup(shutil.rmtree, d, True)
        prontas = rasterizar.rasterizar(d, contrato.ler_manifesto(d))
        _, caixas = rasterizar.conferir(prontas)
        saida = d / "saida"
        saida.mkdir()
        spec = {"tela": 1024, "camadas": []}
        for c in prontas:
            shutil.copyfile(c["png"], saida / f"camada-{c['papel']}.png")
            spec["camadas"].append({"papel": c["papel"], "arquivo": f"camada-{c['papel']}.png"})
        (saida / "ator25d.json").write_text(json.dumps(spec))
        completo = figura.completar(saida)
        x0, y0, x1, y1 = completo["figura"]
        self.assertTrue(0 < x0 < x1 < 1024 and 0 < y0 < y1 < 1024)
        sombra = [c for c in completo["camadas"] if c["papel"] == "sombra"][0]["caixa"]
        self.assertGreaterEqual(sombra[3], y1, "a sombra fica fora da figura, mas por baixo dela")
        for c in completo["camadas"]:
            self.assertEqual(c["caixa"], list(caixas[c["papel"]]), c["papel"])
        self.assertIn('"figura"', (saida / "ator25d.json").read_text(), "gravou no arquivo")


class Preset(unittest.TestCase):
    def test_motor_25d_registrado_com_padroes_de_legenda_no_topo_e_ainda_em_construcao(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "presets"))
        import presets
        spec = json.loads((Path(__file__).resolve().parents[1] / "presets" / "ator_25d.json").read_text())
        c = presets.completo(spec)
        self.assertEqual((c["motor"], c["legendas"]["posicao"], c["camera"]["corte_s"]), ("25d_camadas", "topo", 1.3))
        self.assertIn("25d_camadas", presets.MOTORES)
        raiz = Path(__file__).resolve().parents[2]
        self.assertEqual((raiz / "producao-audiovisual/presets/schema.json").read_text(), (raiz / "api/src/main/resources/preset-schema.json").read_text(),
                         "as duas cópias do schema precisam ser iguais")


class ApiFalsa:
    """Imita o que a API devolve; guarda o que o serviço enviou."""
    def __init__(self, ator=None):
        self.ator = ator or {"id": "a1", "nome": "Lampião Zumbi", "descricao": "d", "aparencia": "a", "personalidade": "p", "nota": None, "erro": None, "tentativas": 0, "versao": 0}
        self.enviados, self.etapas, self.falhas, self.assumidos = {}, [], [], 0

    def pedir(self, caminho, metodo="GET", corpo=None, tipo=None, tempo=120):
        if caminho.endswith("/fila"):
            return {"items": [self.ator]}
        raise AssertionError(caminho)

    def json(self, metodo, caminho, dados=None):
        if caminho.endswith("/assumir"):
            self.assumidos += 1
            return {**self.ator, "tentativas": self.assumidos, "versao": self.assumidos}
        if "/etapa/" in caminho:
            self.etapas.append(caminho.rsplit("/", 1)[1])
            return {}
        if caminho.endswith("/falha"):
            self.falhas.append(dados["erro"])
            return {}
        raise AssertionError(caminho)

    def enviar(self, ator, nome, arquivo, tipo):
        self.enviados[nome] = (tipo, Path(arquivo).stat().st_size)


class Servico(unittest.TestCase):
    def test_de_ponta_a_ponta_com_blender(self):
        api = ApiFalsa()
        ok = servico.processar(api, api.ator, servico.gerador_de("simulado"), log=lambda m: None, res=256)
        self.assertTrue(ok, api.falhas)
        self.assertEqual(api.etapas, ["ARTE", "PROFUNDIDADE"])
        self.assertEqual(api.falhas, [])
        for nome in ("ator25d.json", "contato.png", "previa.mp4", "camada-corpo.png", "camada-olhos_fechados.png"):
            self.assertIn(nome, api.enviados)
        self.assertEqual(api.enviados["previa.mp4"][0], "video/mp4")
        self.assertGreater(api.enviados["previa.mp4"][1], 5000)
        self.assertEqual(len([n for n in api.enviados if n.startswith("camada-")]), 12)

    def test_arte_reprovada_devolve_o_motivo_e_nao_conclui_etapa(self):
        def ruim(ficha, pasta, erro):
            gerar_simulado.gerar(ficha, pasta)
            (Path(pasta) / "corpo.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024"></svg>')
        api = ApiFalsa()
        self.assertFalse(servico.processar(api, api.ator, ruim, log=lambda m: None))
        self.assertEqual(api.etapas, [])
        self.assertEqual(len(api.falhas), 1)
        self.assertIn('"corpo"', api.falhas[0])

    def test_gerador_que_quebra_vira_falha_e_a_trava_do_claude(self):
        def quebra(ficha, pasta, erro):
            raise RuntimeError("o Claude não respondeu")
        api = ApiFalsa()
        self.assertFalse(servico.processar(api, api.ator, quebra, log=lambda m: None))
        self.assertEqual(api.falhas, ["o Claude não respondeu"])
        import os
        os.environ.pop("ARARA_ATOR_IA", None)
        with self.assertRaises(SystemExit):
            servico.gerador_de("claude")

    def test_ator_assumido_por_outro_e_pulado(self):
        class Ocupada(ApiFalsa):
            def json(self, metodo, caminho, dados=None):
                if caminho.endswith("/assumir"):
                    raise urllib.error.HTTPError("u", 409, "conflito", {}, None)
                return super().json(metodo, caminho, dados)
        api = Ocupada()
        self.assertFalse(servico.processar(api, api.ator, servico.gerador_de("simulado"), log=lambda m: None))
        self.assertEqual((api.etapas, api.falhas), ([], []))

    def test_erro_anterior_e_nota_chegam_ao_pedido_do_claude(self):
        from ator25d import gerar_claude
        p = gerar_claude.pedido({"nome": "X", "nota": "chapéu maior"}, "/tmp/x", '"boca": vazia')
        self.assertIn("chapéu maior", p)
        self.assertIn('"boca": vazia', p)


if __name__ == "__main__":
    unittest.main()
