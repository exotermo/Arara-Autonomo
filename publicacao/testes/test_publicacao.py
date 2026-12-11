"""Testes do kit e do publicador. Rodar na raiz:  publicacao/.venv/bin/python -m unittest discover -s publicacao/testes -t .

O navegador usa Playwright de verdade contra páginas falsas locais; a Meta é um servidor Graph falso.
"""
import base64
import json
import os
import stat
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

from publicacao.kit import textos, thumbs
from publicacao.publicador import meta, navegador, publicador
from publicacao.publicador.base import Desconhecido, Envio, Falhou, PrecisaHumano, Resultado

AQUI = Path(__file__).resolve().parent
CTX = {"titulo": "Cabos em fuga", "apelido": "o Vulto", "produto": "Organizador de cabos",
       "narracao": "Ufa, que bagunça! Visite www.golpe.com já. Depois tudo certo.", "affiliateUrl": "https://s.shopee.com.br/x"}


def lumi(conteudo):
    return lambda pedido: {"choices": [{"message": {"content": json.dumps(conteudo, ensure_ascii=False)}}]}


def png(caminho, tamanho, cor=(200, 120, 40)):
    from PIL import Image
    Image.new("RGB", tamanho, cor).save(caminho)
    return Path(caminho)


class Textos(unittest.TestCase):
    def test_lumi_vira_texto_por_destino_com_divulgacao_e_link_so_onde_clica(self):
        m, origem = textos.gerar(CTX, lumi({"titulo": "Ele venceu os cabos? https://x.com", "gancho": "deu certo?!",
                                            "descricao": "O caos perdeu para um organizador. Compre em loja.com.br",
                                            "hashtags": ["#achados", "casa organizada", "publi", "achados"]}))
        self.assertEqual(origem, "lumi")
        for d in textos.DESTINOS:
            self.assertIn("afiliado", m[d]["texto"].lower())
            self.assertNotIn("x.com", m[d]["texto"] + m[d]["titulo"])
            self.assertNotIn("loja.com.br", m[d]["texto"])
        self.assertIn("https://s.shopee.com.br/x", m["YOUTUBE_SHORTS"]["texto"])
        self.assertIn("https://s.shopee.com.br/x", m["FACEBOOK_REELS"]["texto"])
        self.assertNotIn("shopee", m["TIKTOK"]["texto"])
        self.assertIn("link do produto na bio", m["TIKTOK"]["texto"].lower())
        self.assertTrue(m["YOUTUBE_SHORTS"]["titulo"].endswith("#shorts"))
        self.assertIn("#achados #casaorganizada", m["KWAI"]["texto"])
        self.assertEqual(m["_geracao"]["gancho"], "DEU CERTO?!")

    def test_lumi_ruim_duas_vezes_cai_no_modelo_fixo(self):
        log = []
        m, origem = textos.gerar(CTX, lumi({"titulo": "x"}), log.append)
        self.assertEqual(origem, "modelo")
        self.assertEqual(len(log), 2)
        self.assertNotIn("golpe", json.dumps(m))
        self.assertEqual(textos.gerar(CTX, None)[1], "modelo")

    def test_gancho_comprido_vira_padrao_em_vez_de_cortado(self):
        m, _ = textos.gerar(CTX, lumi({"titulo": "Ele venceu os cabos?", "gancho": "organizador de cabos que salva tudo",
                                       "descricao": "O caos perdeu para um organizador.", "hashtags": []}))
        self.assertEqual(m["_geracao"]["gancho"], "DEU CERTO?!")

    def test_sem_link_aprovado_ninguem_promete_link(self):
        m, _ = textos.gerar(dict(CTX, affiliateUrl=None), None)
        self.assertFalse(any("🛒" in m[d]["texto"] for d in textos.DESTINOS))

    def test_limites(self):
        m, _ = textos.gerar(dict(CTX, narracao="a" * 5000), lumi({"titulo": "T" * 300, "gancho": "G" * 99,
                                                                  "descricao": "palavra " * 200, "hashtags": ["h"] * 50}))
        self.assertLessEqual(len(m["YOUTUBE"]["titulo"]), 100)
        self.assertTrue(all(len(m[d]["texto"]) <= 2200 for d in ("TIKTOK", "KWAI", "IG_REELS")))


