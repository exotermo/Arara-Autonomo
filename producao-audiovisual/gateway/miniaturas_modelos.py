"""Serviço de miniaturas do Acervo (marco 111): pega na API os .glb de clientes em análise, renderiza a miniatura no
Blender (ferramentas/miniatura_glb.py) e devolve um WebP. Se o Blender não abrir o arquivo, recusa o modelo com o motivo.

Ambiente: ARARA_API_URL (padrão http://127.0.0.1:8085), ARARA_API_TOKEN (token de serviço), BLENDER_OCIO.
  python3 producao-audiovisual/gateway/miniaturas_modelos.py [--uma-vez] [--intervalo 30]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "producao-audiovisual" / "ferramentas" / "miniatura_glb.py"


class Api:
    def __init__(self, base, token):
        if len(token) < 32:
            raise SystemExit("ARARA_API_TOKEN ausente ou curto")
        self.base, self.token = base.rstrip("/"), token

    def pedir(self, caminho, metodo="GET", corpo=None, tipo=None):
        h = {"Authorization": "Bearer " + self.token}
        if tipo:
            h["Content-Type"] = tipo
        req = urllib.request.Request(self.base + caminho, data=corpo, headers=h, method=metodo)
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()


def processar(api, item, blender="blender", tempo_max=300):
    mid = item["id"]
    with tempfile.TemporaryDirectory(prefix="mini-glb-") as d:
        glb, png, webp = Path(d) / "m.glb", Path(d) / "m.png", Path(d) / "m.webp"
        glb.write_bytes(api.pedir(f"/api/v1/acervo/modelos/{mid}/arquivo"))
        try:
            r = subprocess.run([blender, "-b", "--factory-startup", "--python", str(SCRIPT), "--", str(glb), str(png)],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=tempo_max)
            codigo = r.returncode
        except subprocess.TimeoutExpired:
            codigo = "tempo"
        if codigo == 3 or codigo == "tempo" or not png.exists():
            motivo = ("O Blender levou tempo demais para abrir este .glb: simplifique o modelo" if codigo == "tempo"
                      else "O Blender não conseguiu abrir este .glb: exporte de novo como glTF Binary")
            if codigo not in (3, "tempo"):
                print(f"modelo {mid}: render falhou (código {codigo}); fica em análise para nova tentativa", flush=True)
                return False
            api.pedir(f"/api/v1/acervo/modelos/{mid}/recusar", "POST", json.dumps({"erro": motivo}).encode(), "application/json")
            print(f"modelo {mid}: recusado ({motivo})", flush=True)
            return True
        subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-y", "-i", str(png), "-c:v", "libwebp", "-quality", "82",
                        str(webp)], check=True)
        api.pedir(f"/api/v1/acervo/modelos/{mid}/miniatura", "PUT", webp.read_bytes(), "image/webp")
        print(f"modelo {mid}: miniatura pronta ({webp.stat().st_size // 1024} KB)", flush=True)
        return True


def rodada(api, blender):
    itens = json.loads(api.pedir("/api/v1/acervo/pendentes"))["items"]
    for it in itens:
        try:
            processar(api, it, blender)
        except (urllib.error.URLError, OSError, subprocess.CalledProcessError) as e:
            print(f"modelo {it['id']}: erro {e}; tento de novo depois", flush=True)
    return len(itens)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default=os.environ.get("ARARA_API_URL", "http://127.0.0.1:8085"))
    ap.add_argument("--intervalo", type=int, default=30)
    ap.add_argument("--uma-vez", action="store_true")
    ap.add_argument("--blender", default=os.environ.get("ARARA_BLENDER", "blender"))
    a = ap.parse_args()
    api = Api(a.api, os.environ.get("ARARA_API_TOKEN", ""))
    while True:
        try:
            rodada(api, a.blender)
        except (urllib.error.URLError, OSError, ValueError) as e:
            print("API indisponível:", e, flush=True)
        if a.uma_vez:
            return
        time.sleep(a.intervalo)


if __name__ == "__main__":
    sys.exit(main())
