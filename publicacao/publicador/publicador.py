"""Publicador (marco 047): reserva publicações aprovadas (ou ensaios), publica e confirma na API.

  python3 -m publicacao.publicador.publicador --uma-vez            (na raiz do repositório)
  python3 -m publicacao.publicador.publicador autorizar youtube    (OAuth no navegador normal da pessoa, uma vez)
  python3 -m publicacao.publicador.publicador login tiktok|kwai    (a pessoa entra na conta; nunca o código)

Um envio por vez (flock). A API grava PUBLISHING antes de qualquer ação remota; se este processo morrer no
meio, o lease vence e a publicação vira UNKNOWN, com aviso no WhatsApp. Nada é repetido sozinho.
Screenshots e registros ficam em ~/arara-producao/publicacao/<id>/ e nunca são enviados.
"""
import argparse
import fcntl
import hashlib
import json
import socket
import sys
import time
from pathlib import Path

from ..comum import Api, ErroApi
import os

from . import meta, navegador, tiktok_api, youtube
from .base import Desconhecido, Envio, Falhou, PrecisaHumano, Resultado

META = {"IG_REELS", "IG_STORY", "FACEBOOK_REELS"}
YOUTUBE_API = {"YOUTUBE_SHORTS", "YOUTUBE"}  # o Google recusa login em navegador automatizado
NAVEGADOR = {"TIKTOK", "KWAI"}


def kwai_assistido(envio):
    """O Kwai não tem API: o cliente posta no app e cola o link no painel (a legenda vai no aviso)."""
    if envio.ensaio:
        return Resultado("ensaiado", None, None, "Kwai é assistido: no envio real o cliente recebe a legenda e confirma o link")
    return Resultado("assistido", None, None, "Legenda:\n" + envio.texto.strip())


def adaptador_padrao(envio, args, log):
    if envio.destino in META:
        return meta.publicar(envio)
    if envio.destino in YOUTUBE_API:
        return youtube.publicar(envio)
    if envio.destino == "TIKTOK":
        tk = envio.credencial("tiktok")
        if tk:
            return tiktok_api.publicar(envio, tk["accessToken"], tk.get("escopos", ""))
    if envio.destino == "KWAI" and os.environ.get("ARARA_KWAI_NAVEGADOR", "false").lower() != "true":
        return kwai_assistido(envio)
    if envio.destino in NAVEGADOR:
        return navegador.publicar(envio, headless=args.headless, log=log)
    raise Falhou(f"destino sem adaptador: {envio.destino}")