class Thumbs(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.quadros = [png(self.tmp / f"{i:04d}.png", (1080, 1920), (40 * i, 90, 160)) for i in range(1, 4)]
        os.environ.pop("ARARA_CODEX_CMD", None)

    def codex_falso(self, corpo):
        script = self.tmp / "codex_falso.py"
        script.write_text("import sys,os\nfrom PIL import Image\nargs=sys.argv[1:]\npasta=args[args.index('-C')+1]\n"
                          "assert args[-2] == '--' and 'INSTRUCOES.md' in args[-1], args\n" + corpo)
        os.environ["ARARA_CODEX_CMD"] = f"{sys.executable} {script}"

    def tearDown(self):
        os.environ.pop("ARARA_CODEX_CMD", None)

    def test_codex_entrega_e_codigo_confere(self):
        self.codex_falso("Image.new('RGB',(1080,1920)).save(os.path.join(pasta,'thumb_vertical.png'))\n"
                         "Image.new('RGB',(1280,720)).save(os.path.join(pasta,'thumb_horizontal.png'))\n")
        imgs, origem = thumbs.gerar(self.tmp / "kit", self.quadros, "DEU CERTO", "t")
        self.assertEqual(origem, "codex")
        self.assertEqual(set(imgs), {"thumb_vertical.png", "thumb_horizontal.png"})

    def test_codex_errado_duas_vezes_usa_fallback(self):
        self.codex_falso("Image.new('RGB',(500,500)).save(os.path.join(pasta,'thumb_vertical.png'))\n")
        log = []
        imgs, origem = thumbs.gerar(self.tmp / "kit", self.quadros, "DEU CERTO?! DE NOVO", "t", log=log.append)
        self.assertEqual(origem, "pillow")
        self.assertEqual(len(log), 2)
        self.assertTrue((self.tmp / "kit-logs" / "codex-2.log").exists())  # log sobrevive à nova tentativa
        from PIL import Image
        import io
        self.assertEqual(Image.open(io.BytesIO(imgs["thumb_horizontal.png"])).size, (1280, 720))

    def test_codex_que_altera_quadro_e_recusado(self):
        self.codex_falso("Image.new('RGB',(1080,1920)).save(os.path.join(pasta,'thumb_vertical.png'))\n"
                         "Image.new('RGB',(1280,720)).save(os.path.join(pasta,'thumb_horizontal.png'))\n"
                         "Image.new('RGB',(1080,1920),(0,0,0)).save(os.path.join(pasta,'quadros','0001.png'))\n")
        _, origem = thumbs.gerar(self.tmp / "kit", self.quadros, "OI", "t", log=lambda m: None)
        self.assertEqual(origem, "pillow")


# ---------------------------------------------------------------- navegador (Playwright real)
class _Paginas(SimpleHTTPRequestHandler):
    registros = []

    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(AQUI / "paginas"), **k)

    def do_POST(self):
        _Paginas.registros.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *a):
        pass


@unittest.skipUnless(navegador.__name__ and _Paginas, "")
class Navegador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from playwright.sync_api import sync_playwright  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("Playwright não instalado (use publicacao/.venv)")
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), _Paginas)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.srv.server_port}"
        cls.tmp = Path(tempfile.mkdtemp())
        navegador.PERFIS = cls.tmp / "perfis"
        cls.video = cls.tmp / "video.mp4"
        cls.video.write_bytes(b"\x00\x00\x00\x18ftypmp42")
        cls.thumb = png(cls.tmp / "thumb.png", (1280, 720))

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        _Paginas.registros.clear()
        self.marcas = []

    def roteiro(self, query=""):
        texto = (AQUI / "paginas/roteiro_falso.json").read_text().replace("{BASE}", self.base).replace("{QUERY}", query)
        return json.loads(texto)

    def envio(self, ensaio=False, vis="PRIVATE"):
        pasta = self.tmp / f"envio-{len(os.listdir(self.tmp))}"
        pasta.mkdir()
        return Envio("p1", "YOUTUBE_SHORTS", ensaio, vis, "Cabos em fuga #shorts", "Texto com acento ç ã. Link de afiliado.",
                     self.video, self.thumb, self.thumb, pasta, marcar=self.marcas.append)

    def test_publica_preenche_tudo_e_le_a_url(self):
        e = self.envio(vis="UNLISTED")
        r = navegador.publicar(e, headless=True, rot=self.roteiro())
        self.assertEqual((r.status, r.url, r.remote_id), ("publicado", "https://videos.exemplo/v/abc123XYZ", "abc123XYZ"))
        self.assertEqual(_Paginas.registros, [{"titulo": "Cabos em fuga #shorts", "texto": "Texto com acento ç ã. Link de afiliado.", "vis": "UNLISTED"}])
        self.assertEqual(self.marcas, ["falsa:clicando-publicar"])
        self.assertTrue(any(p.name.endswith("pronto-para-publicar.png") for p in e.pasta.iterdir()))

    def test_ensaio_nao_clica_em_publicar(self):
        r = navegador.publicar(self.envio(ensaio=True), headless=True, rot=self.roteiro())
        self.assertEqual(r.status, "ensaiado")
        self.assertEqual(_Paginas.registros, [])
        self.assertEqual(self.marcas, [])

    def test_login_vira_precisa_humano_sem_enviar(self):
        with self.assertRaises(PrecisaHumano):
            navegador.publicar(self.envio(), headless=True, rot=self.roteiro("?login=1"))
        self.assertEqual(_Paginas.registros, [])

    def test_queda_depois_do_clique_e_desconhecido(self):
        with self.assertRaises(Desconhecido):
            navegador.publicar(self.envio(), headless=True, rot=self.roteiro("?quebra=1"))
        self.assertEqual(len(_Paginas.registros), 1)

    def test_visibilidade_inexistente_falha_antes_de_enviar(self):
        rot = self.roteiro()
        rot["passos"][7]["seletores"].pop("PUBLIC")
        with self.assertRaises(Falhou):
            navegador.publicar(self.envio(vis="PUBLIC"), headless=True, rot=rot)
        self.assertEqual(_Paginas.registros, [])

    def test_roteiros_reais_sao_validos(self):
        acoes = {"ir", "enviar", "preencher", "clicar", "visibilidade", "esperar", "publicar", "confirmar", "url"}
        for plataforma in ("youtube", "tiktok", "kwai"):
            rot = navegador.roteiro(plataforma)
            self.assertTrue({s["acao"] for s in rot["passos"]} <= acoes, plataforma)
            self.assertEqual([s["acao"] for s in rot["passos"]].count("publicar"), 1, plataforma)
            self.assertIn("url", [s["acao"] for s in rot["passos"]], plataforma)


