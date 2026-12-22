"""Teste opt-in do painel único do WhatsApp (editar dentro de 15 min, trocar depois, cair para mensagem nova se a edição falhar).

Na raiz do repositório: python3 api/tests/painel_lifecycle.py   (Docker, Java 21 e porta 18097 livre)
"""
import json, sys, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import radar_lifecycle as R
A = R.A
A.PORT = 18097
A.BASE = f'http://127.0.0.1:{A.PORT}'
http, sql = A.http, A.sql

ENVIADAS, EDICOES, APAGADAS = [], [], []
MODO = {'editar': 200, 'codigo': ''}


class Falso(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _ler(self): return self.rfile.read(int(self.headers.get('Content-Length', '0')))
    def _resp(self, status, corpo=None):
        b = json.dumps(corpo if corpo is not None else {}).encode()
        self.send_response(status); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        corpo = self._ler()
        if self.path == '/oauth/token': return self._resp(200, {'access_token': 'x'})
        if self.path == '/api/v1/messages':
            ENVIADAS.append(json.loads(corpo)); return self._resp(202, {'id': str(uuid.uuid5(uuid.NAMESPACE_URL, self.headers.get('Idempotency-Key')))})
        self._resp(404)
    def do_PATCH(self):
        corpo = json.loads(self._ler()); EDICOES.append((self.path.rsplit('/', 1)[1], corpo['text']))
        if MODO['editar'] == 200: return self._resp(200)
        self._resp(MODO['editar'], {'code': MODO['codigo']})
    def do_DELETE(self):
        APAGADAS.append(self.path.rsplit('/', 1)[1]); self._resp(204)


falso = ThreadingHTTPServer(('127.0.0.1', 0), Falso)
threading.Thread(target=falso.serve_forever, daemon=True).start()
A.EXTRA_ENV = {'ARARA_POMBO_OUTBOUND_ENABLED': 'true', 'ARARA_POMBO_POLL_MS': '250', 'ARARA_PAINEL_WHATSAPP': 'true',
               'POMBO_BASE_URL': f'http://127.0.0.1:{falso.server_port}', 'POMBO_CLIENT_ID': 'ficticio', 'POMBO_CLIENT_SECRET': 'ficticio',
               'POMBO_OPERATOR_PHONE': '5511999999999', 'POMBO_WEBHOOK_SECRET': 'segredo-ficticio-testes', 'POMBO_TENANT_ID': 'tenant',
               'POMBO_INTEGRATION_ID': 'integration', 'POMBO_CHANNEL_ID': 'channel', 'POMBO_OPERATOR_CONTACT_ID': 'contact'}


def aguardar(cond, motivo, n=40):
    for _ in range(n):
        if cond(): return
        time.sleep(.25)
    raise AssertionError(motivo)


def pedir(topic):
    st, proj, _ = http('/api/v1/projects', {'topic': topic}, bearer=True); assert st == 201, st
    st, p, _ = http(f"/api/v1/projects/{proj['id']}/topic-approval", {}, bearer=True); assert st == 201, st
    return p


def cenario():
    p1 = pedir('Produto Um — ideia um')
    aguardar(lambda: len(ENVIADAS) == 1, 'primeira mensagem')
    t1 = ENVIADAS[0]['text']
    assert t1.startswith('*🕊️ Arara · painel*') and 'se atualiza sozinha' in t1 and 'Produto Um' in t1 and 'Comandos:' in t1 and '1 decisão' in t1, t1
    assert f"APROVAR {p1['approvalId']}" in t1

    # segundo aviso em menos de 13 min: edita a mesma mensagem, sem mensagem nova
    p2 = pedir('Produto Dois — ideia dois')
    aguardar(lambda: len(EDICOES) == 1, 'edição')
    assert len(ENVIADAS) == 1 and 'Produto Dois' in EDICOES[0][1] and '2 decisões' in EDICOES[0][1] and 'se atualiza sozinha' not in EDICOES[0][1], EDICOES
    assert sql("select count(*) from painel_whatsapp").strip() == '1'

    # edição recusada (janela fechada): cai para mensagem nova e apaga a antiga
    MODO.update(editar=409, codigo='edit_window_closed')
    pedir('Produto Três — ideia três')
    aguardar(lambda: len(ENVIADAS) == 2, 'mensagem nova depois da recusa')
    aguardar(lambda: len(APAGADAS) == 1, 'a antiga some')
    assert 'se atualiza sozinha' in ENVIADAS[1]['text'] and 'Produto Três' in ENVIADAS[1]['text']

    # ainda na fila no Pombo: não manda duplicada, tenta de novo (o job fica pronto de novo)
    MODO.update(editar=409, codigo='not_sent_yet')
    pedir('Produto Quatro — ideia quatro')
    time.sleep(2)
    assert len(ENVIADAS) == 2, 'não duplica enquanto a anterior está na fila'
    MODO.update(editar=200, codigo='')
    # (o job é tentado de novo após a espera; o ponto aqui é que nada foi duplicado)

    # passou da janela de 13 min: mensagem nova, antiga apagada
    sql("update painel_whatsapp set enviada_em=now()-interval '20 minutes'")
    n_env, n_apag = len(ENVIADAS), len(APAGADAS)
    pedir('Produto Cinco — ideia cinco')
    aguardar(lambda: len(ENVIADAS) > n_env, 'troca depois da janela', 80)
    aguardar(lambda: len(APAGADAS) > n_apag, 'apaga na troca')
    print('painel OK')


R.cenario = cenario
if __name__ == '__main__':
    R.main()
