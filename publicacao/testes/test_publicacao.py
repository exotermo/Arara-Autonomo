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
from publicacao.publicador import meta, navegador, publicador, youtube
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


class Correcao(unittest.TestCase):
    CTX = {"titulo": "Cabos", "apelido": "o Vulto", "produto": "organizador", "narracao": "caos total", "affiliateUrl": None}

    def test_pedido_leva_o_texto_atual_e_o_pedido_do_dono_como_dados(self):
        p = textos.pedido_correcao(self.CTX, "texto velho", "mais curto")
        corpo = json.loads(p["messages"][1]["content"])
        self.assertEqual((corpo["texto_atual"], corpo["pedido_do_dono"]), ("texto velho", "mais curto"))
        self.assertIn("pedido_do_dono", p["messages"][0]["content"])

    def test_sem_lumi_nao_inventa_texto(self):
        with self.assertRaises(RuntimeError):
            textos.corrigir(self.CTX, "TIKTOK", "x", "mais curto", None)

    def test_texto_corrigido_so_do_destino_com_divulgacao(self):
        lumi = lambda pedido: {"choices": [{"message": {"content": json.dumps(  # noqa: E731
            {"titulo": "Cabos vencidos rápido", "gancho": "SOCORRO", "descricao": "Versão curtinha e engraçada.", "hashtags": ["casa"]})}}]}
        novo = textos.corrigir(self.CTX, "TIKTOK", "x", "mais curto", lumi)
        self.assertIn("Versão curtinha", novo["texto"])
        self.assertIn("afiliado", novo["texto"].lower())

    def test_lumi_que_falha_duas_vezes_vira_erro_para_o_dono(self):
        def ruim(pedido):
            raise RuntimeError("fora do ar")
        with self.assertRaises(RuntimeError):
            textos.corrigir(self.CTX, "TIKTOK", "x", "mais curto", ruim, log=lambda m: None)