def processar(api, item, args, adaptador=adaptador_padrao, log=print):
    pid = item["id"]
    dados = api.req("POST", f"/api/v1/publications/{pid}/claim",
                    {"workerId": args.worker_id, "leaseSeconds": args.lease})
    lease = dados["leaseId"]
    pasta = Path(args.trabalho).expanduser() / "publicacao" / f"{pid}-{dados['destination'].lower()}"
    pasta.mkdir(parents=True, exist_ok=True)

    def marcar(ref=None):
        api.req("POST", f"/api/v1/publications/{pid}/progress", {"leaseId": lease, "attemptRef": ref})

    def resultado(status, remote_id=None, url=None, erro=None):
        r = api.req("POST", f"/api/v1/publications/{pid}/result",
                    {"leaseId": lease, "status": status, "remoteId": remote_id, "url": url,
                     "error": (erro or "")[:2000] or None})
        log(f"{pid} {dados['destination']}: {status} → {r['state']}" + (f" ({url})" if url else ""))
        (pasta / "resultado.json").write_text(json.dumps({"status": status, "url": url, "erro": erro,
                                                          "em": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, ensure_ascii=False))
        return r

    try:
        if dados["video"].get("arquivoId"):   # vídeo exportado no editor: vem pela API (fica no volume do Arara)
            video = pasta / "video-editado.mp4"
            video.write_bytes(api.req("GET", f"/api/v1/dashboard/files/{dados['video']['arquivoId']}/download", bruto=True, tempo=600))
        else:
            video = Path(dados["video"]["path"])
        if not video.is_file() or hashlib.sha256(video.read_bytes()).hexdigest() != dados["video"]["sha256"]:
            return resultado("falhou", erro="VIDEO_DIFERENTE: o arquivo não é o que foi exportado/aprovado")
        thumbs = {}
        for tipo in ("vertical", "horizontal"):
            f = pasta / f"thumb_{tipo}.png"
            f.write_bytes(api.req("GET", f"/api/v1/publication-kits/{dados['packageId']}/thumb/{tipo}?publicationId={dados['id']}", bruto=True))
            thumbs[tipo] = f
        m = dados["metadata"]
        dono = dados.get("ownerId")

        def credencial(slug):
            """Token curto da conta do dono. 404 = não ligou (cai na conta do operador, se houver); 409 = revogou."""
            if not dono:
                return None
            try:
                return api.req("GET", f"/api/v1/integracoes/{dono}/{slug}/token")
            except ErroApi as e:
                if e.status == 404:
                    return None
                if e.status == 409:
                    raise PrecisaHumano(f"o cliente revogou o acesso de {slug}: ele precisa conectar de novo em Integrações") from None
                raise Falhou(f"API não entregou o token de {slug} (HTTP {e.status}); nada foi enviado") from None

        envio = Envio(id=pid, destino=dados["destination"], ensaio=dados["mode"] == "DRY_RUN",
                      visibilidade=dados["visibility"], titulo=m.get("titulo", ""), texto=m["texto"], video=video,
                      thumb_vertical=thumbs["vertical"], thumb_horizontal=thumbs["horizontal"], pasta=pasta, marcar=marcar,
                      credencial=credencial)
    except ErroApi:
        raise
    except Exception as e:
        return resultado("falhou", erro=f"PREPARO: {e}")
    try:
        r = adaptador(envio, args, log)
    except PrecisaHumano as e:
        return resultado("precisa_humano", erro=str(e))
    except Desconhecido as e:
        return resultado("desconhecido", erro=str(e))
    except Falhou as e:
        return resultado("falhou", erro=str(e))
    except Exception as e:  # erro inesperado: só é "falhou" se o adaptador não chegou ao envio final
        return resultado("desconhecido", erro=f"ERRO_INESPERADO: {type(e).__name__}: {str(e)[:300]}")
    nota = r.nota or (f"screenshots em {pasta}" if r.status == "ensaiado" else None)
    return resultado(r.status, r.remote_id, r.url, nota)


def ciclo(api, args, adaptador=adaptador_padrao, log=print):
    itens = api.req("GET", "/api/v1/publications?state=APPROVED&limit=10")["items"]
    for item in itens[:1]:  # um envio por ciclo: plataformas não gostam de rajadas
        try:
            processar(api, item, args, adaptador, log)
        except ErroApi as e:
            log(f"{item['id']}: API recusou ({e.status}); outro publicador pode ter reservado")
    return len(itens)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("comando", nargs="*", help="vazio para publicar; 'autorizar youtube', 'thumb youtube <id> <png>', 'conferir meta' ou 'login tiktok|kwai'")
    ap.add_argument("--uma-vez", action="store_true")
    ap.add_argument("--intervalo", type=int, default=120)
    ap.add_argument("--trabalho", default="~/arara-producao")
    ap.add_argument("--headless", action="store_true", help="navegador sem janela (padrão: com janela)")
    ap.add_argument("--lease", type=int, default=1800)
    ap.add_argument("--worker-id", default=f"publicador@{socket.gethostname()}")
    args = ap.parse_args()
    if args.comando[:1] == ["autorizar"]:
        if args.comando[1:] != ["youtube"]:
            ap.error("use: autorizar youtube")
        return youtube.autorizar()
    if args.comando[:2] == ["thumb", "youtube"]:
        if len(args.comando) != 4:
            ap.error("use: thumb youtube <id do vídeo> <arquivo png/jpg>")
        return youtube.aplicar_thumb(args.comando[2], Path(args.comando[3]).expanduser())
    if args.comando[:1] == ["conferir"]:
        if args.comando[1:] != ["meta"]:
            ap.error("use: conferir meta")
        return meta.conferir()
    if args.comando[:1] == ["login"]:
        if len(args.comando) != 2 or args.comando[1] not in ("tiktok", "kwai"):
            ap.error("use: login tiktok|kwai (YouTube é pela API: autorizar youtube)")
        navegador.login(args.comando[1])
        return 0
    trava = Path(args.trabalho).expanduser() / "publicador.lock"
    trava.parent.mkdir(parents=True, exist_ok=True)
    with open(trava, "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("outro publicador já está rodando")
            return 0
        api = Api()
        while True:
            n = ciclo(api, args, log=lambda m: print(m, flush=True))
            if args.uma_vez:
                return 0
            time.sleep(5 if n > 1 else args.intervalo)


if __name__ == "__main__":
    sys.exit(main())
