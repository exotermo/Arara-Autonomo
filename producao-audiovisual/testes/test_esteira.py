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
import pacote  # noqa: E402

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


class Audio(unittest.TestCase):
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
        ]
        for mudar, codigo in casos:
            with self.assertRaises(pacote.ErroPacote) as ctx:
                self._carrega_com(mudar)
            self.assertEqual(ctx.exception.codigo, codigo)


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
