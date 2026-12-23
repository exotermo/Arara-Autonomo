"""YouTube (Shorts e normal) pela YouTube Data API v3, com upload resumável e OAuth de app instalado.

O login pelo navegador automatizado é recusado pelo Google ("Esse navegador ou app pode não ser seguro"),
e não contornamos essa detecção. A pessoa autoriza uma vez, no navegador normal dela:

  python3 -m publicacao.publicador.publicador autorizar youtube

Arquivos em ~/.config/arara/publicacao/ (0600, nunca impressos):
  youtube-client.json  credencial OAuth "App para computador" baixada do Google Cloud
  youtube-token.json   refresh token gravado pelo comando acima
  youtube.env          opcional: YOUTUBE_AUDITADO=true depois da auditoria; URLs trocáveis nos testes

Projeto sem auditoria do Google só sobe vídeo privado: LIVE com visibilidade diferente de PRIVATE falha antes
de enviar. Ensaio confere o canal e os metadados, sem enviar nada.
"""
import base64
import hashlib
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from .base import Desconhecido, Falhou, PrecisaHumano, Resultado

PASTA = Path("~/.config/arara/publicacao").expanduser()
ESCOPOS = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
COTA = {"quotaExceeded", "uploadLimitExceeded", "rateLimitExceeded", "userRateLimitExceeded"}
PADRAO = {"YOUTUBE_OAUTH_URL": "https://accounts.google.com/o/oauth2/v2/auth",
          "YOUTUBE_TOKEN_URL": "https://oauth2.googleapis.com/token",
          "YOUTUBE_API_URL": "https://www.googleapis.com/youtube/v3",
          "YOUTUBE_UPLOAD_URL": "https://www.googleapis.com/upload/youtube/v3",
          "YOUTUBE_AUDITADO": "false"}


def _ler_privado(caminho):
    if caminho.stat().st_mode & 0o077:
        raise Falhou(f"{caminho} precisa de permissão 0600")
    return caminho.read_text()


