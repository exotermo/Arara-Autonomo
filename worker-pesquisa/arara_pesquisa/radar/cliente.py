"""Cliente da API do Arara para o Radar (token de serviço do ambiente; nunca impresso)."""
import json
import time
import os
import urllib.error
import urllib.request


class ErroApi(RuntimeError):
    pass


class ApiRadar:
    def __init__(self, token=None, base=None, abrir=urllib.request.urlopen):
        self.token = token or os.environ.get('ARARA_API_TOKEN', '')
        if len(self.token) < 32: raise ErroApi('ARARA_API_TOKEN ausente ou curto demais')
        self.base = (base or os.environ.get('ARARA_API_URL', 'http://127.0.0.1:8085')).rstrip('/')
        self._abrir = abrir

    TENTATIVAS, ESPERA = 12, 10

    def _chamar(self, metodo, caminho, corpo=None):
        req = urllib.request.Request(self.base + caminho, method=metodo,
                                     data=None if corpo is None else json.dumps(corpo, ensure_ascii=False).encode(),
                                     headers={'Authorization': 'Bearer ' + self.token, 'Content-Type': 'application/json'})
        # A API pode reiniciar (deploy) no meio de uma coleta longa: falha de conexão e 502/503 tentam de novo por ~2 min.
        for tentativa in range(self.TENTATIVAS):
            try:
                with self._abrir(req, timeout=30) as r:
                    bruto = r.read(2_000_000)
                    return json.loads(bruto) if bruto else None
            except urllib.error.HTTPError as e:
                if e.code in (502, 503) and tentativa + 1 < self.TENTATIVAS: time.sleep(self.ESPERA); continue
                raise ErroApi(f'API recusou {metodo} {caminho}: HTTP {e.code}') from None
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                if tentativa + 1 < self.TENTATIVAS: time.sleep(self.ESPERA); continue
                raise ErroApi(f'Falha ao falar com a API ({type(e).__name__})') from None

    def nicho(self, slug, nome, origem='SEED', ativo=True, score=None, motivos=None, produtos_ids=None):
        corpo = {'slug': slug, 'nome': nome, 'origem': origem, 'ativo': ativo, 'score': score}
        if produtos_ids is not None: corpo['produtosIds'] = list(produtos_ids)[:300]
        if motivos is not None: corpo['motivos'] = motivos
        return self._chamar('PUT', '/api/v1/radar/niches', corpo)

    def abrir_run(self, fonte, nicho=None):
        return self._chamar('POST', '/api/v1/radar/runs', {'fonte': fonte, **({'nicho': nicho} if nicho else {})})['id']

    def sinais(self, run_id, itens):
        novos, ids = 0, []
        for i in range(0, len(itens), 200):
            r = self._chamar('POST', '/api/v1/radar/signals', {'runId': run_id, 'itens': itens[i:i + 200]})
            novos += r['novos']; ids += r['ids']
        return novos, ids

    def fechar_run(self, run_id, status, itens, erro=None):
        return self._chamar('POST', f'/api/v1/radar/runs/{run_id}/fim', {'status': status, 'itens': itens, **({'erro': erro[:300]} if erro else {})})

    def desempenho(self):
        """Desempenho dos vídeos publicados por nicho (marco 110). Melhor esforço: sem dado, o score fica neutro."""
        try:
            return self._chamar('GET', '/api/v1/radar/desempenho').get('nichos') or {}
        except Exception:
            return {}

    def produto(self, dados):
        return self._chamar('PUT', '/api/v1/radar/products', dados)

    def produtos(self, limite=5000):
        """Lê os produtos ativos do Radar, paginando de 200 em 200 (o token de serviço também alcança as rotas do painel)."""
        itens = []
        while len(itens) < limite:
            r = self._chamar('GET', f'/api/v1/dashboard/radar/products?limit=200&offset={len(itens)}')
            itens += r['items']
            if len(r['items']) < 200: break
        return itens

    def ideias_pendentes(self, limite=8, urgentes=False):
        extra = '&urgentes=true' if urgentes else ''
        return (self._chamar('GET', f'/api/v1/radar/ideias/pendentes?limite={int(limite)}{extra}') or {}).get('items', [])

    def gravar_ideia(self, produto_id, uso, ideia):
        return self._chamar('PUT', f'/api/v1/radar/products/{produto_id}/ideia', {'uso': uso, 'ideia': ideia})

    def credencial_shopee(self, presenca=False):
        """AppID e segredo da Shopee cadastrados na plataforma (Integrações → Afiliados); None se não houver. Nunca impresso."""
        try:
            return self._chamar('GET', '/api/v1/radar/credenciais/shopee' + ('?presenca=true' if presenca else ''))
        except ErroApi as e:
            if '404' in str(e): return None
            raise

    def ideias_config(self):
        return self._chamar('GET', '/api/v1/radar/ideias/config')
