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


class DuasVozes(unittest.TestCase):
    def falas(self):
        ws = palavras("Esse é o Paulinho. Calma, eu só puxei! E caiu.")
        quem = ["narrador"] * 4 + ["personagem"] * 4 + ["narrador"] * 2
        return [{**w, "quem": q} for w, q in zip(ws, quem)]

    def test_bloco_nao_mistura_vozes(self):
        P = self.falas()
        blocos = legendas.blocos_auto(P, 15)
        k = 0
        for b in blocos:
            n = sum(b)
            self.assertEqual(len({w["quem"] for w in P[k:k + n]}), 1, b)
            k += n

    def test_estilos_por_voz(self):
        ass, info = legendas.gerar(self.falas(), 0.35, 4.0)
        self.assertIn("Style: Personagem,", ass)
        dialogos = [ln for ln in ass.splitlines() if ln.startswith("Dialogue:")]
        estilos = {ln.split(",")[3] for ln in dialogos}
        self.assertEqual(estilos, {"Fala", "Personagem"})
        self.assertTrue(all(legendas.ESCURO in ln or legendas.VERMELHO in ln for ln in dialogos if ",Personagem," in ln))
        self.assertGreater(info["personagem"], 0)
        ev = legendas.eventos_destaque(self.falas(), 0.35, 4.0)
        self.assertEqual({e["quem"] for e in ev}, {"narrador", "personagem"})

    def test_sem_quem_continua_um_estilo(self):
        ass, info = legendas.gerar(palavras("um dois três quatro"), 0.35, 3.0)
        self.assertNotIn(",Personagem,", ass.split("[Events]")[1])
        self.assertEqual(info["personagem"], 0)

    def test_pacote_03_falas_com_voz(self):
        def duas_vozes(d):
            d["versao_contrato"] = "0.3"
            d["narracao"]["vozes"] = {"narrador": "pm_alex", "personagem": "pm_santa"}
            trechos = ["Esse é o Paulinho.", "Calma, eu só puxei!"]
            d["roteiro"]["texto_narracao"] = " ".join(trechos)
            d["roteiro"]["beats"] = [{"ancora": "esse", "trecho": trechos[0], "quem": "narrador"},
                                     {"ancora": "calma", "trecho": trechos[1], "quem": "personagem"}]
        pk = Pacote()._carrega_com(duas_vozes)
        self.assertEqual(pacote.falas(pk), [{"quem": "narrador", "texto": "Esse é o Paulinho.", "voz": "pm_alex"},
                                            {"quem": "personagem", "texto": "Calma, eu só puxei!", "voz": "pm_santa"}])

        def divergente(d):
            duas_vozes(d)
            d["roteiro"]["texto_narracao"] = "Outro texto."
        with self.assertRaises(pacote.ErroPacote) as ctx:
            Pacote()._carrega_com(divergente)
        self.assertEqual(ctx.exception.codigo, "FALAS_DIVERGEM")
        self.assertIsNone(pacote.falas(pacote.carregar(EXEMPLO)))   # 0.2 sem quem: uma voz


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

def _sondar(arquivo, campos):
    return subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", f"stream={campos}",
                           "-of", "csv=p=0", str(arquivo)], capture_output=True, text=True, check=True).stdout.strip()


class Previa(unittest.TestCase):
    """Prévia para aprovação: cópia reduzida 9:16 do vídeo final, abaixo do limite do Pombo."""
    def test_reduz_e_respeita_limite(self):
        import montagem
        with tempfile.TemporaryDirectory() as tmp:
            final, prev = Path(tmp, "final.mp4"), Path(tmp, "previa.mp4")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=720x1280:rate=24:duration=3",
                            "-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-pix_fmt", "yuv420p",
                            *montagem.encoder_h264(), "-c:a", "aac", "-shortest", str(final)], check=True)
            info = montagem.previa(final, prev)
            self.assertEqual(_sondar(prev, "width,height"), "360,640")
            self.assertEqual(info["bytes"], prev.stat().st_size)
            self.assertLess(prev.stat().st_size, montagem.PREVIA_MAX_BYTES)
            limite = int(info["bytes"] * 0.95)                           # força o modo por bitrate
            info = montagem.previa(final, prev, max_bytes=limite)
            self.assertEqual(info["modo"], "bitrate")
            self.assertLessEqual(prev.stat().st_size, limite)