class Thumbs2(unittest.TestCase):
    def test_pedido_vira_correcao_txt_e_sem_codex_nao_cai_no_fallback(self):
        tmp = Path(tempfile.mkdtemp())
        q = tmp / "q.png"
        from PIL import Image
        Image.new("RGB", (1080, 1920), (1, 2, 3)).save(q)
        thumbs.preparar(tmp / "kit", [q], "G", "t", pedido="texto maior")
        self.assertEqual((tmp / "kit" / "correcao.txt").read_text(), "texto maior")
        with self.assertRaises(thumbs.ThumbInvalida):
            thumbs.gerar(tmp / "kit", [q], "G", "t", codex=False, pedido="texto maior")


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
        return Envio("p1", "TIKTOK", ensaio, vis, "Cabos em fuga #shorts", "Texto com acento ç ã. Link de afiliado.",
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
        for plataforma in ("tiktok", "kwai"):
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
        if self.path.endswith("/me?fields=id,name"):
            return self._json(200, {"id": "P9", "name": "Página Teste"})
        if "instagram_business_account" in self.path:
            return self._json(200, {"name": "Página Teste", "instagram_business_account": {"id": "IG9", "username": "arara"}})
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

    def test_conta_do_cliente_pelo_login_do_instagram_publica_sem_pagina(self):
        base = {"META_RUPLOAD_URL": self.cfg["META_RUPLOAD_URL"], "INSTAGRAM_GRAPH_URL": self.cfg["META_GRAPH_URL"]}
        envio = self.envio()
        envio.credencial = lambda slug: {"accessToken": "ig" * 20, "ig_id": "1784"} if slug == "instagram" else None
        cfg = meta.config_instagram(envio.credencial("instagram"), base)
        self.assertEqual((cfg["META_IG_USER_ID"], cfg["META_IG_LOGIN"], "META_PAGE_ID" in cfg), ("1784", "1", False))
        r = meta.publicar(envio, meta.Meta(cfg, espera=0.01, limite_s=5))
        self.assertEqual((r.status, r.remote_id), ("publicado", "M1"))
        self.assertEqual(_Graph.estado["auth"], {"Bearer " + "ig" * 20, "OAuth " + "ig" * 20})   # Bearer no Graph, OAuth no rupload
        with self.assertRaises(PrecisaHumano):
            meta.config_instagram({"accessToken": "x"}, base)

    def test_conexao_meta_sem_pagina_publica_no_instagram_pelo_id_da_conta(self):
        envio = self.envio()
        envio.credencial = lambda slug: {"accessToken": "sys" * 15, "ig_id": "1784"} if slug == "meta" else None
        base = {"META_GRAPH_URL": self.cfg["META_GRAPH_URL"], "META_RUPLOAD_URL": self.cfg["META_RUPLOAD_URL"]}
        cfg = meta.config_instagram_direto(envio.credencial("meta"), base)
        self.assertEqual((cfg["META_IG_USER_ID"], "META_PAGE_ID" in cfg), ("1784", False))
        r = meta.publicar(envio, meta.Meta(cfg, espera=0.01, limite_s=5))
        self.assertEqual((r.status, r.remote_id), ("publicado", "M1"))
        self.assertEqual(_Graph.estado["auth"], {"OAuth " + "sys" * 15})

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

    def test_conferir_grava_ids_que_faltam_sem_mostrar_token(self):
        f = self.tmp / "meta-conferir.env"
        f.write_text("".join(f"{k}={self.cfg[k]}\n" for k in ("META_PAGE_TOKEN", "META_GRAPH_URL", "META_RUPLOAD_URL")))
        f.chmod(0o600)
        saida = []
        meta.conferir(f, saida.append)
        cfg = meta.carregar_config(f)
        self.assertEqual((cfg["META_PAGE_ID"], cfg["META_IG_USER_ID"]), ("P9", "IG9"))
        self.assertIn("@arara", "\n".join(saida))
        self.assertNotIn(self.cfg["META_PAGE_TOKEN"], "\n".join(saida))
        self.assertEqual(stat.S_IMODE(f.stat().st_mode), 0o600)

    def test_config_com_permissao_aberta_e_recusada(self):
        f = self.tmp / "meta.env"
        f.write_text("META_PAGE_TOKEN=x\n")
        f.chmod(0o644)
        with self.assertRaises(Falhou):
            meta.carregar_config(f)
        f.chmod(stat.S_IRUSR | stat.S_IWUSR)
        self.assertEqual(meta.carregar_config(f)["META_PAGE_TOKEN"], "x")


# ---------------------------------------------------------------- YouTube (Google falso)
class _Google(BaseHTTPRequestHandler):
    estado = {}

    def _json(self, codigo, corpo, cab=None):
        dados = json.dumps(corpo).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(dados)))
        for k, v in (cab or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(dados)

    def _corpo(self):
        return self.rfile.read(int(self.headers.get("Content-Length") or 0))

    def _cair(self):
        self.close_connection = True  # fecha sem resposta: o cliente vê a conexão cair

    def do_GET(self):
        e = _Google.estado
        e["chamadas"].append(("GET", self.path))
        if self.headers.get("Authorization") != "Bearer at":
            return self._json(401, {"error": {"code": 401, "errors": [{"reason": "authError"}]}})
        if e.get("modo") == "so_upload" and self.path.startswith("/api/"):   # conta do cliente com só youtube.upload
            return self._json(403, {"error": {"code": 403, "message": "Request had insufficient authentication scopes.",
                                              "errors": [{"reason": "insufficientPermissions"}]}})
        if self.path.startswith("/api/channels"):
            return self._json(200, {"items": [{"id": "UC1", "snippet": {"title": "Arara Teste"}}]})
        if self.path.startswith("/api/videos"):
            e["polls"] += 1
            return self._json(200, {"items": [{"processingDetails": {
                "processingStatus": "succeeded" if e["polls"] >= 2 else "processing"}}]})
        self._json(404, {})

    def do_POST(self):
        e = _Google.estado
        corpo = self._corpo()
        e["chamadas"].append(("POST", self.path))
        if self.path == "/token":
            f = dict(x.split("=", 1) for x in corpo.decode().split("&"))
            if f["grant_type"] == "refresh_token":
                if f["refresh_token"] == "ruim":
                    return self._json(400, {"error": "invalid_grant"})
                return self._json(200, {"access_token": "at"})
            e["troca"] = f
            return self._json(200, {"access_token": "at", "refresh_token": "rt-novo"})
        if self.path.startswith("/upload/videos"):
            e["inicio"] = (json.loads(corpo), self.headers.get("X-Upload-Content-Length"))
            return self._json(200, {}, {"Location": f"http://127.0.0.1:{self.server.server_port}/sessao"})
        if self.path.startswith("/upload/thumbnails/set"):
            if e.get("thumb_ruim"):
                return self._json(403, {"error": {"code": 403, "message": "canal não verificado",
                                                  "errors": [{"reason": "forbidden"}]}})
            e["thumb"] = (self.path, self.headers.get("Content-Type"), len(corpo))
            return self._json(200, {})
        self._json(404, {})

    def do_PUT(self):
        e = _Google.estado
        corpo = self._corpo()
        faixa = self.headers.get("Content-Range")
        e["chamadas"].append(("PUT", faixa))
        total = 1000
        if faixa == f"bytes */{total}":  # consulta de status
            if e["modo"] == "morta":
                return self._cair()
            return self._json(308, {}, {"Range": f"bytes=0-{len(e['recebido']) - 1}"} if e["recebido"] else {})
        if e["modo"] == "morta" or (e["modo"] == "queda" and not e["recebido"]):
            e["recebido"] += corpo[:400] if e["modo"] == "queda" else b""
            return self._cair()
        e["recebido"] += corpo
        e["marcas_no_put"] = list(e["marcas"])
        return self._json(201, {"id": "VID1", "status": {"uploadStatus": "uploaded", "privacyStatus": "private"}})

    def log_message(self, *a):
        pass


class YouTube(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), _Google)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        b = f"http://127.0.0.1:{cls.srv.server_port}"
        cls.cfg = {**youtube.PADRAO, "YOUTUBE_OAUTH_URL": b + "/auth", "YOUTUBE_TOKEN_URL": b + "/token",
                   "YOUTUBE_API_URL": b + "/api", "YOUTUBE_UPLOAD_URL": b + "/upload",
                   "client_id": "cid", "client_secret": "cs", "refresh_token": "rt"}
        cls.tmp = Path(tempfile.mkdtemp())
        cls.video = cls.tmp / "v.mp4"
        cls.video.write_bytes(bytes(range(256)) * 3 + b"z" * 232)  # 1000 bytes
        cls.thumb = cls.tmp / "t.png"
        png(cls.thumb, (1280, 720))

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        self.marcas = []
        _Google.estado = {"chamadas": [], "polls": 0, "modo": "ok", "recebido": b"", "marcas": self.marcas}

    def envio(self, ensaio=False, vis="PRIVATE", destino="YOUTUBE_SHORTS"):
        return Envio("p", destino, ensaio, vis, "Cabos em fuga #shorts", "Descrição. Link de afiliado.",
                     self.video, self.thumb, self.thumb, self.tmp, self.marcas.append)

    def yt(self, **cfg):
        return youtube.YouTube({**self.cfg, **cfg}, espera=0.01, limite_s=5)

    def metodos(self):
        return [m for m, _ in _Google.estado["chamadas"]]

    def test_ensaio_confere_canal_e_nao_envia(self):
        r = youtube.publicar(self.envio(ensaio=True), self.yt())
        self.assertEqual((r.status, r.remote_id), ("ensaiado", "UC1"))
        self.assertIn("Arara Teste", r.nota)
        self.assertNotIn("PUT", self.metodos())
        self.assertFalse(any(p.startswith("/upload") for _, p in _Google.estado["chamadas"]))

    def test_conta_do_cliente_so_com_upload_publica_sem_ler_o_canal(self):
        _Google.estado["modo"] = "so_upload"
        yt = youtube.YouTube({**self.cfg, "refresh_token": None}, espera=0.01, limite_s=5, acesso="at")
        r = youtube.publicar(self.envio(), yt)
        self.assertEqual((r.status, r.remote_id), ("publicado", "VID1"))
        self.assertIn("thumb não aplicada", r.nota)   # sem leitura não dá para esperar o processamento
        e = youtube.publicar(self.envio(ensaio=True), youtube.YouTube({**self.cfg, "refresh_token": None}, acesso="at"))
        self.assertEqual(e.status, "ensaiado")
        self.assertIn("canal não conferido", e.nota)

    def test_privado_marca_antes_dos_bytes_e_aplica_thumb(self):
        r = youtube.publicar(self.envio(), self.yt())
        e = _Google.estado
        self.assertEqual((r.status, r.remote_id, r.url, r.nota), ("publicado", "VID1", "https://youtube.com/shorts/VID1", None))
        self.assertEqual(e["recebido"], self.video.read_bytes())
        self.assertEqual(e["marcas_no_put"], ["yt-sessao"])
        self.assertEqual(self.marcas, ["yt-sessao", "yt:VID1"])
        meta_, tamanho = e["inicio"]
        self.assertEqual((meta_["status"]["privacyStatus"], meta_["snippet"]["title"], tamanho), ("private", "Cabos em fuga #shorts", "1000"))
        self.assertEqual(e["thumb"][:2], ("/upload/thumbnails/set?videoId=VID1", "image/png"))

    def test_youtube_normal_usa_watch(self):
        r = youtube.publicar(self.envio(destino="YOUTUBE"), self.yt())
        self.assertEqual(r.url, "https://www.youtube.com/watch?v=VID1")

    def test_publico_sem_auditoria_falha_antes_de_qualquer_chamada(self):
        with self.assertRaises(Falhou):
            youtube.publicar(self.envio(vis="PUBLIC"), self.yt())
        self.assertEqual(_Google.estado["chamadas"], [])

    def test_publico_com_auditoria_passa(self):
        self.assertEqual(youtube.publicar(self.envio(vis="PUBLIC"), self.yt(YOUTUBE_AUDITADO="true")).status, "publicado")

    def test_queda_no_upload_retoma_do_byte_certo(self):
        _Google.estado["modo"] = "queda"
        r = youtube.publicar(self.envio(), self.yt())
        self.assertEqual(r.status, "publicado")
        self.assertEqual(_Google.estado["recebido"], self.video.read_bytes())
        self.assertIn(("PUT", "bytes 400-999/1000"), _Google.estado["chamadas"])

    def test_queda_sem_retomada_e_desconhecido(self):
        _Google.estado["modo"] = "morta"
        with self.assertRaises(Desconhecido):
            youtube.publicar(self.envio(), self.yt())
        self.assertEqual(self.marcas, ["yt-sessao"])

    def test_refresh_recusado_pede_humano(self):
        with self.assertRaises(PrecisaHumano):
            youtube.publicar(self.envio(), self.yt(refresh_token="ruim"))

    def test_thumb_recusada_ainda_e_publicado_com_nota(self):
        _Google.estado["thumb_ruim"] = True
        r = youtube.publicar(self.envio(), self.yt())
        self.assertEqual(r.status, "publicado")
        self.assertIn("thumb não aplicada", r.nota)
        self.assertIn("youtube.com/verify", r.nota)
        self.assertNotIn("autorize de novo", r.nota)

    def test_sem_autorizacao_pede_humano(self):
        with self.assertRaises(PrecisaHumano):
            youtube.YouTube({**self.cfg, "refresh_token": None})

    def test_autorizar_pelo_loopback_grava_token_0600(self):
        pasta = Path(tempfile.mkdtemp()) / "cfg"
        pasta.mkdir()
        cliente = pasta / "youtube-client.json"
        cliente.write_text(json.dumps({"installed": {"client_id": "cid", "client_secret": "cs"}}))
        cliente.chmod(0o600)
        env = pasta / "youtube.env"
        env.write_text("".join(f"{k}={self.cfg[k]}\n" for k in ("YOUTUBE_OAUTH_URL", "YOUTUBE_TOKEN_URL")))
        env.chmod(0o600)

        def navegador_falso(url):
            import urllib.parse
            import urllib.request
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
            self.assertEqual((q["code_challenge_method"], q["access_type"]), ("S256", "offline"))
            threading.Thread(target=lambda: urllib.request.urlopen(
                f"{q['redirect_uri']}/?code=codigo-ok&state={q['state']}").read(), daemon=True).start()

        youtube.autorizar(pasta, abrir=navegador_falso, prazo_s=10, log=lambda m: None)
        token = pasta / "youtube-token.json"
        self.assertEqual(stat.S_IMODE(token.stat().st_mode), 0o600)
        self.assertEqual(json.loads(token.read_text())["refresh_token"], "rt-novo")
        troca = _Google.estado["troca"]
        self.assertEqual((troca["grant_type"], troca["code"]), ("authorization_code", "codigo-ok"))
        self.assertTrue(troca["code_verifier"])

    def test_cliente_com_permissao_aberta_e_recusado(self):
        pasta = Path(tempfile.mkdtemp())
        c = pasta / "youtube-client.json"
        c.write_text("{}")
        c.chmod(0o644)
        with self.assertRaises(Falhou):
            youtube.carregar_config(pasta)


