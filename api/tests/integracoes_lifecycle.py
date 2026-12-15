"""Teste opt-in das integrações por usuário (marco 088): login com Google (código + PKCE) simulado, refresh cifrado, revogação.

Na raiz do repositório: python3 api/tests/integracoes_lifecycle.py   (Docker, Java 21 e portas 18095 e 18096 livres)
"""
import base64, hashlib, json, sys, threading, urllib.error, urllib.parse, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auth_lifecycle as A
import radar_lifecycle as R

A.NAME = 'arara-integ-test-' + uuid.uuid4().hex[:10]
A.PORT = 18095
A.BASE = f'http://127.0.0.1:{A.PORT}'
G_PORT = 18096
G = f'http://127.0.0.1:{G_PORT}'
PUBLIC = 'https://exemplo.test'
A.EXTRA_ENV = {'ARARA_GOOGLE_CLIENT_ID': 'cliente-teste', 'ARARA_GOOGLE_CLIENT_SECRET': 'segredo-google-teste', 'ARARA_PUBLIC_URL': PUBLIC,
               'ARARA_GOOGLE_AUTH_URL': G + '/auth', 'ARARA_GOOGLE_TOKEN_URL': G + '/token', 'ARARA_GOOGLE_REVOKE_URL': G + '/revoke', 'ARARA_GOOGLE_USERINFO_URL': G + '/userinfo'}
http, sql = A.http, A.sql
estado = {'desafio': None, 'revogados': [], 'trocas': [], 'revogou_no_google': False, 'n': 0}


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def resp(self, codigo, corpo):
        b = json.dumps(corpo).encode(); self.send_response(codigo); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path == '/userinfo' and self.headers.get('Authorization', '').startswith('Bearer acc-'): return self.resp(200, {'email': 'canal@exemplo.com'})
        self.resp(401, {})

    def do_POST(self):
        f = {k: v[0] for k, v in urllib.parse.parse_qs(self.rfile.read(int(self.headers.get('Content-Length', 0))).decode()).items()}
        if self.path == '/revoke': estado['revogados'].append(f.get('token')); return self.resp(200, {})
        if f.get('client_id') != 'cliente-teste' or f.get('client_secret') != 'segredo-google-teste': return self.resp(401, {'error': 'invalid_client'})
        estado['n'] += 1
        if f.get('grant_type') == 'authorization_code':
            esperado = base64.urlsafe_b64encode(hashlib.sha256(f['code_verifier'].encode()).digest()).rstrip(b'=').decode()
            estado['trocas'].append({'redirect_uri': f['redirect_uri'], 'pkce': esperado == estado['desafio']})
            if f['code'] == 'ruim' or esperado != estado['desafio']: return self.resp(400, {'error': 'invalid_grant'})
            escopo = 'openid email' + (' https://www.googleapis.com/auth/youtube.upload' if f['code'] != 'semescopo' else '')
            return self.resp(200, {'access_token': f'acc-{estado["n"]}', 'refresh_token': 'refresh-secreto-1', 'scope': escopo, 'expires_in': 3599})
        if f.get('refresh_token') != 'refresh-secreto-1' or estado['revogou_no_google']: return self.resp(400, {'error': 'invalid_grant'})
        self.resp(200, {'access_token': f'acc-{estado["n"]}', 'expires_in': 3599})


def get(caminho, cab=None):
    class Sem(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k): return None
    try:
        r = urllib.request.build_opener(Sem).open(urllib.request.Request(A.BASE + caminho, headers=cab or {}), timeout=15); return r.status, r.headers
    except urllib.error.HTTPError as e: return e.code, e.headers


def iniciar(cookie):
    st, d, _ = http('/api/v1/me/integracoes/google/iniciar', {}, cookie=cookie); assert st == 200, (st, d)
    q = urllib.parse.parse_qs(urllib.parse.urlparse(d['url']).query)
    assert d['url'].startswith(G + '/auth?') and q['client_id'] == ['cliente-teste'] and q['redirect_uri'] == [PUBLIC + '/api/v1/public/integracoes/google/retorno']
    assert q['code_challenge_method'] == ['S256'] and q['access_type'] == ['offline'] and q['prompt'] == ['consent'] and q['response_type'] == ['code']
    assert 'client_secret' not in d['url'] and 'youtube.upload' in q['scope'][0] and 'youtube.readonly' not in q['scope'][0] and ' youtube ' not in q['scope'][0], 'permissão mínima'
    estado['desafio'] = q['code_challenge'][0]
    return q['state'][0]


def cenario():
    srv = ThreadingHTTPServer(('127.0.0.1', G_PORT), Fake); threading.Thread(target=srv.serve_forever, daemon=True).start()
    try: corpo()
    finally: srv.shutdown()