class Musica(unittest.TestCase):
    def test_ducking_abaixa_musica_durante_a_fala(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as tmp:
            voz, mus, out = Path(tmp, "voz.wav"), Path(tmp, "mus.wav"), Path(tmp, "out.wav")
            sr = audio.SR
            x = np.zeros(sr * 4)
            x[sr:2 * sr] = 0.5 * np.sin(2 * np.pi * 300 * np.arange(sr) / sr)   # "fala" só entre 1 s e 2 s
            audio.gravar_wav(voz, x)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=1000:duration=1.5",
                            str(mus)], check=True)                           # curta: precisa repetir
            reg = audio.com_musica(voz, mus, out, 4.0, ganho_db=-6.0, ducking=True)
            self.assertTrue(reg["ducking"])
            import wave
            with wave.open(str(out)) as w:
                self.assertAlmostEqual(w.getnframes() / w.getframerate(), 4.0, places=1)
                y = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2)[:, 0] / 32768

            def energia_1khz(a, b):
                seg = y[int(a * sr):int(b * sr)]
                f = np.abs(np.fft.rfft(seg))
                fr = np.fft.rfftfreq(len(seg), 1 / sr)
                return f[(fr > 950) & (fr < 1050)].sum()
            self.assertGreater(energia_1khz(0.2, 0.9), 0)                 # música presente antes da fala
            self.assertGreater(energia_1khz(2.6, 3.0), 0)                 # e depois do loop (1,5 s repetido)
            self.assertLess(energia_1khz(1.3, 1.9), 0.5 * energia_1khz(0.2, 0.8))   # abaixa sob a voz


if __name__ == "__main__":
    unittest.main()


import verificar  # noqa: E402


class CorpoEProduto(unittest.TestCase):
    def tel(self, n=96, produto=(300, 300, 460, 520), rosto=(260, 100, 460, 300), sem_produto=()):
        q = {str(f): {"rosto": list(rosto), "produto": None if f in sem_produto else list(produto)} for f in range(1, n + 1)}
        return {"largura": 720, "altura": 1280, "quadros": q}

    def test_interpenetracao(self):
        self.assertEqual(verificar.conferir_corpo({"quadros": {}}, 24), (None, []))
        tel = {"quadros": {}, "interpenetracao": [{"quadro": 9, "membro": "palma_e", "corpo": "moletom", "vertices": 250},
                                                  {"quadro": 11, "membro": "manga_e", "corpo": "moletom", "vertices": 2}]}
        prob, quadros = verificar.conferir_corpo(tel, 24)
        self.assertEqual(quadros, [9])
        self.assertIn("palma_e dentro de moletom", prob[0])

    def test_tempos_beats_em_ordem(self):
        pal = [{"palavra": w, "inicio": i * 0.5, "fim": i * 0.5 + 0.4} for i, w in enumerate("Calma calma, olha isso".split())]
        bts = [{"ancora": "calma"}, {"ancora": "calma"}, {"ancora": "isso"}, {"ancora": "nada"}]
        self.assertEqual(verificar.tempos_beats(bts, pal, 0.35), [0.35, 0.85, 1.85, None])

    def _pal(self):
        return [{"palavra": "olha", "inicio": 1.0, "fim": 1.3, "quem": "personagem"},
                {"palavra": "isso", "inicio": 1.4, "fim": 1.8, "quem": "personagem"}]

    def test_produto_ok(self):
        bts = [{"ancora": "olha", "mostra_produto": True}]
        prob, det = verificar.conferir_produto(self.tel(), bts, self._pal(), 0.0, 24)
        self.assertEqual(prob, [])
        self.assertGreaterEqual(det["segundos_legivel"][0], 1.5)

    def test_produto_pequeno_tapa_boca_e_some(self):
        bts = [{"ancora": "olha", "mostra_produto": True}]
        pequeno = self.tel(produto=(300, 300, 340, 340))
        prob, _ = verificar.conferir_produto(pequeno, bts, self._pal(), 0.0, 24)
        self.assertTrue(any("visível e grande" in x for x in prob))
        na_boca = self.tel(produto=(250, 200, 470, 420))
        prob, _ = verificar.conferir_produto(na_boca, bts, self._pal(), 0.0, 24)
        self.assertTrue(any("tapa a boca" in x for x in prob))
        some = self.tel(sem_produto=range(60, 80))
        prob, _ = verificar.conferir_produto(some, bts, self._pal(), 0.0, 24)
        self.assertTrue(any("sai de quadro" in x for x in prob))

    def test_sem_mostra_produto_nao_avalia(self):
        self.assertEqual(verificar.conferir_produto(self.tel(), [{"ancora": "olha"}], self._pal(), 0.0, 24), (None, {}))


