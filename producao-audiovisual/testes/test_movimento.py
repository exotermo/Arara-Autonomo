"""Beats que pedem o corpo em movimento (marco 103): detecção pelo catálogo e CORPO_PARADO pela telemetria. Sem Blender.

python3 -m unittest discover -s producao-audiovisual/testes -v
"""
import math
import sys
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "esteira"))

import movimento as MOV  # noqa: E402

# beats do episódio "Alma fora do selim" (a correção pedida: o boneco ficou duro, sem pedalar nem andar pelo parque)
BEATS = [
    {"ancora": "esse", "acao": "Pedala de calça jeans pelo caminho de terra, todo confiante."},
    {"ancora": "vinte", "acao": "Levanta do selim com cara de dor, pedalando em pé e balançando."},
    {"ancora": "tentou", "acao": "A almofada se solta do selim e sai voando para o gramado."},
    {"ancora": "chega", "acao": "Tira a bermuda da mochila, mostra o forro acolchoado para a câmera e a veste."},
    {"ancora": "forro", "acao": "Pedala sentado, tranquilo, de bermuda de ciclismo, sorrindo."},
    {"ancora": "agora", "acao": "Pisca para a câmera e passa pedalando pelo banco de praça."},
]


class Detectar(unittest.TestCase):
    def setUp(self):
        self.acoes = MOV.acoes_do_catalogo()

    def test_catalogo_tem_as_acoes_que_deslocam(self):
        desloca = {a["nome"] for a in self.acoes if a.get("desloca")}
        self.assertTrue({"pedalar", "andar"} <= desloca, desloca)
        pedalar = next(a for a in self.acoes if a["nome"] == "pedalar")
        self.assertEqual(pedalar["modulo"], "veiculos")
        self.assertIn("pernas", pedalar["partes"])

    def test_episodio_da_bicicleta(self):
        achados = MOV.detectar(BEATS, self.acoes)
        por_beat = {a["beat"]: a.get("acao") or a.get("falta") for a in achados}
        self.assertEqual([(a["beat"], a.get("acao")) for a in achados],
                         [(0, "pedalar"), (1, "pedalar"), (4, "pedalar"), (5, "pedalar")],
                         "levantar do selim em cima da bicicleta é pedalar em pé, não locomocao.levantar")
        md = MOV.orientacao(achados, BEATS)
        self.assertIn("veiculos.pedalar", md)
        self.assertIn("V.Bicicleta", md)
        self.assertIn("CORPO_PARADO", md)

    def test_especifico_cobre_o_generico_e_negacao(self):
        a = MOV.detectar([{"ancora": "x", "acao": "Anda de bicicleta até o banco"}], self.acoes)
        self.assertEqual([x["acao"] for x in a], ["pedalar"])
        a = MOV.detectar([{"ancora": "x", "acao": "Atravessa a sala correndo"}], self.acoes)
        self.assertEqual([x["acao"] for x in a], ["andar"])
        self.assertEqual(MOV.detectar([{"ancora": "x", "acao": "Para de pedalar e olha para a câmera"}], self.acoes), [])
        self.assertEqual(MOV.detectar([{"ancora": "x", "descricao": "Mostra o produto sorrindo"}], self.acoes), [])

    def test_movimento_que_falta_vira_aviso(self):
        a = MOV.detectar([{"ancora": "x", "acao": "Sai nadando pela piscina"}], self.acoes)
        self.assertEqual(a[0]["falta"], "nadar")
        self.assertIn("NÃO tem", MOV.orientacao(a, [{"ancora": "x", "acao": "Sai nadando pela piscina"}]))


def _tel(parado_de=None, fps=24, dur=12.0, passo=2):
    """Telemetria de pernas: pedalando em volta (raiz anda 2 m/s, pés giram) e, se pedido, parado num trecho."""
    out = []
    x = 0.0
    for f in range(1, int(dur * fps) + 1, passo):
        t = (f - 1) / fps
        parado = parado_de and parado_de[0] <= t <= parado_de[1]
        if not parado:
            x += 2.0 * passo / fps
        phi = 0.0 if parado else t * 6
        pes = {l: [0.08 * (1 if l == "d" else -1), 0.12 * math.sin(phi + (0 if l == "d" else math.pi)),
                   0.1 - 0.12 * math.cos(phi + (0 if l == "d" else math.pi))] for l in ("e", "d")}
        out.append({"quadro": f, "raiz": [x, 0.0, 0.0], "pes": pes})
    return {"pernas": out, "passo_corpo": passo}


PALAVRAS = [{"palavra": w, "inicio": t, "fim": t + 0.3} for w, t in
            (("esse", 0.5), ("vinte", 2.5), ("tentou", 4.5), ("chega", 6.0), ("forro", 8.0), ("agora", 10.0))]


class CorpoParado(unittest.TestCase):
    def setUp(self):
        self.acoes = MOV.acoes_do_catalogo()

    def test_pedalando_de_verdade_passa(self):
        problemas, det = MOV.conferir(_tel(), BEATS, PALAVRAS, 0.0, self.acoes)
        self.assertEqual(problemas, [])
        self.assertGreater(det["beat_1"]["andou_m"], 2.0)

    def test_boneco_duro_no_selim_reprova(self):
        problemas, det = MOV.conferir(_tel(parado_de=(0.0, 4.5)), BEATS, PALAVRAS, 0.0, self.acoes)
        self.assertEqual(len(problemas), 2, problemas)                   # beats "esse" e "vinte"
        self.assertIn("pede pedalar", problemas[0])
        self.assertIn("a raiz andou só", problemas[0])
        self.assertIn("os pés quase não se mexeram", problemas[0])

    def test_raiz_deslizando_com_perna_dura_reprova(self):
        tel = _tel()
        for s in tel["pernas"]:
            s["pes"] = {"e": [-0.08, 0.0, 0.1], "d": [0.08, 0.0, 0.1]}
        problemas, _ = MOV.conferir(tel, BEATS, PALAVRAS, 0.0, self.acoes)
        self.assertTrue(problemas and all("pés quase não se mexeram" in p and "raiz andou" not in p for p in problemas))

    def test_sem_telemetria_ou_sem_movimento_nao_confere(self):
        self.assertEqual(MOV.conferir({}, BEATS, PALAVRAS, 0.0, self.acoes), (None, {}))
        self.assertEqual(MOV.conferir(_tel(parado_de=(0, 12)), [BEATS[2], BEATS[3]], PALAVRAS, 0.0, self.acoes), (None, {}))


if __name__ == "__main__":
    unittest.main()
