"""Instagram (Reels, Stories) e Facebook (Reels da Página) pela API Graph da Meta, com upload resumável.

Configuração em ~/.config/arara/publicacao/meta.env (0600), nunca impressa:
  META_PAGE_ID, META_PAGE_TOKEN (token de Página de longa duração), META_IG_USER_ID,
  META_GRAPH_URL (padrão https://graph.facebook.com/v23.0), META_RUPLOAD_URL (padrão https://rupload.facebook.com)

Ensaio: cria o container e envia o vídeo, espera o processamento e para antes de publicar.
Instagram não tem vídeo privado: PRIVATE/UNLISTED só funcionam em ensaio. No Facebook, PRIVATE/UNLISTED
viram rascunho (DRAFT) na Página.
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .base import Desconhecido, Falhou, PrecisaHumano, Resultado

CONFIG = Path("~/.config/arara/publicacao/meta.env").expanduser()


def carregar_config(caminho=CONFIG):
    cfg = {}
    if caminho.exists():
        if caminho.stat().st_mode & 0o077:
            raise Falhou(f"{caminho} precisa de permissão 0600")
        for ln in caminho.read_text().splitlines():
            if "=" in ln and not ln.lstrip().startswith("#"):
                k, v = ln.split("=", 1)
                cfg[k.strip()] = v.strip()
    for k in ("META_PAGE_ID", "META_PAGE_TOKEN", "META_IG_USER_ID", "META_GRAPH_URL", "META_RUPLOAD_URL", "INSTAGRAM_GRAPH_URL"):
        if os.environ.get(k):
            cfg[k] = os.environ[k]
    cfg.setdefault("META_GRAPH_URL", "https://graph.facebook.com/v23.0")
    cfg.setdefault("META_RUPLOAD_URL", "https://rupload.facebook.com")
    return cfg


class Meta:
    def __init__(self, cfg=None, espera=5.0, limite_s=900):
        self.cfg = cfg if cfg is not None else carregar_config()
        if not self.cfg.get("META_PAGE_TOKEN"):
            raise PrecisaHumano("token da Meta não configurado (~/.config/arara/publicacao/meta.env)")
        self.graph = self.cfg["META_GRAPH_URL"].rstrip("/")
        self.versao = self.graph.rsplit("/", 1)[-1]
        self.espera, self.limite_s = espera, limite_s

    # ---------- HTTP ----------
    def _chamar(self, metodo, url, campos=None, corpo=None, cab=None):
        cab = dict(cab or {})
        # token do login do Instagram: Bearer na graph.instagram.com e OAuth no rupload (assim a Meta documenta cada um)
        esquema = "Bearer" if self.cfg.get("META_IG_LOGIN") and not any(x in url for x in ("rupload.", "/ig-api-upload/", "/video-upload/")) else "OAuth"
        cab["Authorization"] = esquema + " " + self.cfg["META_PAGE_TOKEN"]
        dados = corpo
        if campos is not None:
            dados = urllib.parse.urlencode(campos).encode()
            cab["Content-Type"] = "application/x-www-form-urlencoded"
        req = urllib.request.Request(url, data=dados, headers=cab, method=metodo)
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                erro = json.loads(e.read()).get("error", {})
            except ValueError:
                erro = {}
            msg = f"HTTP {e.code}: {erro.get('message', '')[:300]} (code {erro.get('code')})"
            # 190 = token inválido/vencido; 10/200 = permissão: só uma pessoa resolve.
            if erro.get("code") in (190, 10, 200) or e.code in (401, 403):
                raise PrecisaHumano("Meta recusou o acesso: " + msg) from None
            raise Falhou(msg) from None

    def _upload(self, url, video):
        dados = Path(video).read_bytes()
        r = self._chamar("POST", url, corpo=dados, cab={"offset": "0", "file_size": str(len(dados)),
                                                       "Content-Type": "application/octet-stream"})
        if r.get("success") is False:
            raise Falhou(f"upload resumável recusado: {r}")

    def _esperar(self, url, campo, prontos, erros):
        fim = time.time() + self.limite_s
        while time.time() < fim:
            r = self._chamar("GET", url)
            valor = r
            for parte in campo.split("."):
                valor = valor.get(parte, {}) if isinstance(valor, dict) else {}
            if valor in prontos:
                return r
            if valor in erros:
                raise Falhou(f"processamento recusado pela Meta: {json.dumps(r)[:300]}")
            time.sleep(self.espera)
        raise Falhou("processamento da Meta não terminou no prazo")

    # ---------- Instagram ----------
    def instagram(self, envio, tipo):
        ig = self.cfg.get("META_IG_USER_ID")
        if not ig:
            raise PrecisaHumano("META_IG_USER_ID ausente: ligue o Instagram profissional à Página")
        if not envio.ensaio and envio.visibilidade != "PUBLIC":
            raise Falhou("Instagram não publica vídeo privado ou não listado; use ensaio ou visibilidade PUBLIC")
        campos = {"media_type": tipo, "upload_type": "resumable"}
        if tipo == "REELS":
            campos.update({"caption": envio.texto, "share_to_feed": "true"})
        c = self._chamar("POST", f"{self.graph}/{ig}/media", campos)
        container = c["id"]
        envio.marcar(f"ig-container:{container}")
        self._upload(f"{self.cfg['META_RUPLOAD_URL']}/ig-api-upload/{self.versao}/{container}", envio.video)
        self._esperar(f"{self.graph}/{container}?fields=status_code", "status_code", {"FINISHED"}, {"ERROR", "EXPIRED"})
        if envio.ensaio:
            return Resultado("ensaiado", container, None, "container processado; não publicado (ensaio)")
        envio.marcar(f"ig-container:{container}:publicando")
        try:
            media = self._chamar("POST", f"{self.graph}/{ig}/media_publish", {"creation_id": container})["id"]
        except (Falhou, OSError, KeyError) as e:
            raise Desconhecido(f"media_publish sem confirmação ({e})") from None
        try:
            link = self._chamar("GET", f"{self.graph}/{media}?fields=permalink").get("permalink")
        except (Falhou, PrecisaHumano):
            link = None
        return Resultado("publicado", media, link or f"https://www.instagram.com/{ig}/", None)

    # ---------- Facebook ----------
    def facebook(self, envio):
        pagina = self.cfg.get("META_PAGE_ID")
        if not pagina:
            raise PrecisaHumano("META_PAGE_ID ausente")
        ini = self._chamar("POST", f"{self.graph}/{pagina}/video_reels", {"upload_phase": "start"})
        video_id = ini["video_id"]
        envio.marcar(f"fb-video:{video_id}")
        self._upload(ini.get("upload_url") or f"{self.cfg['META_RUPLOAD_URL']}/video-upload/{self.versao}/{video_id}", envio.video)
        if envio.ensaio:
            return Resultado("ensaiado", video_id, None, "vídeo enviado e não finalizado (ensaio): não aparece na Página")
        estado = "PUBLISHED" if envio.visibilidade == "PUBLIC" else "DRAFT"
        envio.marcar(f"fb-video:{video_id}:finalizando")
        try:
            r = self._chamar("POST", f"{self.graph}/{pagina}/video_reels",
                             {"upload_phase": "finish", "video_id": video_id, "video_state": estado, "description": envio.texto})
            if not r.get("success"):
                raise Falhou(f"finish recusado: {r}")
            self._esperar(f"{self.graph}/{video_id}?fields=status", "status.video_status", {"ready", "published"}, {"error"})
        except (Falhou, OSError) as e:
            raise Desconhecido(f"Reel enviado sem confirmação ({e})") from None
        return Resultado("publicado", video_id, f"https://www.facebook.com/reel/{video_id}",
                         None if estado == "PUBLISHED" else "rascunho na Página")


def conferir(caminho=CONFIG, log=print):
    """Confere o token de Página e grava os ids que faltarem em meta.env. Nunca mostra o token."""
    cfg = carregar_config(caminho)
    m = Meta(cfg)
    eu = m._chamar("GET", f"{m.graph}/me?fields=id,name")
    pagina = cfg.get("META_PAGE_ID") or eu["id"]
    info = m._chamar("GET", f"{m.graph}/{pagina}?fields=name,instagram_business_account{{id,username}}")
    ig = info.get("instagram_business_account") or {}
    log(f"Página: {info.get('name')} ({pagina})")
    log(f"Instagram profissional: @{ig['username']} ({ig['id']})" if ig else
        "Instagram profissional: nenhum ligado a esta Página (IG_REELS/IG_STORY ficam sem destino)")
    faltando = {k: v for k, v in (("META_PAGE_ID", pagina), ("META_IG_USER_ID", ig.get("id"))) if v and not cfg.get(k)}
    if faltando:
        with open(caminho, "a") as f:
            f.write("".join(f"\n{k}={v}" for k, v in faltando.items()) + "\n")
        log("gravado em meta.env: " + ", ".join(faltando))
    return 0


def config_do_cliente(tk, base=None):
    """Token da Página do cliente pedido na hora com o token longo dele; IDs da Página e do Instagram vêm da conexão."""
    cfg = dict(base or carregar_config())
    for k in ("META_PAGE_ID", "META_PAGE_TOKEN", "META_IG_USER_ID"):
        cfg.pop(k, None)
    pagina = tk.get("pagina_id")
    if not pagina:
        raise PrecisaHumano("a conta Meta do cliente não tem Página do Facebook: crie uma e ligue o Instagram profissional a ela")
    url = f"{cfg['META_GRAPH_URL'].rstrip('/')}/{pagina}?fields=access_token"
    r = urllib.request.Request(url, headers={"Authorization": "Bearer " + tk["accessToken"]})
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            token = json.loads(resp.read()).get("access_token")
    except urllib.error.HTTPError as e:
        raise PrecisaHumano(f"a Meta recusou o acesso à Página (HTTP {e.code}): o cliente precisa conectar de novo") from None
    if not token:
        raise PrecisaHumano("a Meta não liberou o token da Página: confira se o cliente marcou a Página ao conectar")
    cfg["META_PAGE_ID"], cfg["META_PAGE_TOKEN"] = pagina, token
    if tk.get("ig_id"):
        cfg["META_IG_USER_ID"] = tk["ig_id"]
    return cfg


def config_instagram(tk, base=None):
    """Conta do cliente conectada pelo login do Instagram: o token longo e o id da conta bastam, sem Página do Facebook."""
    cfg = dict(base or carregar_config())
    for k in ("META_PAGE_ID", "META_PAGE_TOKEN", "META_IG_USER_ID"):
        cfg.pop(k, None)
    if not tk.get("accessToken") or not tk.get("ig_id"):
        raise PrecisaHumano("a conta do Instagram do cliente não tem token ou id: ela precisa conectar de novo")
    cfg["META_GRAPH_URL"] = cfg.get("INSTAGRAM_GRAPH_URL") or "https://graph.instagram.com/v23.0"
    cfg["META_PAGE_TOKEN"], cfg["META_IG_USER_ID"], cfg["META_IG_LOGIN"] = tk["accessToken"], tk["ig_id"], "1"
    return cfg


def config_instagram_direto(tk, base=None):
    """Login unificado sem Página: o token da conta (ex.: usuário do sistema) acessa o Instagram direto pelo id da conta."""
    cfg = dict(base or carregar_config())
    for k in ("META_PAGE_ID", "META_PAGE_TOKEN", "META_IG_USER_ID"):
        cfg.pop(k, None)
    cfg["META_PAGE_TOKEN"], cfg["META_IG_USER_ID"] = tk["accessToken"], tk["ig_id"]
    return cfg


def publicar(envio, meta=None):
    if meta is None and envio.destino in ("IG_REELS", "IG_STORY"):
        tk = envio.credencial("meta")
        if tk and tk.get("ig_id") and not tk.get("pagina_id"):   # conexão Meta sem Página: o Instagram vai direto pelo token
            meta = Meta(cfg=config_instagram_direto(tk))
    if meta is None and envio.destino in ("IG_REELS", "IG_STORY"):
        tk = envio.credencial("instagram")   # login do Instagram tem preferência: não depende de Página do Facebook
        if tk:
            meta = Meta(cfg=config_instagram(tk))
    if meta is None:
        tk = envio.credencial("meta")
        if tk:
            meta = Meta(cfg=config_do_cliente(tk))
    meta = meta or Meta()
    if envio.destino == "IG_REELS":
        return meta.instagram(envio, "REELS")
    if envio.destino == "IG_STORY":
        return meta.instagram(envio, "STORIES")
    if envio.destino == "FACEBOOK_REELS":
        return meta.facebook(envio)
    raise Falhou(f"destino {envio.destino} não é da Meta")