# ---------------------------------------------------------------- laço do publicador
class ApiFalsa:
    def __init__(self, video):
        self.video, self.chamadas, self.resultados = video, [], []

    def req(self, metodo, caminho, corpo=None, bruto=False, tempo=60):
        self.chamadas.append((metodo, caminho, corpo))
        if caminho.endswith("/claim"):
            import hashlib
            return {"id": "P1", "leaseId": "L1", "destination": "TIKTOK", "mode": "LIVE", "visibility": "PRIVATE", "packageId": "K1",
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

    def test_video_exportado_no_editor_e_baixado_pela_api(self):
        import hashlib
        editado = b"video com musica"

        class ApiEditado(ApiFalsa):
            def req(self, metodo, caminho, corpo=None, bruto=False, tempo=60):
                if caminho.endswith("/claim"):
                    r = super().req(metodo, caminho, corpo, bruto, tempo)
                    r["video"] = {"arquivoId": "F1", "sha256": hashlib.sha256(editado).hexdigest(), "editado": True}
                    return r
                if "/dashboard/files/F1/download" in caminho:
                    self.chamadas.append((metodo, caminho, corpo))
                    return editado
                return super().req(metodo, caminho, corpo, bruto, tempo)
        api = ApiEditado(self.video)
        vistos = []

        def ad(e, a, l):
            vistos.append(e.video.read_bytes())
            return Resultado("publicado", "9", "https://www.tiktok.com/@a/video/9")
        publicador.ciclo(api, self.args, ad, log=lambda m: None)
        self.assertEqual(vistos, [editado])
        self.assertEqual(api.resultados[0]["status"], "publicado")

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


# ---------------------------------------------------------------- marco 110: token do cliente, TikTok pela API, Kwai assistido
from publicacao.publicador import tiktok_api  # noqa: E402


class _TikTok(BaseHTTPRequestHandler):
    estado = {}

    def log_message(self, *a):
        pass

    def _json(self, codigo, corpo):
        b = json.dumps(corpo).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        e = _TikTok.estado
        e["chamadas"].append(self.path)
        if self.headers.get("Authorization") != "Bearer tt-acc":
            return self._json(401, {"error": {"code": "access_token_invalid"}})
        porta = self.server.server_port
        if self.path == "/v2/post/publish/creator_info/query/":
            return self._json(200, {"data": {"creator_nickname": "Loja TT", "privacy_level_options": ["SELF_ONLY", "PUBLIC_TO_EVERYONE"]},
                                    "error": {"code": "ok"}})
        if self.path in ("/v2/post/publish/inbox/video/init/", "/v2/post/publish/video/init/"):
            e["init"] = corpo
            return self._json(200, {"data": {"publish_id": "pub1", "upload_url": f"http://127.0.0.1:{porta}/up"}, "error": {"code": "ok"}})
        if self.path == "/v2/post/publish/status/fetch/":
            st = e["final"] if e["polls"] > 0 else "PROCESSING_UPLOAD"
            e["polls"] += 1
            return self._json(200, {"data": {"status": st, "publicaly_available_post_id": [7311] if st == "PUBLISH_COMPLETE" else []},
                                    "error": {"code": "ok"}})
        self._json(404, {})

    def do_PUT(self):
        e = _TikTok.estado
        e["recebido"] = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        e["range"] = self.headers.get("Content-Range")
        self.send_response(201)
        self.send_header("Content-Length", "0")
        self.end_headers()


class TikTokApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), _TikTok)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.tmp = Path(tempfile.mkdtemp())
        cls.video = cls.tmp / "v.mp4"
        cls.video.write_bytes(b"x" * 1000)

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        _TikTok.estado = {"chamadas": [], "polls": 0, "final": "SEND_TO_USER_INBOX"}
        self.marcas = []
        os.environ["ARARA_TIKTOK_API_URL"] = f"http://127.0.0.1:{self.srv.server_port}"
        os.environ.pop("ARARA_TIKTOK_AUDITADO", None)

    def tearDown(self):
        os.environ.pop("ARARA_TIKTOK_API_URL", None)
        os.environ.pop("ARARA_TIKTOK_AUDITADO", None)

    def envio(self, ensaio=False, vis="PUBLIC"):
        return Envio("p", "TIKTOK", ensaio, vis, "", "Legenda #fyp", self.video, None, None, self.tmp, self.marcas.append)

    def publicar(self, envio, escopos="video.upload video.publish"):
        t = tiktok_api.TikTok("tt-acc", escopos, espera=0.01, limite_s=5)
        return t.publicar(envio)

    def test_sem_auditoria_vai_como_rascunho_e_fica_assistido(self):
        r = self.publicar(self.envio())
        self.assertEqual((r.status, r.remote_id), ("assistido", "pub1"))
        self.assertIn("/v2/post/publish/inbox/video/init/", _TikTok.estado["chamadas"])
        self.assertNotIn("/v2/post/publish/video/init/", _TikTok.estado["chamadas"])
        self.assertEqual(_TikTok.estado["recebido"], b"x" * 1000)
        self.assertEqual(_TikTok.estado["range"], "bytes 0-999/1000")
        self.assertEqual(self.marcas, ["tiktok:pub1", "tiktok:pub1:enviado"])
        self.assertIn("Legenda #fyp", r.nota)

    def test_auditado_posta_direto_com_visibilidade(self):
        os.environ["ARARA_TIKTOK_AUDITADO"] = "true"
        _TikTok.estado["final"] = "PUBLISH_COMPLETE"
        r = self.publicar(self.envio())
        self.assertEqual((r.status, r.remote_id), ("publicado", "7311"))
        self.assertEqual(_TikTok.estado["init"]["post_info"]["privacy_level"], "PUBLIC_TO_EVERYONE")
        self.assertEqual(_TikTok.estado["init"]["post_info"]["title"], "Legenda #fyp")

    def test_auditado_sem_escopo_de_publicar_ainda_e_rascunho(self):
        os.environ["ARARA_TIKTOK_AUDITADO"] = "true"
        self.assertEqual(self.publicar(self.envio(), escopos="video.upload").status, "assistido")

    def test_ensaio_so_consulta_o_criador(self):
        r = self.publicar(self.envio(ensaio=True))
        self.assertEqual(r.status, "ensaiado")
        self.assertIn("Loja TT", r.nota)
        self.assertEqual(_TikTok.estado["chamadas"], ["/v2/post/publish/creator_info/query/"])

    def test_token_recusado_pede_humano_antes_de_enviar(self):
        with self.assertRaises(PrecisaHumano):
            tiktok_api.TikTok("outro", "video.upload", espera=0.01).publicar(self.envio())
        self.assertNotIn("recebido", _TikTok.estado)

    def test_falha_no_processamento_e_falhou(self):
        _TikTok.estado["final"] = "FAILED"
        with self.assertRaises(Falhou):
            self.publicar(self.envio())