class Cotovelos(unittest.TestCase):
    def test_trechos_por_lado(self):
        self.assertEqual(verificar.conferir_cotovelos({"quadros": {}}, 24), (None, []))
        tel = {"passo_corpo": 2, "cotovelos": [{"quadro": q, "lado": "e", "dentro_m": 0.1} for q in (217, 219, 221, 301)]}
        prob, quadros = verificar.conferir_cotovelos(tel, 24)
        self.assertEqual(quadros, [217, 219, 221, 301])
        self.assertEqual(len(prob), 2)
        self.assertIn("9.00s a 9.17s: cotovelo e", prob[0])


class RotulosELegenda(unittest.TestCase):
    def _palavras(self):
        return [{"palavra": "Olha", "inicio": 0.0, "fim": 0.3, "quem": "narrador"},
                {"palavra": "isso.", "inicio": 0.3, "fim": 0.6, "quem": "narrador"},
                {"palavra": "Socorro!", "inicio": 1.0, "fim": 1.5, "quem": "personagem"}]

    def test_rotulo_por_bloco_com_estilo_de_quem_fala(self):
        txt, info = legendas.gerar(self._palavras(), 0.35, 3.0, rotulos={"narrador": "Narrador", "personagem": "Zé"})
        self.assertEqual(info["rotulos"], 2)
        self.assertIn(",RotuloNarrador,,0,0,", txt)
        self.assertIn("NARRADOR", txt)
        self.assertIn("RotuloPersonagem", txt)
        self.assertIn("{\\frz3}ZÉ", txt)

    def test_sem_rotulos_em_pacote_de_voz_unica(self):
        _, info = legendas.gerar(self._palavras(), 0.35, 3.0)
        self.assertEqual(info["rotulos"], 0)
        self.assertIsNone(pacote.rotulos({"roteiro": {"beats": [{"ancora": "x"}]}, "narracao": {"voz": "a"}}))


class ProdutoNoRosto(unittest.TestCase):
    def test_produto_colado_no_rosto_reprova(self):
        quadros = {str(q): {"rosto": [235, 320, 485, 572], "produto": [131, 354, 277, 706]} for q in range(1, 120)}
        beats = [{"ancora": "Olha", "mostra_produto": True}]
        pal = [{"palavra": "Olha", "inicio": 0.0, "fim": 0.3, "quem": "narrador"}]
        prob, det = verificar.conferir_produto({"quadros": quadros}, beats, pal, 0.0)
        self.assertTrue(any("colado no rosto" in x for x in prob))
        quadros = {str(q): {"rosto": [235, 320, 485, 572], "produto": [60, 354, 220, 706]} for q in range(1, 120)}
        prob, _ = verificar.conferir_produto({"quadros": quadros}, beats, pal, 0.0)
        self.assertFalse(any("colado no rosto" in x for x in prob))


