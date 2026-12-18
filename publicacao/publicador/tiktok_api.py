"""TikTok pela Content Posting API (marco 110), com o token da conta do cliente (ligada no painel).

Sem auditoria do TikTok (padrão), o vídeo vai como **rascunho para a caixa de entrada do app** (inbox): o cliente abre o
TikTok, revisa e publica; a publicação fica ASSISTED até ele colar o link no painel. Com ARARA_TIKTOK_AUDITADO=true e o
escopo video.publish, posta direto (Direct Post) com a visibilidade pedida.

Ensaio: só consulta o criador (creator_info) e confere os metadados; nada é enviado.
URL base trocável nos testes: ARARA_TIKTOK_API_URL (padrão https://open.tiktokapis.com).
"""
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from .base import Desconhecido, Falhou, PrecisaHumano, Resultado

LIMITE_CHUNK = 64 * 1024 * 1024
PRIVACIDADE = {"PUBLIC": "PUBLIC_TO_EVERYONE", "UNLISTED": "SELF_ONLY", "PRIVATE": "SELF_ONLY"}


def _base():
    return os.environ.get("ARARA_TIKTOK_API_URL", "https://open.tiktokapis.com").rstrip("/")


def _auditado():
    return os.environ.get("ARARA_TIKTOK_AUDITADO", "false").lower() == "true"


class TikTok:
    def __init__(self, token, escopos="", espera=5.0, limite_s=600):
        if not token:
            raise PrecisaHumano("TikTok não conectado: o cliente precisa ligar o TikTok em Integrações")
        self.token, self.escopos = token, set(str(escopos).replace(",", " ").split())
        self.base, self.espera, self.limite_s = _base(), espera, limite_s

    def _post(self, caminho, corpo):
        r = urllib.request.Request(self.base + caminho, data=json.dumps(corpo).encode(), method="POST",
                                   headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json; charset=UTF-8"})
        try:
            with urllib.request.urlopen(r, timeout=60) as resp:
                dados = json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                dados = json.loads(e.read() or b"{}")
            except ValueError:
                dados = {}
            codigo = (dados.get("error") or {}).get("code", "")
            if e.code == 401 or codigo in ("access_token_invalid", "scope_not_authorized"):
                raise PrecisaHumano(f"TikTok recusou o acesso ({codigo or e.code}): o cliente precisa conectar o TikTok de novo") from None
            if codigo in ("spam_risk_too_many_posts", "spam_risk_user_banned_from_posting", "rate_limit_exceeded"):
                raise Falhou(f"TikTok limitou as postagens agora ({codigo}); tente mais tarde") from None
            raise Falhou(f"TikTok respondeu HTTP {e.code} ({codigo or 'sem código'})") from None
        erro = dados.get("error") or {}
        if erro.get("code") not in (None, "", "ok"):
            raise Falhou(f"TikTok: {erro.get('code')}: {str(erro.get('message', ''))[:200]}")
        return dados.get("data") or {}

    def _upload(self, url, dados):
        n = len(dados)
        r = urllib.request.Request(url, data=dados, method="PUT",
                                   headers={"Content-Type": "video/mp4", "Content-Length": str(n), "Content-Range": f"bytes 0-{n - 1}/{n}"})
        try:
            with urllib.request.urlopen(r, timeout=600):
                pass
        except urllib.error.HTTPError as e:
            raise Falhou(f"upload para o TikTok recusado (HTTP {e.code})") from None

    def _status(self, publish_id, alvo):
        fim = time.monotonic() + self.limite_s
        while time.monotonic() < fim:
            d = self._post("/v2/post/publish/status/fetch/", {"publish_id": publish_id})
            st = d.get("status")
            if st in alvo:
                return d
            if st == "FAILED":
                raise Falhou(f"TikTok não processou o vídeo: {d.get('fail_reason') or 'sem motivo'}")
            time.sleep(self.espera)
        raise Desconhecido("TikTok não confirmou o processamento a tempo; confira no app antes de repetir")

    def publicar(self, envio):
        texto = envio.texto.strip()
        if len(texto) > 2200:
            raise Falhou("legenda longa demais para o TikTok (até 2200 caracteres)")
        dados = Path(envio.video).read_bytes()
        if len(dados) > LIMITE_CHUNK:
            raise Falhou("vídeo maior que 64 MB: o TikTok exige envio em partes, ainda não suportado")
        direto = _auditado() and "video.publish" in self.escopos
        criador = self._post("/v2/post/publish/creator_info/query/", {}) if direto or envio.ensaio else {}
        if envio.ensaio:
            nome = criador.get("creator_nickname") or criador.get("creator_username") or "conta conectada"
            modo = "postagem direta" if direto else "rascunho na caixa de entrada do app"
            return Resultado("ensaiado", None, None, f"TikTok: {nome}; modo {modo}; nada enviado (ensaio)")
        fonte = {"source": "FILE_UPLOAD", "video_size": len(dados), "chunk_size": len(dados), "total_chunk_count": 1}
        if direto:
            privacidade = PRIVACIDADE[envio.visibilidade]
            opcoes = criador.get("privacy_level_options") or []
            if opcoes and privacidade not in opcoes:
                raise Falhou(f"a conta não permite a visibilidade {privacidade} (opções: {', '.join(opcoes)})")
            ini = self._post("/v2/post/publish/video/init/", {"post_info": {"title": texto, "privacy_level": privacidade,
                                                                            "disable_duet": False, "disable_comment": False, "disable_stitch": False},
                                                             "source_info": fonte})
        else:
            ini = self._post("/v2/post/publish/inbox/video/init/", {"source_info": fonte})
        pid, url = ini.get("publish_id"), ini.get("upload_url")
        if not pid or not url:
            raise Falhou("TikTok não devolveu publish_id/upload_url")
        envio.marcar(f"tiktok:{pid}")
        self._upload(url, dados)
        envio.marcar(f"tiktok:{pid}:enviado")
        if not direto:
            self._status(pid, {"SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"})
            return Resultado("assistido", pid, None,
                             "O vídeo chegou como rascunho na caixa de entrada do app do TikTok. Abra o TikTok, revise, cole a legenda abaixo e publique; "
                             "depois cole o link do post no painel.\n\nLegenda:\n" + texto)
        d = self._status(pid, {"PUBLISH_COMPLETE"})
        ids = d.get("publicaly_available_post_id") or d.get("publicly_available_post_id") or []
        if not ids:   # privado (SELF_ONLY) não tem id público
            return Resultado("publicado", pid, "https://www.tiktok.com/", "publicado como privado (só você vê) no TikTok")
        return Resultado("publicado", str(ids[0]), f"https://www.tiktok.com/@/video/{ids[0]}", None)


def publicar(envio, token, escopos=""):
    if envio.destino != "TIKTOK":
        raise Falhou(f"destino {envio.destino} não é do TikTok")
    return TikTok(token, escopos).publicar(envio)
