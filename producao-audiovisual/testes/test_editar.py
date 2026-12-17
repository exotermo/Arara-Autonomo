"""Testes do motor de edição (marco 093): usa ffmpeg de verdade com uma placa e uma trilha sintéticas."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "esteira"))
import edl as E   # noqa: E402
import editar as M   # noqa: E402

DUR = 8.0
ASS = """[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Fala,Noto Sans Black,68,&H00FFFFFF,&H00FFFFFF,&H00141414,&H96000000,0,0,0,0,100,100,1,0,1,5,3,2,40,40,256,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.50,0:00:01.50,Fala,,0,0,0,,{\\c&H0000E6FF&}Oi {\\c&H00FFFFFF&}gente
Dialogue: 0,0:00:03.00,0:00:04.00,Fala,,0,0,0,,corta isso
Dialogue: 0,0:00:06.00,0:00:07.00,Fala,,0,0,0,,fim
"""


def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def sonda(arq, entradas, campo):
    return subprocess.run(["ffprobe", "-v", "error", "-show_entries", entradas, "-of", "default=nw=1:nk=1", str(arq)],
                          capture_output=True, text=True, check=True).stdout.split()


class EditarTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        t = Path(cls.tmp.name)
        cls.placa, cls.trilha, cls.ass = t / "placa.mov", t / "trilha.wav", t / "legendas.ass"
        ff("-f", "lavfi", "-i", f"testsrc2=s=720x1280:r=24:d={DUR}", "-c:v", "mjpeg", "-q:v", "4", "-pix_fmt", "yuvj420p", str(cls.placa))
        ff("-f", "lavfi", "-i", f"sine=f=220:d={DUR}:sample_rate=48000", "-ac", "2", "-c:a", "pcm_s16le", str(cls.trilha))
        cls.ass.write_text(ASS, encoding="utf-8")
        cls.musicas = t / "musica"
        cls.musicas.mkdir()
        ff("-f", "lavfi", "-i", "sine=f=440:d=3:sample_rate=44100", "-ac", "2", str(cls.musicas / "tom.wav"))
        (cls.musicas / "catalogo.json").write_text(json.dumps({"faixas": [
            {"id": "tom-01", "nome": "Tom", "arquivo": "tom.wav", "licenca": "CC0", "fonte": "gerado no teste"},
            {"id": "sem-licenca", "nome": "X", "arquivo": "tom.wav", "licenca": ""}]}), encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def rodar(self, itens, nome="o.mp4"):
        edl = E.validar({"versao": 1, "itens": itens}, DUR, faixas={"tom-01"})
        saida = Path(self.tmp.name) / nome
        reg = M.editar(self.placa, self.trilha, self.ass, edl, saida, DUR, musicas_dir=self.musicas)
        return saida, reg, edl

    def duracao(self, arq):
        return float(sonda(arq, "format=duration", "")[0])

    def test_sem_itens_mantem_duracao_streams_e_tamanho(self):
        saida, reg, _ = self.rodar([])
        self.assertAlmostEqual(self.duracao(saida), DUR, delta=0.15)
        self.assertEqual(sonda(saida, "stream=width,height", "")[:2], ["720", "1280"])
        self.assertEqual(sorted(sonda(saida, "stream=codec_name", "")), ["aac", "h264"])
        self.assertAlmostEqual(reg["loudness"]["output_i"], -16, delta=1.0)

    def test_corte_e_velocidade_mudam_a_duracao(self):
        saida, reg, _ = self.rodar([{"id": "c", "tipo": "corte", "de": 2, "ate": 3},
                                    {"id": "v", "tipo": "velocidade", "de": 4, "ate": 6, "fator": 2}])
        esperado = DUR - 1 - 1   # 1 s cortado; 2 s a 2x viram 1 s
        self.assertAlmostEqual(reg["duracao_s"], esperado, places=2)
        self.assertAlmostEqual(self.duracao(saida), esperado, delta=0.2)

    def test_tudo_junto_sem_quebrar_e_texto_hostil_nao_vira_filtro(self):
        saida, reg, _ = self.rodar([
            {"id": "z", "tipo": "zoom", "de": 1, "ate": 2.5, "intensidade": 1.3},
            {"id": "t", "tipo": "tremida", "de": 5, "ate": 5.5, "forca": 5},
            {"id": "f", "tipo": "flash", "em": 3},
            {"id": "s", "tipo": "sfx", "efeito": "impacto", "em": 5},
            {"id": "m", "tipo": "musica", "faixa": "tom-01", "inicio": 0, "fim": None, "ganho_db": -20, "ducking": True},
            {"id": "x", "tipo": "texto", "texto": "ESPERA: 100% %{localtime} 'ok' \\ {x} ,;[a]", "de": 0, "ate": 2, "pos": "topo", "tamanho": 70}])
        self.assertAlmostEqual(self.duracao(saida), DUR, delta=0.2)
        self.assertEqual(reg["musica"], "tom-01")
        self.assertAlmostEqual(reg["loudness"]["output_i"], -16, delta=1.0)
        self.assertLessEqual(reg["loudness"]["output_tp"], -1.0)

    def test_legenda_pode_ser_desligada_e_remapeada(self):
        seg = E.segmentos(E.validar({"versao": 1, "itens": [{"id": "c", "tipo": "corte", "de": 2.5, "ate": 5}]}, DUR), DUR)
        novo = M.ass_remapeado(ASS, seg)
        self.assertNotIn("corta isso", novo)                      # estava dentro do corte
        self.assertIn("0:00:03.50,0:00:04.50", novo)              # "fim" (6-7 s) andou 2,5 s para trás
        saida, _, _ = self.rodar([{"id": "l", "tipo": "legenda_estilo", "ligada": False}], "sem_legenda.mp4")
        self.assertAlmostEqual(self.duracao(saida), DUR, delta=0.2)

    def test_musica_fora_do_catalogo_ou_sem_licenca_nao_e_aceita(self):
        with self.assertRaises(E.ErroEDL):
            E.validar({"versao": 1, "itens": [{"id": "m", "tipo": "musica", "faixa": "outra"}]}, DUR, faixas={"tom-01"})
        edl = E.validar({"versao": 1, "itens": [{"id": "m", "tipo": "musica", "faixa": "sem-licenca"}]}, DUR)
        with self.assertRaises(M.ErroEdicao):
            M.editar(self.placa, self.trilha, self.ass, edl, Path(self.tmp.name) / "x.mp4", DUR, musicas_dir=self.musicas)
        self.assertEqual(sorted(M.catalogo_musica(self.musicas)), ["tom-01"])


class ApiFalsa:
    def __init__(self):
        self.video, self.resultado = None, None

    def editor_video(self, jid, conteudo):
        self.video = conteudo

    def editor_arquivo(self, jid, caminho, sha, tamanho):
        self.arquivo = (Path(caminho).name, sha, tamanho)

    def editor_resultado(self, jid, ok, erro=None, tamanho=None):
        self.resultado = (ok, erro, tamanho)


class WorkerEdicaoTest(unittest.TestCase):
    """processar_edicao: placa na pasta do pacote -> vídeo editado + prévia enviada ao painel."""

    def montar_pasta(self, tmp, com_placa=True):
        pid = "11111111-1111-1111-1111-111111111111"
        saida = Path(tmp) / f"{pid}-v1" / "saida"
        saida.mkdir(parents=True)
        (saida.parent / "pacote.json").write_text(json.dumps({"visual": {"fps": 24, "resolucao": [720, 1280]}, "audio": {"lufs": -16}}))
        if com_placa:
            ff("-f", "lavfi", "-i", f"testsrc2=s=720x1280:r=24:d={DUR}", "-c:v", "mjpeg", "-q:v", "4", "-pix_fmt", "yuvj420p", str(saida / "placa.mov"))
        ff("-f", "lavfi", "-i", f"sine=f=220:d={DUR}:sample_rate=48000", "-ac", "2", "-c:a", "pcm_s16le", str(saida / "trilha.wav"))
        (saida / "legendas.ass").write_text(ASS, encoding="utf-8")
        return pid, saida

    def test_job_vira_video_e_previa(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "worker"))
        import worker as W
        with tempfile.TemporaryDirectory() as tmp:
            pid, saida = self.montar_pasta(tmp)
            api, logs = ApiFalsa(), []
            edl = {"versao": 1, "itens": [{"id": "z", "tipo": "zoom", "de": 1, "ate": 2, "intensidade": 1.3}]}
            W.processar_edicao(api, {"jobId": "j1", "packageId": pid, "hash": "ab" * 32, "duracao": DUR, "edl": edl}, tmp, logs.append)
            self.assertTrue(api.resultado[0], api.resultado)
            self.assertGreater(len(api.video), 1000)
            self.assertEqual(api.arquivo[2], (saida / ('editado-' + 'ab' * 6 + '.mp4')).stat().st_size)
            self.assertEqual(len(api.arquivo[1]), 64)
            self.assertTrue((saida / ("editado-" + "ab" * 6 + ".mp4")).is_file())

    def test_sem_placa_falha_com_mensagem_clara_e_edl_invalida_tambem(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "worker"))
        import worker as W
        with tempfile.TemporaryDirectory() as tmp:
            pid, _ = self.montar_pasta(tmp, com_placa=False)
            api = ApiFalsa()
            W.processar_edicao(api, {"jobId": "j2", "packageId": pid, "hash": "cd" * 32, "duracao": DUR, "edl": {"versao": 1, "itens": []}}, tmp, lambda m: None)
            self.assertFalse(api.resultado[0])
            self.assertIn("SEM_PLACA", api.resultado[1])
        with tempfile.TemporaryDirectory() as tmp:
            pid, _ = self.montar_pasta(tmp)
            api = ApiFalsa()
            W.processar_edicao(api, {"jobId": "j3", "packageId": pid, "hash": "ef" * 32, "duracao": DUR,
                                     "edl": {"versao": 1, "itens": [{"id": "x", "tipo": "shell"}]}}, tmp, lambda m: None)
            self.assertFalse(api.resultado[0])
            self.assertIsNone(api.video)

    def test_catalogo_publicado_so_tem_metadados(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "worker"))
        import worker as W
        cat = W.catalogo_editor()
        self.assertEqual([e["id"] for e in cat["efeitos"]], list(E.EFEITOS))
        self.assertNotIn("caminho", json.dumps(cat))


class ValidadorTest(unittest.TestCase):
    def ok(self, itens, dur=DUR):
        return E.validar({"versao": 1, "itens": itens}, dur)

    def erro(self, itens, trecho):
        with self.assertRaises(E.ErroEDL) as c:
            self.ok(itens)
        self.assertTrue(any(trecho in p for p in c.exception.problemas), c.exception.problemas)

    def test_recusas(self):
        self.erro([{"id": "a", "tipo": "shell", "x": 1}], "tipo desconhecido")
        self.erro([{"id": "a b", "tipo": "flash", "em": 1}], "id inválido")
        self.erro([{"id": "a", "tipo": "flash", "em": 1}, {"id": "a", "tipo": "flash", "em": 2}], "repetido")
        self.erro([{"id": "a", "tipo": "zoom", "de": 1, "ate": 2, "intensidade": 9}], "fora de")
        self.erro([{"id": "a", "tipo": "zoom", "de": 2, "ate": 1.1, "intensidade": 1.2}], "intervalo menor")
        self.erro([{"id": "a", "tipo": "zoom", "de": 1, "ate": 20, "intensidade": 1.2}], "fora de")
        self.erro([{"id": "a", "tipo": "zoom", "de": True, "ate": 2, "intensidade": 1.2}], "número")
        self.erro([{"id": "a", "tipo": "sfx", "efeito": "../../etc", "em": 1}], "efeito desconhecido")
        self.erro([{"id": "a", "tipo": "texto", "texto": "x" * 61, "de": 0, "ate": 2}], "texto de 1 a 60")
        self.erro([{"id": "a", "tipo": "texto", "texto": "a\nb", "de": 0, "ate": 2}], "texto de 1 a 60")
        self.erro([{"id": "a", "tipo": "corte", "de": 0, "ate": 5}], "60%")
        self.erro([{"id": "a", "tipo": "corte", "de": 1, "ate": 2}, {"id": "b", "tipo": "corte", "de": 1.5, "ate": 2.5}], "se sobrepõem")
        self.erro([{"id": "a", "tipo": "velocidade", "de": 1, "ate": 3, "fator": 5}], "fator")
        self.erro([{"id": "m1", "tipo": "musica", "faixa": "a"}, {"id": "m2", "tipo": "musica", "faixa": "b"}], "só uma música")
        self.erro([{"id": "m", "tipo": "musica", "faixa": "../x"}], "faixa inválida")
        self.erro([{"id": f"f{i}", "tipo": "flash", "em": 1} for i in range(31)], "no máximo 30")
        with self.assertRaises(E.ErroEDL):
            E.validar({"versao": 2, "itens": []}, DUR)
        with self.assertRaises(E.ErroEDL):
            E.validar([], DUR)

    def test_hash_e_ordem_estaveis(self):
        a = self.ok([{"id": "b", "tipo": "flash", "em": 2}, {"id": "a", "tipo": "flash", "em": 1}])
        b = self.ok([{"id": "a", "tipo": "flash", "em": 1.0, "dur": 0.12}, {"id": "b", "tipo": "flash", "em": 2}])
        self.assertEqual(E.hash_edl(a), E.hash_edl(b))
        self.assertNotEqual(E.hash_edl(a), E.hash_edl(self.ok([])))

    def test_mapa_de_tempo(self):
        d = self.ok([{"id": "c", "tipo": "corte", "de": 2, "ate": 3}, {"id": "v", "tipo": "velocidade", "de": 4, "ate": 6, "fator": 2}])
        s = E.segmentos(d, DUR)
        self.assertAlmostEqual(E.duracao_editada(s), 6.0)
        self.assertIsNone(E.mapear(2.5, s))
        self.assertAlmostEqual(E.mapear(5, s), 3.5)
        self.assertEqual(E.mapear_intervalo(2.2, 2.8, s), None)


if __name__ == "__main__":
    unittest.main()