class BracoDuroEFaixaDaLegenda(unittest.TestCase):
    @staticmethod
    def _amostras(lado, quadros, angulo=100.0, fora=0.05, pulso=(0.05, -0.3, -0.3), mexe=0.0):
        return [{"quadro": q, "lado": lado, "angulo": angulo, "fora_m": fora,
                 "pulso": [pulso[0] + mexe * (k % 2), pulso[1], pulso[2]]} for k, q in enumerate(quadros)]

    def test_esticado_no_limite_por_mais_de_1s(self):
        qs = list(range(1, 241, 2))
        tel = {"passo_corpo": 2, "bracos": self._amostras("d", qs[:40]) +
               self._amostras("d", qs[40:80], angulo=179.7, fora=0.25, mexe=0.05) + self._amostras("d", qs[80:])}
        prob, quadros = verificar.conferir_bracos(tel, 24)
        self.assertEqual(len(prob), 1)
        self.assertIn("esticado no limite", prob[0])
        self.assertTrue(quadros)

    def test_congelado_no_ar_mas_nao_em_repouso(self):
        qs = list(range(1, 289, 2))                  # 12 s
        no_ar = self._amostras("d", qs, fora=0.25, pulso=(0.25, -0.28, -0.13))
        prob, _ = verificar.conferir_bracos({"passo_corpo": 2, "bracos": no_ar}, 24)
        self.assertTrue(any("congelado" in x for x in prob))
        repouso = self._amostras("d", qs, fora=0.01, pulso=(0.01, -0.34, -0.26))
        self.assertEqual(verificar.conferir_bracos({"passo_corpo": 2, "bracos": repouso}, 24), ([], []))
        balanca = self._amostras("d", qs, fora=0.25, pulso=(0.25, -0.28, -0.13), mexe=0.03)
        self.assertEqual(verificar.conferir_bracos({"passo_corpo": 2, "bracos": balanca}, 24)[0], [])
        self.assertEqual(verificar.conferir_bracos({"quadros": {}}, 24), (None, []))

    def test_produto_grande_mas_na_faixa_da_legenda(self):
        beats = [{"ancora": "olha", "mostra_produto": True}]
        pal = [{"palavra": "olha", "inicio": 1.0, "fim": 1.3, "quem": "narrador"}]
        embaixo = {str(f): {"rosto": [260, 100, 460, 300], "produto": [250, 800, 470, 1100]} for f in range(1, 140)}
        prob, _ = verificar.conferir_produto({"quadros": embaixo}, beats, pal, 0.0, 24)
        self.assertTrue(any("faixa da legenda" in x for x in prob))
        # o uso (zona "uso") acima da legenda resolve, mesmo com o rolo embaixo
        for z in embaixo.values():
            z["uso"] = [480, 300, 700, 520]
        prob, det = verificar.conferir_produto({"quadros": embaixo}, beats, pal, 0.0, 24)
        self.assertFalse(any("faixa da legenda" in x for x in prob))
        self.assertGreaterEqual(det["segundos_legivel"][0], 1.5)


class Progresso(unittest.TestCase):
    def test_barra_e_pesos(self):
        import progresso as P
        self.assertEqual(P.barra(0), "░" * 10)
        self.assertEqual(P.barra(50), "▓" * 5 + "░" * 5)
        self.assertEqual(P.pct("render", 0.5), 66)
        self.assertEqual(P.pct("render", 2.0), 92)
        self.assertEqual(P.faixa(0.26), 1)
        t = P.texto("render", 0.5, "quadro 312/624", "Fios em greve")
        self.assertIn("66%", t)
        self.assertIn("Render (quadro 312/624)", t)
        self.assertTrue(t.endswith("Fios em greve"))

    def test_repassador_envia_uma_vez_por_faixa_e_ignora_etapas_rapidas(self):
        import tempfile
        import progresso as P
        with tempfile.TemporaryDirectory() as d:
            enviados = []
            r = P.Repassador(d, enviados.append, "Ep")
            self.assertIsNone(r.verificar())                       # sem arquivo
            P.gravar(d, "trilha", 0.0)
            self.assertIsNone(r.verificar())                       # etapa rápida não avisa
            P.gravar(d, "narracao", 0.0)
            r.verificar()
            r.verificar()
            for k in (0, 10, 160, 170, 330, 470, 624):
                P.gravar(d, "render", k / 624, f"quadro {k}/624")
                r.verificar()
            self.assertEqual([(c["etapa"], c["faixa"]) for c in enviados if not c.get("silencioso")],
                             [("narracao", 0), ("render", 1), ("render", 2), ("render", 3)])

    def test_batimento_atualiza_o_painel_em_silencio_e_com_intervalo(self):
        import tempfile
        import progresso as P
        with tempfile.TemporaryDirectory() as d:
            enviados, agora = [], [1000.0]
            r = P.Repassador(d, enviados.append, "Ep", intervalo=10.0, relogio=lambda: agora[0])
            P.gravar(d, "trilha", 0.0)
            r.verificar(); r.verificar()                                # primeira vai, a repetida não
            self.assertEqual([(c["etapa"], c.get("silencioso")) for c in enviados], [("trilha", True)])
            P.gravar(d, "legendas", 0.5, "palavra 9/18")
            agora[0] += 3; r.verificar()                                # mudou, mas dentro do intervalo
            self.assertEqual(len(enviados), 1)
            agora[0] += 8; r.verificar()                                # passou o intervalo
            self.assertEqual([c["etapa"] for c in enviados], ["trilha", "legendas"])
            self.assertTrue(all(c.get("silencioso") for c in enviados))
            self.assertIn("pct", enviados[1])

    def test_api_fora_do_ar_nao_derruba(self):
        import tempfile
        import progresso as P

        def quebra(_):
            raise OSError("api fora")
        with tempfile.TemporaryDirectory() as d:
            P.gravar(d, "montagem", 0.0)
            self.assertEqual(P.Repassador(d, quebra, log=lambda *_: None).verificar()["etapa"], "montagem")


