"""Testes rápidos das partes da esteira que não precisam de Blender nem Kokoro.

python3 -m unittest discover -s producao-audiovisual/testes -v
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "esteira"))

import audio  # noqa: E402
import legendas  # noqa: E402
import legendas_filmcraft  # noqa: E402
import pacote  # noqa: E402
import pausas  # noqa: E402

EXEMPLO = AQUI.parent / "contrato/exemplo-pacote.json"


def palavras(texto, passo=0.3):
    return [{"palavra": w, "inicio": i * passo, "fim": i * passo + passo * 0.8} for i, w in enumerate(texto.split())]


class Legendas(unittest.TestCase):
    def test_mascara(self):
        self.assertEqual(legendas.mascarar("caralho!"), "c#r@lh%!")
        self.assertEqual(legendas.mascarar("Porra"), "P#rr@")

    def test_blocos_respeitam_limite_e_frase(self):
        ps = palavras("Três por cento de bateria, e o cabo do carregador não chega na cama.")
        blocos = legendas.blocos_auto(ps, max_car=15)
        self.assertEqual(sum(sum(b) for b in blocos), len(ps))
        i = 0
        for b in blocos:
            self.assertLessEqual(len(b), 2)
            for n in b:
                linha = " ".join(p["palavra"] for p in ps[i:i + n])
                self.assertLessEqual(len(linha), 15, linha)
                i += n

    def test_ass_censura_e_destaque(self):
        ps = palavras("cai de cara no chão, caralho!")
        ass, info = legendas.gerar(ps, 0.35, 4.0, censura=["caralho"])
        self.assertIn("c#r@lh%!", ass)
        self.assertNotIn("caralho", ass.split("[Events]")[1])
        self.assertIn(legendas.AMARELO, ass)
        self.assertEqual(info["censuradas"], ["caralho!"])


    def test_eventos_destaque_faixas(self):
        ps = palavras("meu celular morreu de novo, caralho!")
        evs = legendas.eventos_destaque(ps, 0.35, 3.0, censura=["caralho"], blocos=[[2, 3], [1]])
        ativos = [e["texto"][e["destaque"][0]:e["destaque"][1]] for e in evs if e["destaque"]]
        self.assertEqual(ativos, ["meu", "celular", "morreu", "de", "novo,", "c#r@lh%!"])
        self.assertEqual(evs[0]["texto"], "meu celular\nmorreu de novo,")
        for a, b in zip(evs, evs[1:]):
            self.assertLessEqual(a["fim"], b["ini"] + 1e-6)

    def test_filmcraft_em_quadros_sem_sobreposicao(self):
        ps = palavras("um cabo mais comprido e pronto", passo=0.07)
        evs = legendas_filmcraft.em_quadros(legendas.eventos_destaque(ps, 0.35, 1.0), 24)
        for a, b in zip(evs, evs[1:]):
            self.assertLessEqual(a["q1"], b["q0"])
        cmds = legendas_filmcraft.comandos_criar(evs, 68, 720, 1280)
        self.assertEqual(len([c for c in cmds if c["id"] == "graphics.newText"]), len(evs))
        est = legendas_filmcraft.comandos_estilo(list(range(len(evs))), evs)
        cores = [c for c in est if c["id"] == "graphics.setCharStyle"]
        self.assertTrue(all(c["params"]["style"]["color"] == legendas_filmcraft.AMARELO for c in cores))


class Pausas(unittest.TestCase):
    def test_duas_pausas_deslocam_por_indice(self):
        import numpy as np
        sr = 1000
        ps = [{"palavra": w, "inicio": i * 0.5, "fim": i * 0.5 + 0.3} for i, w in enumerate("a cama b cama... c".split())]
        x = np.ones(int(2.6 * sr), np.float32)
        novo, ps2, reg = pausas.inserir(x, sr, ps, [{"apos": "a", "segundos": 1.0}, {"apos": "cama", "n": 1, "segundos": 1.0}])
        self.assertEqual(len(novo), len(x) + 2 * sr)
        self.assertEqual([p["inicio"] for p in ps2], [0.0, 1.5, 2.0, 2.5, 4.0])
        self.assertAlmostEqual(reg[1]["t"] - reg[0]["t"], 1.5 + 1.0, delta=0.25)    # tempo já na linha final

    def test_palavra_inexistente(self):
        import numpy as np
        with self.assertRaises(ValueError):
            pausas.inserir(np.zeros(100, np.float32), 100, palavras("oi tudo"), [{"apos": "nada", "segundos": 1}])


class Audio(unittest.TestCase):
    def test_bipe_parcial_so_no_miolo(self):
        ps = [{"palavra": "caralho!", "inicio": 1.0, "fim": 1.4}]
        (j,), cfg = audio.janelas_censura(ps, 0.0, ["caralho"])
        self.assertEqual(cfg["modo"], "parcial")
        self.assertGreater(j[0], 1.05)
        self.assertLess(j[1], 1.3)
        (j2,), _ = audio.janelas_censura(ps, 0.0, ["caralho"], {"modo": "inteiro"})
        self.assertLess(j2[0], 1.0)
        self.assertGreater(j2[1], 1.4)

    def test_bipe_limpo_depois_do_estouro(self):
        import numpy as np
        ps = [{"palavra": "cara", "inicio": 0.1, "fim": 0.4}, {"palavra": "caralho", "inicio": 0.5, "fim": 0.9}]
        voz = 0.6 * np.sin(2 * np.pi * 180 * np.arange(int(1.2 * audio.SR)) / audio.SR).astype(np.float32)
        mix, reg = audio.mixar(ps, voz, 0.0, 1.2, censura=["caralho"], estouro=[{"t0": 0.0, "t1": 1.2}])
        i0, i1 = (int(t * audio.SR) for t in reg["bipes"][0])
        meio = mix[i0 + 400:i1 - 400]
        esp = np.abs(np.fft.rfft(meio * np.hanning(len(meio))))
        f = np.fft.rfftfreq(len(meio), 1 / audio.SR)
        pico = f[np.argmax(esp)]
        self.assertAlmostEqual(pico, 1000, delta=30)
        harm = esp[(f > 2900) & (f < 3100)].max() / esp.max()
        self.assertLess(20 * np.log10(harm + 1e-12), -30)        # sem harmônico de saturação

    def test_estouro_limita_pico(self):
        import numpy as np
        t = np.linspace(0, 1, 48000, endpoint=False)
        x = 0.5 * np.sin(2 * np.pi * 220 * t)
        y = audio.estourar(x, ganho_db=16)
        self.assertLessEqual(float(np.max(np.abs(y))), 1.0)
        self.assertGreater(float(np.mean(np.abs(y))), float(np.mean(np.abs(x))))

    def test_efeitos_sinteticos(self):
        for tipo in ("impacto", "ploc", "bonk", "boing", "whoosh"):
            s = audio.sfx(tipo)
            self.assertGreater(len(s), 100, tipo)


class Pacote(unittest.TestCase):
    def _carrega_com(self, mudar):
        d = json.loads(EXEMPLO.read_text())
        mudar(d)
        with tempfile.NamedTemporaryFile("w", suffix=".json", dir=EXEMPLO.parent, delete=False) as f:
            json.dump(d, f)
        try:
            return pacote.carregar(f.name)
        finally:
            Path(f.name).unlink()

    def test_exemplo_valido(self):
        pk = pacote.carregar(EXEMPLO)
        self.assertEqual(pk["narracao"]["voz"], "pm_santa")

    def test_regras(self):
        casos = [
            (lambda d: d["narracao"].update(voz="microsoft-x"), "VOZ_PROIBIDA"),
            (lambda d: d["produto"].update(preco="R$ 10"), "PRODUTO_CAMPO_PROIBIDO"),
            (lambda d: d["produto"]["afirmacoes"].append({"texto": "dura 10 anos"}), "AFIRMACAO_SEM_FONTE"),
            (lambda d: d["roteiro"].update(texto_narracao="compre em http://x"), "LINK_NO_ROTEIRO"),
            (lambda d: d["visual"].update(resolucao=[1280, 720]), "FORMATO"),
            (lambda d: d.update(versao_contrato="9"), "VERSAO_CONTRATO"),
            (lambda d: d["narracao"].update(pausas=[{"apos": "x", "segundos": 9}]), "PAUSA_INVALIDA"),
            (lambda d: d["censura"].update(bipe={"modo": "metade"}), "BIPE_MODO"),
            (lambda d: d["censura"].update(bipe={"modo": "parcial", "de": 0.8, "ate": 0.2}), "BIPE_FAIXA"),
            (lambda d: d["montagem"].update(destaque_filmcraft="neon"), "MONTAGEM_DESTAQUE"),
        ]
        for mudar, codigo in casos:
            with self.assertRaises(pacote.ErroPacote) as ctx:
                self._carrega_com(mudar)
            self.assertEqual(ctx.exception.codigo, codigo)


class Acervo(unittest.TestCase):
    def test_catalogo(self):
        cat = json.loads((AQUI.parent / "blender/acervo/catalogo.json").read_text())
        nomes = [a["nome"] for a in cat["ativos"]]
        self.assertEqual(len(nomes), len(set(nomes)))
        for a in cat["ativos"]:
            for k in ("nome", "categoria", "descricao", "dims", "medido", "ancoras", "params"):
                self.assertIn(k, a, a["nome"])
        for essencial in ("cama_solteiro", "vaso_planta", "celular", "criado_mudo", "abajur", "quarto_noite"):
            self.assertIn(essencial, nomes)

    def test_cenario_do_episodio_usa_ativos_do_catalogo(self):
        cat = {a["nome"]: a for a in json.loads((AQUI.parent / "blender/acervo/catalogo.json").read_text())["ativos"]}
        spec = json.loads((AQUI.parent.parent / "experimentos/episodio-01-cabo-curto/cenario.json").read_text())
        feitos = {}
        for item in [spec["comodo"], *spec["objetos"]]:
            self.assertIn(item["ativo"], cat)
            self.assertLessEqual(set(item.get("params", {})), set(cat[item["ativo"]]["params"]))
            if "sobre" in item:
                base, _, anc = item["sobre"].partition(".")
                self.assertIn(anc, cat[feitos[base]]["ancoras"])
            feitos[item.get("nome", item["ativo"])] = item["ativo"]


class Esquemas(unittest.TestCase):
    def test_json_validos(self):
        for f in ("pacote.schema.json", "resultado.schema.json", "exemplo-pacote.json"):
            json.loads((AQUI.parent / "contrato" / f).read_text())

    def test_cli_ajuda(self):
        r = subprocess.run([sys.executable, str(AQUI.parent / "esteira/executar.py"), "--help"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