class ApiComDono(ApiFalsa):
    """Claim com dono; a rota de token devolve o que o teste mandar (dict, 404 ou 409)."""
    def __init__(self, video, destino, token):
        super().__init__(video)
        self.destino, self.token = destino, token

    def req(self, metodo, caminho, corpo=None, bruto=False, tempo=60):
        if "/api/v1/integracoes/" in caminho:
            self.chamadas.append((metodo, caminho, corpo))
            if isinstance(self.token, int):
                from publicacao.comum import ErroApi
                raise ErroApi(self.token)
            return self.token
        r = super().req(metodo, caminho, corpo, bruto, tempo)
        if caminho.endswith("/claim"):
            r["destination"], r["ownerId"] = self.destino, "dono-1"
        return r


class LacoComDono(Laco):
    def rodar_com(self, destino, token, adaptador=None):
        api = ApiComDono(self.video, destino, token)
        publicador.ciclo(api, self.args, adaptador or publicador.adaptador_padrao, log=lambda m: None)
        return api

    def test_kwai_e_assistido_com_a_legenda(self):
        api = self.rodar_com("KWAI", 404)
        self.assertEqual(api.resultados[0]["status"], "assistido")
        self.assertIn("x afiliado", api.resultados[0]["error"])

    def test_token_do_dono_vai_para_o_adaptador(self):
        visto = {}

        def ad(e, a, l):
            visto["tk"] = e.credencial("tiktok")
            return Resultado("assistido", "pub1", None, "rascunho")
        api = self.rodar_com("TIKTOK", {"accessToken": "tt-acc", "escopos": "video.upload"}, ad)
        self.assertEqual(visto["tk"]["accessToken"], "tt-acc")
        self.assertIn(("GET", "/api/v1/integracoes/dono-1/tiktok/token", None), api.chamadas)

    def test_dono_que_revogou_pede_humano_sem_enviar(self):
        api = self.rodar_com("YOUTUBE_SHORTS", 409)
        self.assertEqual(api.resultados[0]["status"], "precisa_humano")
        self.assertIn("conectar de novo", api.resultados[0]["error"])

    def test_api_fora_ao_pedir_token_e_falhou_nao_desconhecido(self):
        api = self.rodar_com("IG_REELS", 503)
        self.assertEqual(api.resultados[0]["status"], "falhou")