def corpo():
    ana = R.sessao('ana@exemplo.com', 'USER'); bia = R.sessao('bia@exemplo.com', 'USER')
    for email in ('ana@exemplo.com',): sql(f"update app_user set frentes='{{LINK,VIDEO3D}}' where email='{email}'")
    st, l, _ = http('/api/v1/me/integracoes', cookie=ana); assert st == 200 and l['items'][0]['configurado'] and not l['items'][0]['conectado'], l
    assert http('/api/v1/me/integracoes/google/iniciar', {}, cookie=bia)[0] == 403, 'sem a frente de postagem não conecta'
    assert http('/api/v1/me/integracoes/google/iniciar', {}, cookie=ana, csrf=False)[0] == 403
    assert http('/api/v1/me/integracoes/google/iniciar', {})[0] == 401
    # state inválido, repetido ou negado nunca grava nada
    st, h = get('/api/v1/public/integracoes/google/retorno?code=x&state=' + 'z' * 43); assert st == 302 and h['Location'] == PUBLIC + '/#/integracoes?erro=expirado', h['Location']
    state = iniciar(ana)
    assert sql(f"select count(*) from oauth_state where state_hash='{state}'") == '0', 'o state não fica em claro'
    st, h = get(f'/api/v1/public/integracoes/google/retorno?error=access_denied&state={state}'); assert h['Location'].endswith('erro=negado'), h['Location']
    assert get(f'/api/v1/public/integracoes/google/retorno?code=good&state={state}')[1]['Location'].endswith('erro=expirado'), 'state de uso único'
    # o usuário desmarcou a permissão de postar: nada é guardado e o acesso é revogado no Google
    state = iniciar(ana); st, h = get(f'/api/v1/public/integracoes/google/retorno?code=semescopo&state={state}')
    assert h['Location'].endswith('erro=permissao') and sql("select count(*) from social_connection") == '0' and estado['revogados'] == ['refresh-secreto-1'], (h['Location'], estado)
    estado['revogados'].clear()
    # fluxo certo: PKCE confere, retorno para a página, refresh só cifrado
    state = iniciar(ana); st, h = get(f'/api/v1/public/integracoes/google/retorno?code=good&state={state}')
    assert st == 302 and h['Location'] == PUBLIC + '/#/integracoes?conectado=google' and h['Cache-Control'] == 'no-store' and h['Referrer-Policy'] == 'no-referrer', (st, h['Location'])
    assert estado['trocas'][-1] == {'redirect_uri': PUBLIC + '/api/v1/public/integracoes/google/retorno', 'pkce': True}, estado['trocas']
    assert sql("select conta||'/'||status from social_connection") == 'canal@exemplo.com/ATIVA'
    assert sql("select position('refresh-secreto' in convert_from(refresh_cifrado,'LATIN1')) from social_connection") == '0', 'refresh token cifrado em repouso'
    st, l, _ = http('/api/v1/me/integracoes', cookie=ana); assert l['items'][0]['conectado'] and l['items'][0]['conta'] == 'canal@exemplo.com' and 'refresh' not in json.dumps(l), l
    assert not http('/api/v1/me/integracoes', cookie=bia)[1]['items'][0]['conectado'], 'cada usuário vê só a sua'
    # esteira de postagem: só o serviço pega token de acesso curto da conta do dono
    uid = sql("select id from app_user where email='ana@exemplo.com'")
    st, t, _ = http(f'/api/v1/integracoes/{uid}/google/token', bearer=True); assert st == 200 and t['accessToken'].startswith('acc-') and t['expiresIn'] == 3599 and 'refresh' not in json.dumps(t), t
    assert http(f'/api/v1/integracoes/{uid}/google/token', cookie=ana)[0] in (401, 403), 'usuário não pega token pela rota de serviço'
    assert http(f'/api/v1/integracoes/{uuid.uuid4()}/google/token', bearer=True)[0] == 404
    # revogou direto no Google: o serviço descobre, marca e pede para ligar de novo
    estado['revogou_no_google'] = True
    assert http(f'/api/v1/integracoes/{uid}/google/token', bearer=True)[0] == 409 and sql("select status from social_connection") == 'REVOGADA'
    assert not http('/api/v1/me/integracoes', cookie=ana)[1]['items'][0]['conectado']
    estado['revogou_no_google'] = False
    state = iniciar(ana); assert get(f'/api/v1/public/integracoes/google/retorno?code=good&state={state}')[1]['Location'].endswith('conectado=google') and sql("select status from social_connection") == 'ATIVA', 'reconectar reativa'
    # desconectar: revoga no Google e apaga aqui
    estado['revogados'].clear()
    st, d, _ = http('/api/v1/me/integracoes/google', cookie=ana, method='DELETE'); assert st == 200 and d == {'desconectado': True, 'revogadoNoGoogle': True}, d
    assert estado['revogados'] == ['refresh-secreto-1'] and sql("select count(*) from social_connection") == '0'
    assert http(f'/api/v1/integracoes/{uid}/google/token', bearer=True)[0] == 404
    print('OK: integração Google por usuário (PKCE, state único, permissão mínima, refresh cifrado, token só para o serviço, revogação)')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