# ---------------------------------------------------------------- Meta (Graph falso)
class _Graph(BaseHTTPRequestHandler):
    estado = {}

    def _json(self, codigo, corpo):
        dados = json.dumps(corpo).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def do_GET(self):
        e = _Graph.estado
        e["chamadas"].append(("GET", self.path))
        if "status_code" in self.path:
            e["polls"] += 1
            return self._json(200, {"status_code": "FINISHED" if e["polls"] >= 2 else "IN_PROGRESS"})
        if "fields=status" in self.path:
            return self._json(200, {"status": {"video_status": "ready"}})
        if "permalink" in self.path:
            return self._json(200, {"permalink": "https://www.instagram.com/reel/XYZ/"})
        self._json(404, {})

    def do_POST(self):
        e = _Graph.estado
        corpo = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        e["chamadas"].append(("POST", self.path))
        e["auth"].add(self.headers.get("Authorization"))
        if e.get("token_ruim"):
            return self._json(400, {"error": {"message": "Invalid OAuth access token", "code": 190}})
        if self.path.endswith("/media"):
            return self._json(200, {"id": "C1"})
        if "/ig-api-upload/" in self.path or "/video-upload/" in self.path:
            e["enviado"] = len(corpo)
            return self._json(200, {"success": True})
        if self.path.endswith("/media_publish"):
            if e.get("publish_quebra"):
                return self._json(500, {"error": {"message": "erro", "code": 2}})
            return self._json(200, {"id": "M1"})
        if self.path.endswith("/video_reels"):
            fase = dict(x.split("=") for x in corpo.decode().split("&")).get("upload_phase")
            return self._json(200, {"video_id": "V1"} if fase == "start" else {"success": True})
        self._json(404, {})

    def log_message(self, *a):
        pass


