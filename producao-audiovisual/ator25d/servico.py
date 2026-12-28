"""Serviço do visual dos atores 2.5D (marco 121): pega na API a fila de atores 2.5D, desenha a arte em camadas, confere, faz a
profundidade e o movimento no Blender e devolve os arquivos para o dono aprovar. Falha = volta o motivo para a API (3 tentativas).

Ambiente: ARARA_API_URL (padrão http://127.0.0.1:8085), ARARA_API_TOKEN (token de serviço), BLENDER_OCIO,
          ARARA_ATOR_GERADOR=simulado|claude (padrão claude), ARARA_ATOR_IA=true (trava: o gerador claude gasta cota de IA).
  python3 producao-audiovisual/ator25d/servico.py [--uma-vez] [--intervalo 60] [--gerador simulado]
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ator25d import contrato, gerar_claude, gerar_simulado, profundidade, rasterizar  # noqa: E402


class Api:
    def __init__(self, base, token):
        if len(token) < 32:
            raise SystemExit("ARARA_API_TOKEN ausente ou curto")
        self.base, self.token = base.rstrip("/"), token

    def pedir(self, caminho, metodo="GET", corpo=None, tipo=None, tempo=120):
        h = {"Authorization": "Bearer " + self.token}
        if tipo:
            h["Content-Type"] = tipo
        req = urllib.request.Request(self.base + caminho, data=corpo, headers=h, method=metodo)
        with urllib.request.urlopen(req, timeout=tempo) as r:
            raw = r.read()
            return json.loads(raw) if raw and r.headers.get("Content-Type", "").startswith("application/json") else raw

    def json(self, metodo, caminho, dados=None):
        return self.pedir(caminho, metodo, json.dumps(dados or {}).encode(), "application/json")

    def enviar(self, ator, nome, arquivo, tipo):
        return self.pedir(f"/api/v1/elenco/atores/{ator}/visual/{nome}", "PUT", Path(arquivo).read_bytes(), tipo)


class Reprovada(RuntimeError):
    """A arte não passou na conferência; o texto volta para quem desenha corrigir na próxima tentativa."""


def gerador_de(nome):
    if nome == "simulado":
        return lambda ficha, pasta, erro: gerar_simulado.gerar(ficha, pasta)
    if nome == "claude":
        if os.environ.get("ARARA_ATOR_IA") != "true":
            raise SystemExit("O gerador claude gasta cota de IA: ligue com ARARA_ATOR_IA=true (ou use --gerador simulado para testar).")
        return lambda ficha, pasta, erro: gerar_claude.gerar(ficha, pasta, erro_anterior=erro)
    raise SystemExit(f"Gerador desconhecido: {nome}")


def processar(api, ator, gerar, log=print, res=540):
    """Produz um ator da fila. Devolve True se concluiu (o ator ficou em REVISAO)."""
    aid = ator["id"]
    try:
        ficha = api.json("POST", f"/api/v1/elenco/atores/{aid}/assumir")
    except urllib.error.HTTPError as e:
        if e.code == 409:
            log(f"ator {aid}: já foi assumido por outro")
            return False
        raise
    nome = ficha["nome"]
    log(f"ator {nome} ({aid}): tentativa {ficha['tentativas']}, versão {ficha['versao']}")
    trabalho = Path(tempfile.mkdtemp(prefix="ator25d-"))
    try:
        pasta = trabalho / "arte"
        pasta.mkdir()
        gerar(ficha, pasta, ator.get("erro"))
        try:
            camadas = contrato.ler_manifesto(pasta)
            prontas = rasterizar.rasterizar(pasta, camadas)
        except contrato.ContratoInvalido as e:
            raise Reprovada(str(e)) from None
        erros, caixas = rasterizar.conferir(prontas)
        if erros:
            raise Reprovada("\n".join(erros))
        for c in prontas:
            api.enviar(aid, f"camada-{c['papel']}.png", c["png"], "image/png")
        api.json("POST", f"/api/v1/elenco/atores/{aid}/etapa/ARTE")
        log(f"  arte pronta ({len(prontas)} camadas)")
        r = profundidade.montar(trabalho, nome, prontas, caixas, res=res, log=log)
        api.enviar(aid, "ator25d.json", r["spec"], "application/json")
        api.enviar(aid, "contato.png", r["contato"], "image/png")
        api.enviar(aid, "previa.mp4", r["previa"], "video/mp4")
        api.json("POST", f"/api/v1/elenco/atores/{aid}/etapa/PROFUNDIDADE")
        log(f"  profundidade pronta: {nome} espera a sua aprovação no painel")
        return True
    except Exception as e:  # noqa: BLE001 - qualquer falha volta para a API, que conta a tentativa
        motivo = str(e).strip() or e.__class__.__name__
        log(f"  falhou: {motivo[:300]}")
        try:
            api.json("POST", f"/api/v1/elenco/atores/{aid}/falha", {"erro": motivo[:900]})
        except Exception as e2:  # noqa: BLE001
            log(f"  nem a falha chegou na API ({e2}); o prazo vence e o ator volta para a fila")
        return False
    finally:
        shutil.rmtree(trabalho, ignore_errors=True)


def rodada(api, gerar, log=print):
    itens = api.pedir("/api/v1/elenco/fila")["items"]
    feitos = 0
    for it in itens:
        feitos += 1 if processar(api, it, gerar, log) else 0
    return len(itens)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default=os.environ.get("ARARA_API_URL", "http://127.0.0.1:8085"))
    ap.add_argument("--intervalo", type=int, default=60)
    ap.add_argument("--uma-vez", action="store_true")
    ap.add_argument("--gerador", default=os.environ.get("ARARA_ATOR_GERADOR", "claude"))
    a = ap.parse_args()
    gerar = gerador_de(a.gerador)
    api = Api(a.api, os.environ.get("ARARA_API_TOKEN", ""))
    print(f"serviço do ator 2.5D no ar (gerador {a.gerador})", flush=True)
    while True:
        try:
            rodada(api, gerar, lambda m: print(m, flush=True))
        except (urllib.error.URLError, OSError, ValueError) as e:
            print("API indisponível:", e, flush=True)
        if a.uma_vez:
            return
        time.sleep(a.intervalo)


if __name__ == "__main__":
    sys.exit(main())
