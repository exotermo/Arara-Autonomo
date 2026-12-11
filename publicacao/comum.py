"""Cliente da API Arara para os workers de publicação. Nunca imprime o token."""
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


class ErroApi(RuntimeError):
    def __init__(self, status, corpo=None):
        super().__init__(f"API respondeu HTTP {status}")
        self.status, self.corpo = status, corpo


class Api:
    def __init__(self, base=None, token=None, tentativas=3, espera=1.0):
        token = token if token is not None else os.environ.get("ARARA_API_TOKEN", "")
        if len(token) < 32:
            raise RuntimeError("ARARA_API_TOKEN ausente ou menor que 32 caracteres")
        self.base = (base or os.environ.get("ARARA_API_URL", "http://127.0.0.1:8085")).rstrip("/")
        self._token, self.tentativas, self.espera = token, tentativas, espera

    def req(self, metodo, caminho, corpo=None, bruto=False, tempo=60):
        """Repete só erro de rede e 5xx. 4xx vira ErroApi na hora."""
        cab = {"Authorization": "Bearer " + self._token}
        dados = None
        if corpo is not None:
            cab["Content-Type"] = "application/json"
            dados = json.dumps(corpo, ensure_ascii=False).encode()
        for n in range(self.tentativas):
            r = urllib.request.Request(self.base + caminho, data=dados, headers=cab, method=metodo)
            try:
                with urllib.request.urlopen(r, timeout=tempo) as resp:
                    conteudo = resp.read()
                    if bruto:
                        return conteudo
                    return json.loads(conteudo) if conteudo else None
            except urllib.error.HTTPError as e:
                texto = e.read()
                try:
                    detalhe = json.loads(texto) if texto else None
                except ValueError:
                    detalhe = None
                if e.code < 500 or n == self.tentativas - 1:
                    raise ErroApi(e.code, detalhe) from None
            except (urllib.error.URLError, TimeoutError, OSError):
                if n == self.tentativas - 1:
                    raise ErroApi(0) from None
            time.sleep(self.espera * (2 ** n))
