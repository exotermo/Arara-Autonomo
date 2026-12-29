"""Worker do kit de publicação (marco 046): vídeo aprovado → quadros → textos (Lumi) → thumbs (Codex) → API.

  ARARA_API_TOKEN=... python3 -m publicacao.kit.kit --uma-vez            (na raiz do repositório)
  ... --sem-codex      usa só a thumb de fallback (Pillow)
  ... --sem-lumi       usa só o texto modelo

Configuração por ambiente (nunca imprime tokens): ARARA_API_URL, ARARA_API_TOKEN, LUMI_URL, LUMI_API_TOKEN,
LUMI_MODEL, ARARA_CODEX_CMD (troca o Codex nos testes). A API decide o resto: quais destinos estão ligados,
quem precisa de aprovação e o que vai para o WhatsApp. Este worker não publica nada.
"""
import argparse
import base64
import fcntl
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from ..comum import RAIZ, Api, ErroApi
from . import textos, thumbs

QUADROS_PY = RAIZ / "producao-audiovisual/esteira/quadros.py"


def buscar_lumi():
    if len(os.environ.get("LUMI_API_TOKEN", "")) < 32:
        return None
    sys.path.insert(0, str(RAIZ / "worker-pesquisa"))
    from arara_pesquisa.tendencias.lumi import fetch_local
    modelo = os.environ.get("LUMI_MODEL", "lumi-4b")

    def buscar(pedido):
        pedido["model"] = modelo
        return fetch_local(pedido, timeout=int(os.environ.get("LUMI_TIMEOUT_S", "300")))
    return buscar


def quadros_de(pasta, log):
    """Quadros em alta da esteira; renderiza se ainda não existem (≈20 s)."""
    q = pasta / "saida" / "quadros"
    if not (q / "quadros.json").exists():
        log(f"{pasta.name}: renderizando quadros para a thumb")
        subprocess.run([sys.executable, str(QUADROS_PY), str(pasta / "pacote.json")], check=True,
                       capture_output=True, text=True, timeout=1800)
    arquivos = sorted(q.glob("*.png"))
    if not arquivos:
        raise RuntimeError("sem quadros")
    return arquivos


def montar(api, item, trabalho, lumi, codex, log=print):
    pid, versao = item["id"], item["version"]
    ctx = api.req("GET", f"/api/v1/publication-kits/{pid}/context")
    pasta = Path(trabalho).expanduser() / f"{pid}-v{versao}"
    if not (pasta / "pacote.json").exists():
        log(f"{pid}: pasta de produção não está nesta máquina; kit fica para quem renderizou")
        return None
    video = Path(ctx["video"]["path"])
    if not video.is_file() or hashlib.sha256(video.read_bytes()).hexdigest() != ctx["video"]["sha256"]:
        log(f"{pid}: vídeo final ausente ou diferente do aprovado; kit não montado")
        return None
    meta, origem_txt = textos.gerar(ctx, lumi, log)
    gancho = meta["_geracao"]["gancho"]
    imgs, origem_img = thumbs.gerar(pasta / "kit", quadros_de(pasta, log), gancho, meta["YOUTUBE_SHORTS"]["titulo"],
                                    codex=codex, log=log)
    meta["_geracao"].update({"textos": origem_txt, "thumbs": origem_img})
    (pasta / "kit" / "metadados.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    r = api.req("PUT", f"/api/v1/publication-kits/{pid}", {
        "metadata": meta,
        "thumbVertical": base64.b64encode(imgs["thumb_vertical.png"]).decode(),
        "thumbHorizontal": base64.b64encode(imgs["thumb_horizontal.png"]).decode()}, tempo=120)
    destinos = ", ".join(f"{c['destination']}({'ensaio' if c['mode'] == 'DRY_RUN' else 'aprovação'})" for c in r["created"]) or "nenhum destino ligado"
    log(f"{pid}: kit enviado (textos={origem_txt}, thumbs={origem_img}); pedidos: {destinos}")
    return r


def corrigir(api, item, trabalho, lumi, codex, log=print):
    """Uma correção pedida pelo dono: refaz o texto (Lumi) ou a thumb (Codex) só daquela rede e devolve para a API,
    que reabre o pedido de aprovação. Falha vira aviso ao dono (erro no resultado), nunca silêncio."""
    cid, pkg, destino = item["id"], item["packageId"], item["destination"]
    pasta = Path(trabalho).expanduser() / f"{pkg}-v{item['version']}"
    try:
        if not (pasta / "pacote.json").exists():
            log(f"correção {cid}: pasta de produção não está nesta máquina")
            return None
        if item["tipo"] == "DESCRICAO":
            ctx = api.req("GET", f"/api/v1/publication-kits/{pkg}/context")
            atual = json.loads(item["atual"]) if item.get("atual") else {}
            novo = textos.corrigir(ctx, destino, atual.get("texto"), item["pedido"], lumi, log)
            corpo = {"texto": {"titulo": novo["titulo"], "texto": novo["texto"]}}
        else:
            import tempfile
            gancho = item.get("gancho") or textos.GANCHO_PADRAO
            if not codex:
                raise RuntimeError("o Codex está desligado neste worker")
            with tempfile.TemporaryDirectory() as tmp:
                imgs, _ = thumbs.gerar(Path(tmp) / "kit", quadros_de(pasta, log), gancho, "", codex=True, log=log, pedido=item["pedido"])
            nome = "thumb_horizontal.png" if destino.startswith("YOUTUBE") else "thumb_vertical.png"
            corpo = {"thumb": base64.b64encode(imgs[nome]).decode()}
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError, thumbs.ThumbInvalida, ErroApi) as e:
        log(f"correção {cid}: falhou ({e})")
        corpo = {"erro": str(e)[:300]}
    return api.req("POST", f"/api/v1/publication-corrections/{cid}/result", corpo, tempo=120)


def ciclo(api, args, log=print):
    lumi = None if args.sem_lumi else buscar_lumi()
    if lumi is None and not args.sem_lumi:
        log("Lumi não configurado (LUMI_API_TOKEN): usando texto modelo")
    for item in api.req("GET", "/api/v1/production-packages?status=KIT&limit=5")["items"]:
        try:
            montar(api, item, args.trabalho, lumi, not args.sem_codex, log)
        except ErroApi as e:
            log(f"{item['id']}: API recusou o kit ({e.status} {e.corpo})")
        except (RuntimeError, OSError, subprocess.SubprocessError, ValueError) as e:
            log(f"{item['id']}: kit não montado ({e})")
    for item in api.req("GET", "/api/v1/publication-corrections?limit=5")["items"]:
        try:
            corrigir(api, item, args.trabalho, lumi, not args.sem_codex, log)
        except ErroApi as e:
            log(f"correção {item['id']}: API recusou ({e.status} {e.corpo})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uma-vez", action="store_true")
    ap.add_argument("--intervalo", type=int, default=120)
    ap.add_argument("--trabalho", default="~/arara-producao")
    ap.add_argument("--sem-codex", action="store_true")
    ap.add_argument("--sem-lumi", action="store_true")
    args = ap.parse_args()
    trava = Path(args.trabalho).expanduser() / "kit.lock"
    trava.parent.mkdir(parents=True, exist_ok=True)
    with open(trava, "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("outro worker de kit já está rodando")
            return 0
        api = Api()
        while True:
            ciclo(api, args, lambda m: print(m, flush=True))
            if args.uma_vez:
                return 0
            time.sleep(args.intervalo)


if __name__ == "__main__":
    sys.exit(main())
