"""API falsa dos pacotes de produção (só para testes e demonstração; NÃO é a API do Arara).

Implementa os endpoints propostos em contrato/CONTRATO.md §API com estado em memória:
  GET  /api/v1/production-packages?status=APPROVED&limit=N
  POST /api/v1/production-packages/{id}/claim | heartbeat | result

  python3 producao-audiovisual/testes/api_falsa.py --porta 8095 --pacote experimentos/episodio-01-cabo-curto/pacote.json
"""
import argparse
import json
import threading
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


class Estado:
    def __init__(self, token):
        self.token = token
        self.pacotes = {}          # id -> {"status", "version", "package", "lease", "leaseExpiresAt", "worker"}
        self.resultados = {}       # id -> resultado
        self.chaves = {}           # Idempotency-Key -> resposta já dada
        self.heartbeats = 0
        self.falhar_result = 0     # quantas respostas 503 dar no /result antes de aceitar
        self.chamadas = []
        self.trava = threading.Lock()

    def adicionar(self, pacote, pid=None, versao=None):
        pid = pid or str(uuid.uuid4())
        self.pacotes[pid] = {"status": "APPROVED", "version": versao or int(pacote.get("versao", 1)),
                             "package": pacote, "lease": None}
        return pid


def criar_servidor(estado, porta=0):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _resp(self, codigo, corpo):
            dados = json.dumps(corpo, ensure_ascii=False).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def _auth(self):
            if self.headers.get("Authorization") != "Bearer " + estado.token:
                self._resp(401, {"error": "UNAUTHORIZED"})
                return False
            return True

        def do_GET(self):
            u = urlsplit(self.path)
            estado.chamadas.append(("GET", u.path))
            if not self._auth():
                return
            if u.path != "/api/v1/production-packages":
                return self._resp(404, {"error": "NOT_FOUND"})
            q = parse_qs(u.query)
            st = q.get("status", ["APPROVED"])[0]
            lim = int(q.get("limit", ["10"])[0])
            with estado.trava:
                itens = [{"id": k, "version": v["version"], "status": v["status"]}
                         for k, v in estado.pacotes.items() if v["status"] == st][:lim]
            self._resp(200, {"items": itens})

        def do_POST(self):
            u = urlsplit(self.path)
            estado.chamadas.append(("POST", u.path))
            if not self._auth():
                return
            partes = u.path.strip("/").split("/")
            if len(partes) != 5 or partes[:3] != ["api", "v1", "production-packages"]:
                return self._resp(404, {"error": "NOT_FOUND"})
            pid, acao = partes[3], partes[4]
            corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            chave = self.headers.get("Idempotency-Key")
            with estado.trava:
                if chave and chave in estado.chaves:
                    return self._resp(*estado.chaves[chave])
                p = estado.pacotes.get(pid)
                if not p:
                    return self._resp(404, {"error": "NOT_FOUND"})
                agora = datetime.now(timezone.utc)
                if acao == "claim":
                    if p["status"] != "APPROVED":
                        return self._resp(409, {"error": "ALREADY_CLAIMED", "status": p["status"]})
                    lease_s = int(corpo.get("leaseSeconds", 1800))
                    p.update(status="IN_PRODUCTION", lease=str(uuid.uuid4()), worker=corpo.get("workerId"),
                             leaseExpiresAt=(agora + timedelta(seconds=lease_s)).isoformat())
                    r = (200, {"id": pid, "version": p["version"], "status": p["status"], "leaseId": p["lease"],
                               "leaseExpiresAt": p["leaseExpiresAt"], "package": p["package"]})
                elif acao == "heartbeat":
                    if p["status"] != "IN_PRODUCTION" or corpo.get("leaseId") != p["lease"]:
                        return self._resp(409, {"error": "LEASE_LOST"})
                    estado.heartbeats += 1
                    return self._resp(200, {"leaseExpiresAt": p["leaseExpiresAt"]})
                elif acao == "result":
                    if estado.falhar_result > 0:
                        estado.falhar_result -= 1
                        return self._resp(503, {"error": "TEMPORARILY_UNAVAILABLE"})
                    if p["status"] != "IN_PRODUCTION" or corpo.get("leaseId") != p["lease"]:
                        return self._resp(409, {"error": "LEASE_LOST"})
                    res = corpo.get("result") or {}
                    p["status"] = {"concluido": "PRODUCED", "parcial": "PRODUCED_PARTIAL"}.get(res.get("status"),
                                                                                              "PRODUCTION_FAILED")
                    estado.resultados[pid] = res
                    r = (200, {"id": pid, "status": p["status"]})
                else:
                    return self._resp(404, {"error": "NOT_FOUND"})
                if chave:
                    estado.chaves[chave] = r
            self._resp(*r)

    srv = ThreadingHTTPServer(("127.0.0.1", porta), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta", type=int, default=8095)
    ap.add_argument("--token", default="t" * 40)
    ap.add_argument("--pacote", action="append", default=[])
    a = ap.parse_args()
    est = Estado(a.token)
    for arq in a.pacote:
        pk = json.load(open(arq, encoding="utf-8"))
        print("pacote", est.adicionar(pk), arq)
    srv = criar_servidor(est, a.porta)
    print(f"API falsa em http://127.0.0.1:{a.porta} (token {a.token[:4]}…); Ctrl+C para sair")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        srv.shutdown()
        print("resultados:", json.dumps({k: v.get("status") for k, v in est.resultados.items()}))