def _gravar_privado(caminho, texto):
    caminho.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(caminho, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(texto)
    os.chmod(caminho, 0o600)


def carregar_config(pasta=PASTA):
    cfg = dict(PADRAO)
    env = pasta / "youtube.env"
    if env.exists():
        for ln in _ler_privado(env).splitlines():
            if "=" in ln and not ln.lstrip().startswith("#"):
                k, v = ln.split("=", 1)
                cfg[k.strip()] = v.strip()
    for k in PADRAO:
        if os.environ.get(k):
            cfg[k] = os.environ[k]
    cliente = pasta / "youtube-client.json"
    if cliente.exists():
        c = json.loads(_ler_privado(cliente))
        c = c.get("installed") or c.get("web") or c
        cfg["client_id"], cfg["client_secret"] = c.get("client_id"), c.get("client_secret")
    token = pasta / "youtube-token.json"
    if token.exists():
        cfg["refresh_token"] = json.loads(_ler_privado(token)).get("refresh_token")
    cfg["_pasta"] = pasta
    return cfg


class _SemRedirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # 308 é "upload incompleto", não redirecionamento
        return None


_ABRIR = urllib.request.build_opener(_SemRedirecionar)


def _http(metodo, url, dados=None, cab=None, tempo=300):
    """Devolve (código, cabeçalhos, corpo) para qualquer resposta HTTP; queda de conexão levanta OSError."""
    req = urllib.request.Request(url, data=dados, headers=dict(cab or {}), method=metodo)
    try:
        with _ABRIR.open(req, timeout=tempo) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        with e:
            return e.code, e.headers, e.read()


def _json(corpo):
    try:
        return json.loads(corpo or b"{}")
    except ValueError:
        return {}


def _erro(codigo, corpo, onde):
    e = _json(corpo).get("error", {})
    if isinstance(e, str):  # endpoint de token: {"error": "invalid_grant"}
        motivos, msg = {e}, e
    else:
        motivos = {x.get("reason") for x in e.get("errors", [])}
        msg = f"{(e.get('message') or '')[:300]} ({', '.join(sorted(filter(None, motivos)))})"
    texto = f"{onde}: HTTP {codigo}: {msg}"
    if motivos & COTA:
        return Falhou("cota diária da API do YouTube esgotada; repita amanhã. " + texto)
    if "invalid_grant" in motivos or codigo in (401, 403):
        return PrecisaHumano("YouTube recusou o acesso; autorize de novo (publicador autorizar youtube). " + texto)
    return Falhou(texto)


class YouTube:
    def __init__(self, cfg=None, espera=5.0, limite_s=600, retomadas=3, acesso=None):
        self.cfg = cfg if cfg is not None else carregar_config()
        if not acesso and (not self.cfg.get("client_id") or not self.cfg.get("refresh_token")):
            raise PrecisaHumano("YouTube não autorizado: salve youtube-client.json e rode 'publicador autorizar youtube'")
        self.api = self.cfg["YOUTUBE_API_URL"].rstrip("/")
        self.up = self.cfg["YOUTUBE_UPLOAD_URL"].rstrip("/")
        self.auditado = str(self.cfg.get("YOUTUBE_AUDITADO", "false")).lower() == "true"
        self.espera, self.limite_s, self.retomadas = espera, limite_s, retomadas
        self._token = acesso   # token curto da conta do cliente (ligada no painel); sem ele, renova com o refresh do operador

    def _acesso(self):
        if self._token:
            return self._token
        campos = {"grant_type": "refresh_token", "refresh_token": self.cfg["refresh_token"],
                  "client_id": self.cfg["client_id"], "client_secret": self.cfg.get("client_secret") or ""}
        c, _, corpo = _http("POST", self.cfg["YOUTUBE_TOKEN_URL"], urllib.parse.urlencode(campos).encode(),
                            {"Content-Type": "application/x-www-form-urlencoded"}, 60)
        if c != 200:
            raise _erro(c, corpo, "renovar token")
        self._token = _json(corpo)["access_token"]
        return self._token

    def _cab(self, extra=None):
        return {"Authorization": "Bearer " + self._acesso(), **(extra or {})}

    def _get(self, caminho, onde):
        c, _, corpo = _http("GET", self.api + caminho, cab=self._cab(), tempo=60)
        if c != 200:
            raise _erro(c, corpo, onde)
        return _json(corpo)

    # ---------- upload resumável ----------
    def _enviar_bytes(self, sessao, dados):
        total, inicio, quedas = len(dados), 0, 0
        while True:
            try:
                c, h, corpo = _http("PUT", sessao, dados[inicio:], {
                    "Content-Type": "video/mp4",
                    **({"Content-Range": f"bytes {inicio}-{total - 1}/{total}"} if inicio else {})})
                if c in (200, 201):
                    return _json(corpo)
                if c not in (308, 500, 502, 503, 504):
                    raise Desconhecido(f"upload interrompido: {_erro(c, corpo, 'enviar vídeo')}")
            except OSError as e:
                c = f"conexão: {type(e).__name__}"
            quedas += 1
            if quedas > self.retomadas:
                raise Desconhecido(f"upload sem confirmação após {self.retomadas} retomadas ({c})")
            time.sleep(self.espera * quedas)
            try:
                c, h, corpo = _http("PUT", sessao, b"", {"Content-Range": f"bytes */{total}"}, 60)
            except OSError:
                continue
            if c in (200, 201):
                return _json(corpo)
            if c == 308:
                faixa = h.get("Range")
                inicio = int(faixa.rsplit("-", 1)[1]) + 1 if faixa else 0
            elif c == 404:
                raise Desconhecido("sessão de upload expirou sem confirmação")

    def _thumb(self, vid, thumb):
        fim = time.time() + self.limite_s
        while True:
            itens = self._get(f"/videos?part=processingDetails&id={vid}", "consultar processamento").get("items", [])
            st = (itens[0].get("processingDetails", {}).get("processingStatus") if itens else None)
            if st == "succeeded":
                break
            if st in ("failed", "terminated"):
                raise Falhou(f"processamento do vídeo: {st}")
            if time.time() > fim:
                raise Falhou("processamento do vídeo não terminou no prazo")
            time.sleep(self.espera)
        dados = Path(thumb).read_bytes()
        tipo = "image/jpeg" if dados[:3] == b"\xff\xd8\xff" else "image/png"
        c, _, corpo = _http("POST", f"{self.up}/thumbnails/set?videoId={vid}", dados,
                            self._cab({"Content-Type": tipo}), 120)
        if c == 403:  # thumb personalizada exige canal verificado (youtube.com/verify); reautorizar não resolve
            raise Falhou("o YouTube não permite thumb personalizada neste canal; verifique o canal por telefone "
                         "em youtube.com/verify. " + str(_erro(c, corpo, "aplicar thumb")).split(". ", 1)[-1])
        if c != 200:
            raise _erro(c, corpo, "aplicar thumb")

    def publicar(self, envio):
        titulo, texto = envio.titulo.strip(), envio.texto
        if not titulo or len(titulo) > 100 or "<" in titulo or ">" in titulo:
            raise Falhou("título inválido para o YouTube (1 a 100 caracteres, sem < >)")
        if len(texto) > 5000 or "<" in texto or ">" in texto:
            raise Falhou("descrição inválida para o YouTube (até 5000 caracteres, sem < >)")
        if not envio.ensaio and envio.visibilidade != "PRIVATE" and not self.auditado:
            raise Falhou("projeto da API sem auditoria do Google só publica privado; use PRIVATE "
                         "ou marque YOUTUBE_AUDITADO=true depois da auditoria")
        try:
            canais = self._get("/channels?part=snippet&mine=true", "conferir canal").get("items", [])
        except PrecisaHumano as e:
            if "insufficientPermissions" not in str(e) or not self._token:
                raise
            canais = None   # a conta do cliente tem só youtube.upload (permissão mínima): não dá para ler o canal, mas dá para enviar
        if canais is not None and not canais:
            raise PrecisaHumano("a conta autorizada não tem canal do YouTube")
        if envio.ensaio:
            if canais is None:
                return Resultado("ensaiado", None, None, "canal não conferido (a conta tem só permissão de envio); metadados válidos; nada enviado (ensaio)")
            return Resultado("ensaiado", canais[0]["id"], None,
                             f"canal: {canais[0]['snippet']['title']}; metadados válidos; nada enviado (ensaio)")
        dados = Path(envio.video).read_bytes()
        corpo = {"snippet": {"title": titulo, "description": texto, "categoryId": "22",
                             "defaultLanguage": "pt-BR", "defaultAudioLanguage": "pt-BR"},
                 "status": {"privacyStatus": envio.visibilidade.lower(), "selfDeclaredMadeForKids": False}}
        c, h, resp = _http("POST", f"{self.up}/videos?uploadType=resumable&part=snippet%2Cstatus",
                           json.dumps(corpo).encode(),
                           self._cab({"Content-Type": "application/json; charset=UTF-8",
                                      "X-Upload-Content-Length": str(len(dados)),
                                      "X-Upload-Content-Type": "video/mp4"}), 60)
        if c != 200 or not h.get("Location"):
            raise _erro(c, resp, "abrir sessão de upload") if c != 200 else Falhou("sessão de upload sem Location")
        envio.marcar("yt-sessao")
        video = self._enviar_bytes(h["Location"], dados)
        vid = video.get("id")
        if not vid:
            raise Desconhecido(f"upload terminou sem id: {json.dumps(video)[:300]}")
        envio.marcar(f"yt:{vid}")
        url = (f"https://youtube.com/shorts/{vid}" if envio.destino == "YOUTUBE_SHORTS"
               else f"https://www.youtube.com/watch?v={vid}")
        notas = []
        st = video.get("status", {})
        if st.get("uploadStatus") in ("rejected", "failed"):
            notas.append(f"YouTube marcou o upload como {st['uploadStatus']}: {st.get('rejectionReason') or st.get('failureReason')}")
        elif st.get("privacyStatus") and st["privacyStatus"] != envio.visibilidade.lower():
            notas.append(f"visibilidade no YouTube: {st['privacyStatus']}")
        if envio.thumb_horizontal:
            try:
                self._thumb(vid, envio.thumb_horizontal)
            except (Falhou, PrecisaHumano, OSError) as e:
                notas.append(f"thumb não aplicada: {str(e)[:300]}")
        return Resultado("publicado", vid, url, "; ".join(notas) or None)


def aplicar_thumb(video_id, thumb, yt=None):
    """Reaplica a thumb num vídeo já publicado (ex.: depois de verificar o canal)."""
    (yt or YouTube(espera=2.0, limite_s=60))._thumb(video_id, thumb)
    return 0


def publicar(envio, yt=None):
    if envio.destino not in ("YOUTUBE_SHORTS", "YOUTUBE"):
        raise Falhou(f"destino {envio.destino} não é do YouTube")
    if yt is None:
        tk = envio.credencial("google")
        if tk:
            cfg = carregar_config()
            cfg["YOUTUBE_AUDITADO"] = os.environ.get("YOUTUBE_AUDITADO", cfg.get("YOUTUBE_AUDITADO", "false"))
            yt = YouTube(cfg=cfg, acesso=tk["accessToken"])
    return (yt or YouTube()).publicar(envio)


# ---------- autorização (uma vez, no navegador normal da pessoa) ----------
def autorizar(pasta=PASTA, abrir=webbrowser.open, prazo_s=600, log=print):
    cfg = carregar_config(pasta)
    if not cfg.get("client_id"):
        raise SystemExit(f"falta {pasta / 'youtube-client.json'} (credencial 'App para computador', permissão 0600)")
    verificador = secrets.token_urlsafe(64)
    desafio = base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).rstrip(b"=").decode()
    estado = secrets.token_urlsafe(24)
    recebido = {}

    class Retorno(BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [None])[0] != estado:
                self.send_response(400)
                self.end_headers()
                return
            recebido.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("<h2>Arara: pode fechar esta aba.</h2>".encode())
            pronto.set()

        def log_message(self, *a):
            pass

    pronto = threading.Event()
    srv = HTTPServer(("127.0.0.1", 0), Retorno)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    retorno = f"http://127.0.0.1:{srv.server_port}"
    url = cfg["YOUTUBE_OAUTH_URL"] + "?" + urllib.parse.urlencode({
        "client_id": cfg["client_id"], "redirect_uri": retorno, "response_type": "code", "scope": ESCOPOS,
        "access_type": "offline", "prompt": "consent", "code_challenge": desafio,
        "code_challenge_method": "S256", "state": estado})
    log("Abra no seu navegador normal, entre na conta do canal e aceite:\n" + url)
    try:
        abrir(url)
    except Exception:
        pass
    try:
        if not pronto.wait(prazo_s):
            raise SystemExit("autorização não concluída no prazo")
    finally:
        srv.shutdown()
        srv.server_close()
    if "code" not in recebido:
        raise SystemExit(f"autorização recusada: {recebido.get('error', 'sem código')}")
    campos = {"grant_type": "authorization_code", "code": recebido["code"], "redirect_uri": retorno,
              "client_id": cfg["client_id"], "client_secret": cfg.get("client_secret") or "",
              "code_verifier": verificador}
    c, _, corpo = _http("POST", cfg["YOUTUBE_TOKEN_URL"], urllib.parse.urlencode(campos).encode(),
                        {"Content-Type": "application/x-www-form-urlencoded"}, 60)
    token = _json(corpo).get("refresh_token") if c == 200 else None
    if not token:
        raise SystemExit(f"o Google não devolveu refresh token (HTTP {c})")
    _gravar_privado(pasta / "youtube-token.json", json.dumps({"refresh_token": token}))
    log(f"YouTube autorizado; token salvo em {pasta / 'youtube-token.json'} (0600)")
    return 0