class Meta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), _Graph)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        b = f"http://127.0.0.1:{cls.srv.server_port}"
        cls.cfg = {"META_PAGE_ID": "P1", "META_PAGE_TOKEN": "t" * 40, "META_IG_USER_ID": "IG1",
                   "META_GRAPH_URL": b + "/v23.0", "META_RUPLOAD_URL": b}
        cls.tmp = Path(tempfile.mkdtemp())
        cls.video = cls.tmp / "v.mp4"
        cls.video.write_bytes(b"x" * 1000)

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        _Graph.estado = {"chamadas": [], "auth": set(), "polls": 0}
        self.marcas = []

    def envio(self, destino="IG_REELS", ensaio=False, vis="PUBLIC"):
        return Envio("p", destino, ensaio, vis, "", "legenda. afiliado", self.video, None, None, self.tmp, self.marcas.append)

    def m(self):
        return meta.Meta(self.cfg, espera=0.01, limite_s=5)

    def test_reels_resumavel_publica_e_le_permalink(self):
        r = meta.publicar(self.envio(), self.m())
        self.assertEqual((r.status, r.remote_id, r.url), ("publicado", "M1", "https://www.instagram.com/reel/XYZ/"))
        self.assertEqual(_Graph.estado["enviado"], 1000)
        self.assertEqual(self.marcas[0], "ig-container:C1")
        self.assertEqual(_Graph.estado["auth"], {"OAuth " + "t" * 40})

    def test_ensaio_processa_mas_nao_publica(self):
        r = meta.publicar(self.envio(ensaio=True, vis="PRIVATE"), self.m())
        self.assertEqual(r.status, "ensaiado")
        self.assertFalse(any(p.endswith("/media_publish") for _, p in _Graph.estado["chamadas"]))

    def test_instagram_privado_real_e_recusado_antes_de_enviar(self):
        with self.assertRaises(Falhou):
            meta.publicar(self.envio(vis="PRIVATE"), self.m())
        self.assertEqual(_Graph.estado["chamadas"], [])

    def test_publish_sem_resposta_e_desconhecido(self):
        _Graph.estado["publish_quebra"] = True
        with self.assertRaises(Desconhecido):
            meta.publicar(self.envio(), self.m())

    def test_token_invalido_pede_humano(self):
        _Graph.estado["token_ruim"] = True
        with self.assertRaises(PrecisaHumano):
            meta.publicar(self.envio(), self.m())

    def test_facebook_reel_privado_vira_rascunho(self):
        r = meta.publicar(self.envio("FACEBOOK_REELS", vis="PRIVATE"), self.m())
        self.assertEqual((r.status, r.url, r.nota), ("publicado", "https://www.facebook.com/reel/V1", "rascunho na Página"))

    def test_config_com_permissao_aberta_e_recusada(self):
        f = self.tmp / "meta.env"
        f.write_text("META_PAGE_TOKEN=x\n")
        f.chmod(0o644)
        with self.assertRaises(Falhou):
            meta.carregar_config(f)
        f.chmod(stat.S_IRUSR | stat.S_IWUSR)
        self.assertEqual(meta.carregar_config(f)["META_PAGE_TOKEN"], "x")


# ---------------------------------------------------------------- laço do publicador
class ApiFalsa:
    def __init__(self, video):
        self.video, self.chamadas, self.resultados = video, [], []

    def req(self, metodo, caminho, corpo=None, bruto=False, tempo=60):
        self.chamadas.append((metodo, caminho, corpo))
        if caminho.endswith("/claim"):
            import hashlib
            return {"leaseId": "L1", "destination": "TIKTOK", "mode": "LIVE", "visibility": "PRIVATE", "packageId": "K1",
                    "metadata": {"titulo": "t", "texto": "x afiliado"},
                    "video": {"path": str(self.video), "sha256": hashlib.sha256(self.video.read_bytes()).hexdigest()}}
        if "/thumb/" in caminho:
            return b"\x89PNG..."
        if caminho.endswith("/result"):
            self.resultados.append(corpo)
            return {"state": corpo["status"].upper()}
        if "state=APPROVED" in caminho:
            return {"items": [{"id": "P1"}, {"id": "P2"}]}
        return {}


class Laco(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.video = self.tmp / "v.mp4"
        self.video.write_bytes(b"video")
        self.args = SimpleNamespace(trabalho=str(self.tmp), worker_id="w", lease=600, headless=True)

    def rodar(self, adaptador):
        api = ApiFalsa(self.video)
        publicador.ciclo(api, self.args, adaptador, log=lambda m: None)
        return api

    def test_um_envio_por_ciclo_e_resultado_confirmado(self):
        api = self.rodar(lambda e, a, l: Resultado("publicado", "9", "https://www.tiktok.com/@a/video/9"))
        self.assertEqual(len([c for c in api.chamadas if c[1].endswith("/claim")]), 1)
        self.assertEqual(api.resultados[0]["status"], "publicado")
        self.assertEqual(api.resultados[0]["url"], "https://www.tiktok.com/@a/video/9")

    def test_excecoes_viram_estados(self):
        for exc, status in ((PrecisaHumano("login"), "precisa_humano"), (Desconhecido("x"), "desconhecido"),
                            (Falhou("y"), "falhou"), (KeyError("z"), "desconhecido")):
            def ad(e, a, l, exc=exc):
                raise exc
            self.assertEqual(self.rodar(ad).resultados[0]["status"], status, exc)

    def test_video_trocado_nao_publica(self):
        api = ApiFalsa(self.video)
        orig = api.req

        def req(m, c, corpo=None, bruto=False, tempo=60):
            r = orig(m, c, corpo, bruto, tempo)
            if c.endswith("/claim"):
                r["video"]["sha256"] = "0" * 64
            return r
        api.req = req
        chamado = []
        publicador.ciclo(api, self.args, lambda e, a, l: chamado.append(1), log=lambda m: None)
        self.assertEqual(chamado, [])
        self.assertIn("VIDEO_DIFERENTE", api.resultados[0]["error"])


if __name__ == "__main__":
    unittest.main()