class PersonagemForaDeQuadro(unittest.TestCase):
    def tel(self, fora, total=240):
        return {"quadros": {str(q): {"rosto": None if q in fora else [100, 100, 200, 200]} for q in range(1, total + 1)}}

    def test_sumiu_por_3_segundos(self):
        prob, quadros = verificar.conferir_personagem(self.tel(set(range(49, 130))), 24)   # 3,4 s
        self.assertEqual(len(prob), 1)
        self.assertIn("2.00s a 5.33s", prob[0])
        self.assertTrue(quadros)

    def test_saidas_curtas_passam(self):
        self.assertEqual(verificar.conferir_personagem(self.tel(set(range(49, 100))), 24)[0], [])   # 2,1 s

    def test_ultimo_segundo_nao_conta(self):
        self.assertEqual(verificar.conferir_personagem(self.tel(set(range(150, 241))), 24)[0], [])

    def test_sem_zona_rosto_nao_se_aplica(self):
        self.assertEqual(verificar.conferir_personagem({"quadros": {"1": {"produto": None}}}, 24), (None, []))
        self.assertEqual(verificar.conferir_personagem({}, 24), (None, []))


class GraficosAss(unittest.TestCase):
    """Gráficos de tela (explicativo e quiz) em ASS à parte."""

    def setUp(self):
        import graficos_ass
        self.G = graficos_ass
        self.pal = [{"palavra": w, "inicio": i * 0.5, "fim": i * 0.5 + 0.4} for i, w in
                    enumerate("o cabo caiu de novo então ele tentou fita e depois o organizador resolveu tudo".split())]
        self.pk = {"produto": {"nome_generico": "Organizador de cabos — adesivo"},
                   "roteiro": {"problema": "cabo caindo da mesa", "beats": [
                       {"ancora": "cabo"}, {"ancora": "então"}, {"ancora": "fita"}, {"ancora": "organizador", "mostra_produto": True},
                       {"ancora": "tudo"}]}}

    def test_sem_grafico_ligado_nao_gera(self):
        self.assertIsNone(self.G.gerar({"graficos": {}}, self.pk, self.pal, 0.35, 9.0))

    def test_explicativo_tem_etiqueta_passos_e_icones(self):
        txt = self.G.gerar({"graficos": {"etiqueta_tema": True, "passos_numerados": True, "icones_certo_errado": True},
                            "visual": {"paleta": {"primaria": "#f26b1d"}}}, self.pk, self.pal, 0.35, 9.0)
        self.assertIn("ORGANIZADOR DE CABOS", txt)
        self.assertIn("&H001D6BF2&", txt)                        # cor do tema em BGR
        for n in ("}1", "}2", "}3"):
            self.assertIn(n, txt)
        self.assertNotIn("Fala", txt)                           # nada de legenda aqui

    def test_quiz_tem_a_resposta_certa_no_produto(self):
        q = self.G.quiz_do_pacote(self.pk)
        self.assertEqual(q["opcoes"][q["correta"]], "Organizador de cabos")
        self.assertTrue(q["pergunta"].startswith("O que resolve cabo caindo"))
        txt = self.G.gerar({"graficos": {"quiz": {"ativo": True, "contagem_s": 5}}}, self.pk, self.pal, 0.35, 9.0)
        self.assertIn("ORGANIZADOR DE CABOS", txt)
        self.assertIn("&H006BB23B&", txt)                       # verde da resposta
        self.assertNotIn("passos", txt)
        self.pk["roteiro"]["quiz"] = {"pergunta": "Qual?", "opcoes": ["A1", "B1", "C1"], "correta": 2}
        self.assertEqual(self.G.quiz_do_pacote(self.pk)["correta"], 2)
