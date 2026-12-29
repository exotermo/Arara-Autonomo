"""Teste opt-in das integrações por usuário (marco 088): login com Google (código + PKCE) simulado, refresh cifrado, revogação.

Na raiz do repositório: python3 api/tests/integracoes_lifecycle.py   (Docker, Java 21 e portas 18095 e 18096 livres)
"""
import base64, hashlib, json, os, sys, threading, urllib.error, urllib.parse, urllib.request, uuid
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
A.EXTRA_ENV = {'POMBO_OPERATOR_PHONE': '5511977776666', 'ARARA_GOOGLE_CLIENT_ID': 'cliente-teste', 'ARARA_GOOGLE_CLIENT_SECRET': 'segredo-google-teste', 'ARARA_PUBLIC_URL': PUBLIC,
               'ARARA_GOOGLE_AUTH_URL': G + '/auth', 'ARARA_GOOGLE_TOKEN_URL': G + '/token', 'ARARA_GOOGLE_REVOKE_URL': G + '/revoke', 'ARARA_GOOGLE_USERINFO_URL': G + '/userinfo',
               'ARARA_TIKTOK_CLIENT_KEY': 'tt-chave', 'ARARA_TIKTOK_CLIENT_SECRET': 'tt-segredo', 'ARARA_TIKTOK_AUTH_URL': G + '/tt/auth', 'ARARA_TIKTOK_API_URL': G + '/tt',
               'ARARA_META_APP_ID': 'meta-app', 'ARARA_META_APP_SECRET': 'meta-segredo', 'ARARA_META_DIALOG_URL': G + '/fb/dialog', 'ARARA_META_GRAPH_URL': G + '/graph',
               'ARARA_INSTAGRAM_APP_ID': 'ig-app', 'ARARA_INSTAGRAM_APP_SECRET': 'ig-segredo', 'ARARA_INSTAGRAM_AUTH_URL': G + '/ig/auth',
               'ARARA_INSTAGRAM_TOKEN_URL': G + '/ig/oauth/access_token', 'ARARA_INSTAGRAM_GRAPH_URL': G + '/ig',
               'ARARA_SHOPEE_AFILIADO_URL': G + '/shopee', 'ARARA_KIWIFY_API_URL': G + '/kiwify', 'ARARA_HOTMART_AUTH_URL': G + '/hotmart/token', 'ARARA_HOTMART_API_URL': G + '/hotmart',
               'ARARA_GOOGLE_DRIVE_URL': G, 'ARARA_YT_ANALYTICS_URL': G + '/yta',
               'ARARA_FILES_DIR': __import__('tempfile').mkdtemp(prefix='arara-integ-arquivos-')}
http, sql = A.http, A.sql
estado = {'desafio': None, 'revogados': [], 'trocas': [], 'revogou_no_google': False, 'n': 0, 'tt_revogados': [], 'meta_revogado': 0, 'drive': []}
SHOPEE_APP, SHOPEE_SECRET = '123456', 'S' * 32
METAS = {'m-short': {'access_token': 'm-long', 'expires_in': 5184000}, 'm-long': {'access_token': 'm-long', 'expires_in': 5184000}}


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def resp(self, codigo, corpo):
        b = json.dumps(corpo).encode(); self.send_response(codigo); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path == '/userinfo' and self.headers.get('Authorization', '').startswith('Bearer acc-'): return self.resp(200, {'email': 'canal@exemplo.com'})
        u = urllib.parse.urlparse(self.path); q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        auth = self.headers.get('Authorization', '')
        if u.path == '/tt/v2/user/info/' and auth == 'Bearer tt-acc': return self.resp(200, {'data': {'user': {'display_name': 'Loja TT'}}})
        if u.path == '/ig/access_token':
            if q.get('client_secret') != 'ig-segredo' or q.get('grant_type') != 'ig_exchange_token' or q.get('access_token') != 'ig-curto': return self.resp(400, {'error': {'code': 1}})
            return self.resp(200, {'access_token': 'ig-long', 'token_type': 'bearer', 'expires_in': 5184000})
        if u.path == '/ig/refresh_access_token':
            if q.get('access_token') == 'ig-long': return self.resp(200, {'access_token': 'ig-long', 'expires_in': 5184000})
            return self.resp(400, {'error': {'code': 190}})
        if u.path == '/ig/v23.0/me' and auth == 'Bearer ig-long': return self.resp(200, {'user_id': '1784', 'username': 'lojadaana'})
        if u.path == '/graph/oauth/access_token':
            if q.get('client_id') != 'meta-app' or q.get('client_secret') != 'meta-segredo': return self.resp(400, {'error': {'code': 1}})
            if q.get('code') == 'mgood': return self.resp(200, {'access_token': 'm-short', 'expires_in': 3600})
            if q.get('grant_type') == 'fb_exchange_token' and q.get('fb_exchange_token') in METAS: return self.resp(200, METAS[q['fb_exchange_token']])
            return self.resp(400, {'error': {'code': 190}})
        if auth == 'Bearer m-long':
            if u.path == '/graph/me': return self.resp(200, {'id': '1', 'name': 'Ana'})
            if u.path == '/graph/me/permissions': return self.resp(200, {'data': [{'permission': p, 'status': 'granted'} for p in ('instagram_basic', 'instagram_content_publish', 'pages_show_list', 'pages_manage_posts')]})
            if u.path == '/graph/me/accounts': return self.resp(200, {'data': [{'id': 'pg1', 'name': 'Página sem IG'}, {'id': 'pg2', 'name': 'Loja', 'instagram_business_account': {'id': 'ig2', 'username': 'lojadaana'}}]})
        self.resp(401, {})

    def do_PUT(self):
        n = int(self.headers.get('Content-Length', 0)); dados = self.rfile.read(n)
        if self.path == '/tt-upload': estado['tt_upload'] = (len(dados), self.headers.get('Content-Range')); return self.resp(201, {})
        if self.path == '/sessao-drive': estado['drive'].append(('bytes', len(dados))); return self.resp(200, {'id': 'arq1', 'webViewLink': 'https://drive.google.com/file/d/arq1/view'})
        self.resp(404, {})

    def do_DELETE(self):
        if self.path == '/graph/me/permissions' and self.headers.get('Authorization') == 'Bearer m-long': estado['meta_revogado'] += 1; return self.resp(200, {'success': True})
        self.resp(404, {})

    def do_POST(self):
        bruto = self.rfile.read(int(self.headers.get('Content-Length', 0))).decode()
        if self.path == '/shopee':
            a = dict(x.strip().split('=', 1) for x in self.headers.get('Authorization', '').removeprefix('SHA256 ').split(','))
            if a.get('Credential') != SHOPEE_APP or a.get('Signature') != hashlib.sha256((SHOPEE_APP + a['Timestamp'] + bruto + SHOPEE_SECRET).encode()).hexdigest():
                return self.resp(200, {'errors': [{'message': 'Invalid Signature', 'extensions': {'code': 10020}}]})
            q = json.loads(bruto)['query']
            if 'generateShortLink' in q and estado.get('falhas_link', 0) > 0:
                estado['falhas_link'] -= 1; return self.resp(200, {'errors': [{'message': 'System Error', 'extensions': {'code': 10000}}]})
            if 'generateShortLink' in q: return self.resp(200, {'data': {'generateShortLink': {'shortLink': 'https://s.shopee.com.br/arara1'}}})
            return self.resp(200, {'data': {'productOfferV2': {'nodes': [{'itemId': 1}]}}})
        f = {k: v[0] for k, v in urllib.parse.parse_qs(bruto).items()}
        if self.path == '/ig/oauth/access_token':
            if f.get('client_id') != 'ig-app' or f.get('client_secret') != 'ig-segredo' or f.get('code') != 'iggood' or f.get('redirect_uri') != PUBLIC + '/api/v1/public/integracoes/instagram/retorno':
                return self.resp(400, {'error_message': 'invalid'})
            return self.resp(200, {'data': [{'access_token': 'ig-curto', 'user_id': '1784', 'permissions': 'instagram_business_basic,instagram_business_content_publish'}]})
        if self.path == '/tt/v2/video/query/?fields=id,view_count,like_count,comment_count,share_count' and self.headers.get('Authorization') == 'Bearer tt-acc':
            ids = json.loads(bruto)['filters']['video_ids']
            return self.resp(200, {'data': {'videos': [{'id': i, 'view_count': 1234, 'like_count': 50, 'comment_count': 3, 'share_count': 2} for i in ids]}})
        if self.path == '/drive/v3/files?fields=id' and self.headers.get('Authorization', '').startswith('Bearer acc-'):
            estado['drive'].append(('pasta', json.loads(bruto)['name'])); return self.resp(200, {'id': 'pasta1'})
        if self.path.startswith('/upload/drive/v3/files?uploadType=resumable') and self.headers.get('Authorization', '').startswith('Bearer acc-'):
            m = json.loads(bruto); estado['drive'].append(('meta', m['name'], m['parents']))
            b = b''; self.send_response(200); self.send_header('Location', G + '/sessao-drive'); self.send_header('Content-Length', '0'); self.end_headers(); return
        if self.path == '/kiwify/v1/oauth/token':
            return self.resp(200, {'access_token': 'kw-acc'}) if f.get('client_id') == 'kw-id' and f.get('client_secret') == 'kw-seg' else self.resp(401, {})
        if self.path.startswith('/tt/v2/post/publish/') or self.path.startswith('/tt/v2/video/list/'):
            if self.headers.get('Authorization') != 'Bearer tt-acc': return self.resp(401, {'error': {'code': 'access_token_invalid'}})
            corpo = json.loads(bruto); ok = {'code': 'ok'}
            if self.path == '/tt/v2/post/publish/inbox/video/init/':
                if estado.get('tt_cheio'): return self.resp(403, {'error': {'code': 'spam_risk_too_many_pending_share'}})
                estado['tt_init'] = corpo['source_info']
                return self.resp(200, {'data': {'publish_id': 'v_inbox~1', 'upload_url': G + '/tt-upload'}, 'error': ok})
            if self.path == '/tt/v2/post/publish/status/fetch/': return self.resp(200, {'data': {'status': 'SEND_TO_USER_INBOX'}, 'error': ok})
            return self.resp(200, {'data': {'videos': [{'id': '7', 'title': '', 'video_description': 'meu video', 'duration': 30, 'share_url': 'https://www.tiktok.com/@a/video/7',
                                                        'cover_image_url': 'javascript:x', 'view_count': 10, 'like_count': 2, 'comment_count': 1, 'share_count': 0, 'create_time': 1797000000}]}, 'error': ok})
        if self.path == '/tt/v2/oauth/revoke/': estado['tt_revogados'].append(f.get('token')); return self.resp(200, {})
        if self.path == '/tt/v2/oauth/token/':
            if f.get('client_key') != 'tt-chave' or f.get('client_secret') != 'tt-segredo': return self.resp(401, {'error': 'invalid_client'})
            if f.get('grant_type') == 'authorization_code':
                if f.get('code') != 'ttgood' or f.get('redirect_uri') != PUBLIC + '/api/v1/public/integracoes/tiktok/retorno': return self.resp(400, {'error': 'invalid_grant'})
                return self.resp(200, {'access_token': 'tt-acc', 'refresh_token': 'tt-ref-1', 'open_id': 'oid-1', 'scope': 'user.info.basic,video.upload,video.list', 'expires_in': 86400, 'refresh_expires_in': 31536000})
            if f.get('refresh_token') == 'tt-ref-1': return self.resp(200, {'access_token': 'tt-acc', 'refresh_token': 'tt-ref-2', 'expires_in': 86400, 'refresh_expires_in': 31536000})
            if f.get('refresh_token') == 'tt-ref-2': return self.resp(200, {'access_token': 'tt-acc', 'refresh_token': 'tt-ref-2', 'expires_in': 86400})
            return self.resp(400, {'error': 'invalid_grant'})
        if self.path == '/revoke': estado['revogados'].append(f.get('token')); return self.resp(200, {})
        if f.get('client_id') != 'cliente-teste' or f.get('client_secret') != 'segredo-google-teste': return self.resp(401, {'error': 'invalid_client'})
        estado['n'] += 1
        if f.get('grant_type') == 'authorization_code':
            esperado = base64.urlsafe_b64encode(hashlib.sha256(f['code_verifier'].encode()).digest()).rstrip(b'=').decode()
            estado['trocas'].append({'redirect_uri': f['redirect_uri'], 'pkce': esperado == estado['desafio']})
            if f['code'] == 'ruim' or esperado != estado['desafio']: return self.resp(400, {'error': 'invalid_grant'})
            escopo = 'openid email' + (' https://www.googleapis.com/auth/youtube.upload' if f['code'] != 'semescopo' else '')
            if f['code'] == 'tudo': escopo += ' https://www.googleapis.com/auth/drive.file https://www.googleapis.com/auth/yt-analytics.readonly'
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
    assert 'drive.file' in q['scope'][0] and 'yt-analytics.readonly' in q['scope'][0] and '/auth/drive ' not in q['scope'][0] + ' ', 'Drive só na pasta do app'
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
    st, h = get('/api/v1/public/integracoes/google/retorno?code=x&state=' + 'z' * 43); assert st == 302 and h['Location'] == PUBLIC + '/#/integracoes?erro=expirado&provedor=google', h['Location']
    state = iniciar(ana)
    assert sql(f"select count(*) from oauth_state where state_hash='{state}'") == '0', 'o state não fica em claro'
    st, h = get(f'/api/v1/public/integracoes/google/retorno?error=access_denied&state={state}'); assert h['Location'].endswith('erro=negado&provedor=google'), h['Location']
    assert get(f'/api/v1/public/integracoes/google/retorno?code=good&state={state}')[1]['Location'].endswith('erro=expirado&provedor=google'), 'state de uso único'
    # o usuário desmarcou a permissão de postar: nada é guardado e o acesso é revogado no Google
    state = iniciar(ana); st, h = get(f'/api/v1/public/integracoes/google/retorno?code=semescopo&state={state}')
    assert h['Location'].endswith('erro=permissao&provedor=google') and sql("select count(*) from social_connection") == '0' and estado['revogados'] == ['refresh-secreto-1'], (h['Location'], estado)
    estado['revogados'].clear()
    # fluxo certo: PKCE confere, retorno para a página, refresh só cifrado
    state = iniciar(ana); st, h = get(f'/api/v1/public/integracoes/google/retorno?code=good&state={state}')
    assert st == 302 and h['Location'] == PUBLIC + '/#/integracoes?conectado=google' and h['Cache-Control'] == 'no-store' and h['Referrer-Policy'] == 'no-referrer', (st, h['Location'])
    assert estado['trocas'][-1] == {'redirect_uri': PUBLIC + '/api/v1/public/integracoes/google/retorno', 'pkce': True}, estado['trocas']
    assert sql("select conta||'/'||status from social_connection") == 'canal@exemplo.com/ATIVA'
    assert sql(f"select position('{b'refresh-secreto'.hex()}' in encode(refresh_cifrado,'hex')) from social_connection") == '0', 'refresh token cifrado em repouso'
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
    st, d, _ = http('/api/v1/me/integracoes/google', cookie=ana, method='DELETE'); assert st == 200 and d == {'desconectado': True, 'revogadoNoProvedor': True, 'revogadoNoGoogle': True}, d
    assert estado['revogados'] == ['refresh-secreto-1'] and sql("select count(*) from social_connection") == '0'
    assert http(f'/api/v1/integracoes/{uid}/google/token', bearer=True)[0] == 404
    # Google pede YouTube, Drive e Analytics num botão só; quem concedeu só o upload vê o que falta
    state = iniciar(ana); get(f'/api/v1/public/integracoes/google/retorno?code=good&state={state}')
    g = http('/api/v1/me/integracoes', cookie=ana)[1]['items'][0]
    assert g['conectado'] and g['faltando'] == ['entregar no Drive', 'ler o desempenho (YouTube Analytics)'], g
    outros(ana, bia, uid)
    print('OK: integração Google por usuário (PKCE, state único, permissão mínima, refresh cifrado, token só para o serviço, revogação)')


def outros(ana, bia, uid):
    """TikTok (sem PKCE, refresh girado), Meta (token longo, Página com Instagram), afiliados (testados antes de salvar), avisos."""
    itens = {i['provider']: i for i in http('/api/v1/me/integracoes', cookie=ana)[1]['items']}
    assert list(itens) == ['GOOGLE', 'TIKTOK', 'INSTAGRAM', 'META', 'KWAI', 'SHOPEE', 'MERCADO_LIVRE', 'MAGALU', 'AMAZON', 'HOTMART', 'KIWIFY'], list(itens)
    assert itens['TIKTOK']['configurado'] and itens['KWAI']['tipo'] == 'assistido' and itens['SHOPEE']['tipo'] == 'credencial' and 'rascunho' in itens['TIKTOK']['limite']
    assert [c['segredo'] for c in itens['SHOPEE']['campos']] == [False, True]
    # --- TikTok
    st, d, _ = http('/api/v1/me/integracoes/tiktok/iniciar', {}, cookie=ana); assert st == 200, d
    q = urllib.parse.parse_qs(urllib.parse.urlparse(d['url']).query)
    assert d['url'].startswith(G + '/tt/auth?') and q['client_key'] == ['tt-chave'] and 'video.upload' in q['scope'][0] and 'tt-segredo' not in d['url']
    st, h = get(f"/api/v1/public/integracoes/tiktok/retorno?code=ttgood&state={q['state'][0]}"); assert h['Location'] == PUBLIC + '/#/integracoes?conectado=tiktok', h['Location']
    assert get(f"/api/v1/public/integracoes/google/retorno?code=good&state={q['state'][0]}")[1]['Location'].endswith('erro=expirado&provedor=google'), 'state de um provedor não serve no outro'
    t = {i['provider']: i for i in http('/api/v1/me/integracoes', cookie=ana)[1]['items']}['TIKTOK']
    assert t['conectado'] and t['conta'] == 'Loja TT' and t['faltando'] == [], t
    st, tk, _ = http(f'/api/v1/integracoes/{uid}/tiktok/token', bearer=True); assert st == 200 and tk['accessToken'] == 'tt-acc' and tk['open_id'] == 'oid-1' and 'tt-ref' not in json.dumps(tk), tk
    assert http(f'/api/v1/integracoes/{uid}/tiktok/token', bearer=True)[0] == 200, 'o refresh girado (tt-ref-2) foi guardado'
    # --- TikTok no painel: envia um vídeo do próprio cliente para a caixa de entrada e lista os vídeos dele
    conteudo = b'video-de-teste' * 100
    projeto, aid, pkg, arquivo = (str(uuid.uuid4()) for _ in range(4))
    sql(f"insert into content_project(id,topic,status,owner_id) values('{projeto}','Video da Ana','VIDEO_APPROVED','{uid}')")
    sql(f"insert into approval_request(id,project_id,project_version,status,expires_at) values('{aid}','{projeto}',1,'APPROVED',now()+interval '1 day')")
    sql(f"""insert into production_package(id,project_id,version,approval_id,package) values('{pkg}','{projeto}',1,'{aid}','{{}}')""")
    sql(f"insert into user_file(id,user_id,project_id,package_id,tipo,bytes,sha256,caminho) values('{arquivo}','{uid}','{projeto}','{pkg}','VIDEO_FINAL',{len(conteudo)},'{'a' * 64}','{uid}/{pkg}/tt.mp4')")
    pasta = Path(A.EXTRA_ENV['ARARA_FILES_DIR']) / uid / pkg; pasta.mkdir(parents=True, exist_ok=True); (pasta / 'tt.mp4').write_bytes(conteudo)
    st, d, _ = http('/api/v1/dashboard/tiktok', cookie=ana); assert st == 200 and d['conectado'] and d['conta'] == 'Loja TT' and d['envios'] == [], d
    st, d, _ = http('/api/v1/dashboard/tiktok/enviar', {'fileId': arquivo}, cookie=ana); assert st == 200 and d['estado'] == 'NA_CAIXA' and 'caixa de entrada' in d['mensagem'], (st, d)
    n = len(conteudo); assert estado['tt_upload'] == (n, f'bytes 0-{n - 1}/{n}') and estado['tt_init']['video_size'] == n, estado
    assert http('/api/v1/dashboard/tiktok/enviar', {'fileId': arquivo}, cookie=bia)[0] in (403, 404), 'vídeo de outra pessoa'
    estado['tt_cheio'] = True
    st, d, _ = http('/api/v1/dashboard/tiktok/enviar', {'fileId': arquivo}, cookie=ana); assert st == 429 and '5 em 24 horas' in json.dumps(d, ensure_ascii=False), (st, d)
    envios = http('/api/v1/dashboard/tiktok', cookie=ana)[1]['envios']; assert [e['estado'] for e in envios] == ['FALHOU', 'NA_CAIXA'] and envios[1]['projeto'] == 'Video da Ana', envios
    st, d, _ = http('/api/v1/dashboard/tiktok/videos', cookie=ana); v = d['items'][0]
    assert st == 200 and v['titulo'] == 'meu video' and v['views'] == 10 and v['capa'] is None and v['url'].startswith('https://'), d
    sql(f"update user_file set excluido_em=now() where id='{arquivo}'")   # não entra na entrega do Drive, testada depois
    st, d, _ = http('/api/v1/me/integracoes/tiktok', cookie=ana, method='DELETE'); assert d['desconectado'] and d['revogadoNoProvedor'] and estado['tt_revogados'] == ['tt-acc'], (d, estado)
    # --- Meta: escolhe a Página que tem Instagram; o cliente pode trocar
    st, d, _ = http('/api/v1/me/integracoes/meta/iniciar', {}, cookie=ana); q = urllib.parse.parse_qs(urllib.parse.urlparse(d['url']).query)
    assert d['url'].startswith(G + '/fb/dialog?') and 'instagram_content_publish' in q['scope'][0]
    st, h = get(f"/api/v1/public/integracoes/meta/retorno?code=mgood&state={q['state'][0]}"); assert h['Location'].endswith('conectado=meta'), h['Location']
    m = {i['provider']: i for i in http('/api/v1/me/integracoes', cookie=ana)[1]['items']}['META']
    assert m['conta'] == '@lojadaana' and [p['escolhida'] for p in m['paginas']] == [False, True] and 'ler as métricas' in m['faltando'], m
    assert sql(f"select position('{b'm-long'.hex()}' in encode(refresh_cifrado,'hex')) from social_connection where provider='META'") == '0'
    st, tk, _ = http(f'/api/v1/integracoes/{uid}/meta/token', bearer=True); assert tk['pagina_id'] == 'pg2' and tk['ig_id'] == 'ig2', tk
    st, d, _ = http('/api/v1/me/integracoes/meta/pagina', {'paginaId': 'pg1'}, cookie=ana, method='PUT'); assert st == 200 and d == {'paginaId': 'pg1', 'conta': 'Página sem IG', 'instagram': False}, d
    assert http('/api/v1/me/integracoes/meta/pagina', {'paginaId': 'outra'}, cookie=ana, method='PUT')[0] == 400
    assert http('/api/v1/me/integracoes/meta/pagina', {'paginaId': 'pg1'}, cookie=bia, method='PUT')[0] == 404
    st, d, _ = http('/api/v1/me/integracoes/meta', cookie=ana, method='DELETE'); assert d['revogadoNoProvedor'] and estado['meta_revogado'] == 1
    # --- Instagram pelo login do Instagram: sem Página, token longo cifrado, renovado a cada uso
    st, d, _ = http('/api/v1/me/integracoes/instagram/iniciar', {}, cookie=ana); q = urllib.parse.parse_qs(urllib.parse.urlparse(d['url']).query)
    assert d['url'].startswith(G + '/ig/auth?') and q['client_id'] == ['ig-app'] and 'instagram_business_content_publish' in q['scope'][0] and 'client_secret' not in d['url'], d
    st, h = get(f"/api/v1/public/integracoes/instagram/retorno?code=iggood&state={q['state'][0]}"); assert h['Location'].endswith('conectado=instagram'), h['Location']
    i = {i['provider']: i for i in http('/api/v1/me/integracoes', cookie=ana)[1]['items']}['INSTAGRAM']
    assert i['conectado'] and i['conta'] == '@lojadaana', i
    assert sql(f"select position('{b'ig-long'.hex()}' in encode(refresh_cifrado,'hex')) from social_connection where provider='INSTAGRAM'") == '0'
    st, tk, _ = http(f'/api/v1/integracoes/{uid}/instagram/token', bearer=True); assert st == 200 and tk['accessToken'] == 'ig-long' and tk['ig_id'] == '1784' and tk['ig_usuario'] == 'lojadaana', tk
    st, d, _ = http('/api/v1/me/integracoes/instagram', cookie=ana, method='DELETE'); assert d['desconectado'] and not d['revogadoNoProvedor'], d
    # --- afiliados: testados antes de salvar, cifrados, cada um vê os seus
    st, d, _ = http('/api/v1/me/integracoes/shopee/credenciais', {'campos': {'appId': SHOPEE_APP, 'secret': 'X' * 32}}, cookie=ana, method='PUT')
    assert st == 400 and 'recusou' in json.dumps(d) and sql("select count(*) from credencial_cliente") == '0', (st, d)
    assert http('/api/v1/me/integracoes/shopee/credenciais', {'campos': {'appId': 'abc', 'secret': SHOPEE_SECRET}}, cookie=ana, method='PUT')[0] == 400, 'formato'
    st, d, _ = http('/api/v1/me/integracoes/shopee/credenciais', {'campos': {'appId': SHOPEE_APP, 'secret': SHOPEE_SECRET}}, cookie=ana, method='PUT')
    assert st == 200 and d['conta'] == 'AppID ' + SHOPEE_APP, (st, d)
    assert sql(f"select position('{SHOPEE_SECRET.encode().hex()}' in encode(campos_cifrados,'hex')) from credencial_cliente") == '0', 'secret cifrado'
    for prov, campos in (('mercado_livre', {'etiqueta': 'anaml'}), ('amazon', {'tag': 'loja-20'}), ('magalu', {'loja': 'anaofertas'})):
        st, d, _ = http(f'/api/v1/me/integracoes/{prov}/credenciais', {'campos': campos}, cookie=ana, method='PUT'); assert st == 200, (prov, st, d)
    assert http('/api/v1/me/integracoes/amazon/credenciais', {'campos': {'tag': 'semtraco'}}, cookie=bia, method='PUT')[0] == 400
    conv = lambda u, c=ana: http('/api/v1/me/integracoes/afiliados/converter', {'url': u}, cookie=c)[1]
    estado['falhas_link'] = 2   # o erro intermitente 10000 da Shopee é repetido sem o cliente ver
    assert conv('https://shopee.com.br/produto-i.1.2')['url'] == 'https://s.shopee.com.br/arara1'
    assert estado['falhas_link'] == 0
    assert conv('https://www.amazon.com.br/Fone-X/dp/B0ABCDEF12/ref=sr_1_1?x=1')['url'] == 'https://www.amazon.com.br/dp/B0ABCDEF12?tag=loja-20'
    ml = conv('https://produto.mercadolivre.com.br/MLB-123-fone?x=1&matt_word=velho')['url']
    assert ml.startswith('https://produto.mercadolivre.com.br/MLB-123-fone?x=1&') and 'matt_word=anaml' in ml and 'velho' not in ml and 'matt_tool=arara' in ml, ml
    assert conv('https://www.magazineluiza.com.br/fone-x/p/abc123/em/fone/')['url'] == 'https://www.magazinevoce.com.br/magazineanaofertas/fone-x/p/abc123/em/fone/'
    assert not conv('https://shopee.com.br/produto-i.1.2', bia)['convertido'], 'sem credencial fica o link original'
    assert http('/api/v1/me/integracoes/afiliados/converter', {'url': 'https://exemplo.com/x'}, cookie=ana)[0] == 400
    st, d, _ = http('/api/v1/me/integracoes/kiwify/credenciais', {'campos': {'clientId': 'kw-id', 'clientSecret': 'errado', 'accountId': 'acc-1'}}, cookie=ana, method='PUT'); assert st == 400
    st, d, _ = http('/api/v1/me/integracoes/kiwify/credenciais', {'campos': {'clientId': 'kw-id', 'clientSecret': 'kw-seg', 'accountId': 'acc-1'}}, cookie=ana, method='PUT'); assert st == 200, d
    itens = {i['provider']: i for i in http('/api/v1/me/integracoes', cookie=ana)[1]['items']}
    assert itens['SHOPEE']['conectado'] and itens['KIWIFY']['conectado'] and not itens['HOTMART']['conectado'] and 'kw-seg' not in json.dumps(itens)
    assert not {i['provider']: i for i in http('/api/v1/me/integracoes', cookie=bia)[1]['items']}['SHOPEE']['conectado']
    assert http('/api/v1/me/integracoes/shopee', cookie=ana, method='DELETE')[1] == {'desconectado': True}
    # --- avisos
    l = http('/api/v1/me/integracoes', cookie=bia)[1]; assert l['avisos'] == {'resumoWhatsapp': True, 'resumoEmail': True, 'hora': 20, 'driveEntrega': False, 'alertaRadar': True}, l['avisos']
    st, a, _ = http('/api/v1/me/integracoes/avisos', {'resumoEmail': False, 'hora': 21}, cookie=bia, method='PUT'); assert a == {'resumoWhatsapp': True, 'resumoEmail': False, 'hora': 21, 'driveEntrega': False, 'alertaRadar': True}, a
    assert http('/api/v1/me/integracoes/avisos', {'hora': 3}, cookie=bia, method='PUT')[0] == 400
    print('OK: TikTok, Meta, afiliados e avisos')
    tarefas(ana, bia, uid)


def bruto(caminho, metodo, corpo):
    h = {'Authorization': 'Bearer ' + A.TOKEN, 'X-Arara': '1', 'Content-Type': 'video/mp4'}
    try:
        with urllib.request.urlopen(urllib.request.Request(A.BASE + caminho, data=corpo, headers=h, method=metodo), timeout=30) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, e.read()


def publicacao(dono, destino, estado_, url=None, topico='Organizador de cabos', video=None):
    """Projeto aprovado + pacote + kit + publicação (linhas mínimas). Com `video`, sobe o arquivo final pela rota do serviço."""
    pid, aid, aid2, pkg, pub = (str(uuid.uuid4()) for _ in range(5))
    conteudo = video or b'video'
    sha = hashlib.sha256(conteudo).hexdigest()
    sql(f"insert into content_project(id,topic,status,owner_id) values('{pid}','{topico}','VIDEO_APPROVED','{dono}')")
    sql(f"insert into approval_request(id,project_id,project_version,status,expires_at) values('{aid}','{pid}',1,'APPROVED',now()+interval '1 day')")
    sql(f"insert into approval_request(id,project_id,project_version,status,expires_at,kind) values('{aid2}','{pid}',1,'APPROVED',now()+interval '1 day','PUBLICATION')")
    sql(f"""insert into production_package(id,project_id,version,approval_id,package) values('{pkg}','{pid}',1,'{aid}','{{"roteiro":{{"titulo":"{topico}"}}}}')""")
    sql(f"insert into package_final(package_id,sha256,bytes,local_path) values('{pkg}','{sha}',{len(conteudo)},'/tmp/x.mp4')")
    if video:
        st, b = bruto(f'/api/v1/production-packages/{pkg}/final-file?sha256={sha}', 'PUT', conteudo); assert st in (200, 201), (st, b)
    sql(f"insert into publication_kit(package_id,version,metadata,sha256,thumb_vertical,thumb_horizontal) values('{pkg}',1,'{{}}','{sha}','\\x01','\\x01')")
    u = 'NULL' if url is None else f"'{url}'"
    sql(f"""insert into publication(id,package_id,project_id,destination,mode,visibility,approval_id,state,remote_url,published_at)
           values('{pub}','{pkg}','{pid}','{destino}','LIVE','PUBLIC','{aid2}','{estado_}',{u},{'now()' if estado_ == 'PUBLISHED' else 'NULL'})""")
    return pub


def tarefas(ana, bia, uid):
    """Kwai assistido confirmado pelo dono, métricas do TikTok, entrega no Drive e resumo do dia (uma vez, só com novidade)."""
    kwai = publicacao(uid, 'KWAI', 'ASSISTED')
    st, l, _ = http('/api/v1/dashboard/publicacoes', cookie=ana); assert st == 200 and [i['estado'] for i in l['items']] == ['ASSISTED'], l
    assert http('/api/v1/dashboard/publicacoes', cookie=bia)[1]['items'] == []
    assert http(f'/api/v1/dashboard/publicacoes/{kwai}/confirmar', {'url': 'https://www.kwai.com/@ana/video/1'}, cookie=bia)[0] == 404
    assert http(f'/api/v1/dashboard/publicacoes/{kwai}/confirmar', {'url': 'https://golpe.com/x'}, cookie=ana)[0] == 400
    st, d, _ = http(f'/api/v1/dashboard/publicacoes/{kwai}/confirmar', {'url': 'https://www.kwai.com/@ana/video/1'}, cookie=ana); assert st == 200 and d['estado'] == 'PUBLISHED', d
    assert http(f'/api/v1/dashboard/publicacoes/{kwai}/confirmar', {'url': 'https://www.kwai.com/@ana/video/1'}, cookie=ana)[0] == 409
    # métricas do TikTok com o token do dono (o vídeo foi confirmado pelo link)
    st, d, _ = http('/api/v1/me/integracoes/tiktok/iniciar', {}, cookie=ana); q = urllib.parse.parse_qs(urllib.parse.urlparse(d['url']).query)
    get(f"/api/v1/public/integracoes/tiktok/retorno?code=ttgood&state={q['state'][0]}")
    publicacao(uid, 'TIKTOK', 'PUBLISHED', url='https://www.tiktok.com/@ana/video/7311000001')
    st, d, _ = http('/api/v1/integracoes/tarefas/metricas', {}, bearer=True); assert st == 200 and d['videos'] == 1, d
    assert sql("select views||'/'||likes||'/'||provedor from metrica_video") == '1234/50/TIKTOK'
    # desempenho do dono: totais da última coleta, série pelo que foi acrescentado entre coletas e vendas do período
    tt = sql("select id from publication where destination='TIKTOK'")
    sql(f"insert into metrica_video(publication_id,dia,provedor,views,likes,comentarios,compartilhamentos) values('{tt}',current_date-1,'TIKTOK',1000,40,3,1)")
    sql(f"insert into venda_afiliado(user_id,provedor,pedido_ref,produto,dia,valor,comissao,status) values('{uid}','SHOPEE','p1','Fone',current_date,100,7.5,'PAGO')")
    st, dz, _ = http('/api/v1/dashboard/desempenho?dias=30', cookie=ana); assert st == 200, (st, dz)
    assert dz['totais']['views'] == 1234 and dz['totais']['videos'] == 2 and dz['porRede'][0]['videos'] == 1 and dz['porRede'][0]['rede'] == 'TIKTOK' and dz['porVideo'][0]['novasViews'] == 234, dz
    assert sum(d['views'] for d in dz['serie']) == 234 and len(dz['serie']) == 30 and float(dz['vendas']['comissao']) == 7.5 and dz['vendas']['porLoja'][0]['loja'] == 'SHOPEE', dz
    assert http('/api/v1/dashboard/desempenho?dias=30', cookie=bia)[1]['totais']['views'] == 0, 'cada um vê só os seus'
    assert http('/api/v1/dashboard/desempenho?dias=0', cookie=ana)[0] == 400
    st, cab = get('/api/v1/dashboard/desempenho/relatorio.pdf?dias=30', {'Cookie': 'arara_sessao=' + ana, 'X-Arara': '1'})
    assert st == 200 and cab['Content-Type'].startswith('application/pdf') and 'relatorio-arara-' in cab['Content-Disposition'], (st, cab)
    assert get('/api/v1/dashboard/desempenho/relatorio.pdf')[0] in (401, 403), 'PDF só com sessão'
    assert http('/api/v1/integracoes/tarefas/metricas', {}, bearer=True)[1]['videos'] == 0, 'uma coleta por dia'
    assert http('/api/v1/integracoes/tarefas/metricas', {}, cookie=ana)[0] in (401, 403)
    assert http('/api/v1/radar/desempenho', bearer=True)[0] == 200
    # Drive: só com a permissão do Drive e a entrega ligada; cria a pasta Arara uma vez
    state = iniciar(ana); get(f'/api/v1/public/integracoes/google/retorno?code=tudo&state={state}')
    video = os.urandom(300_000)
    publicacao(uid, 'YOUTUBE_SHORTS', 'APPROVED', topico='Fone: teste/drive', video=video)
    http('/api/v1/integracoes/tarefas/drive', {}, bearer=True)
    assert estado['drive'] == [], 'sem marcar a entrega, nada sobe'
    http('/api/v1/me/integracoes/avisos', {'driveEntrega': True}, cookie=ana, method='PUT')
    http('/api/v1/integracoes/tarefas/drive', {}, bearer=True)
    assert [e[0] for e in estado['drive']] == ['pasta', 'meta', 'bytes'] and estado['drive'][1][1].startswith('Fone teste drive (') and estado['drive'][1][2] == ['pasta1'] \
        and estado['drive'][2][1] == len(video), estado['drive']
    assert sql("select status||' '||link from entrega_drive") == 'ENVIADO https://drive.google.com/file/d/arq1/view'
    http('/api/v1/integracoes/tarefas/drive', {}, bearer=True); assert len(estado['drive']) == 3, 'cada arquivo uma vez'
    # resumo do dia: hora de cada um, só com novidade, uma vez por dia
    sql(f"insert into purchase_order(id,token_hash,plan_code,email,telefone,aceite_whatsapp_em,codigo,status,valor_centavos,idem_key,aceite_termos_em) select gen_random_uuid(),repeat('a',64),code,'ana@exemplo.com','5511999998888',now(),'ARA-AAAA-BBBB','PAGO',100,gen_random_uuid(),now() from plan limit 1")
    http('/api/v1/me/integracoes/avisos', {'hora': 22}, cookie=ana, method='PUT')
    assert http('/api/v1/integracoes/tarefas/resumo?hora=21', {}, bearer=True)[1]['enviados'] == 0, 'antes da hora do cliente'
    assert http('/api/v1/integracoes/tarefas/resumo?hora=22', {}, bearer=True)[1]['enviados'] == 1, 'só a ana tem novidade'
    linhas = sql("select canal||'|'||para from email_outbox where assunto like 'Arara: seu resumo%' order by canal")
    assert linhas.split() == ['EMAIL|ana@exemplo.com', 'WHATSAPP|5511999998888'], linhas
    corpo = sql("select corpo from email_outbox where canal='EMAIL' and assunto like 'Arara: seu resumo%'")
    assert 'Publicados hoje' in corpo and 'Kwai' in corpo and '1.234 views' in corpo and 'Integrações → Avisos' in corpo, corpo
    assert http('/api/v1/integracoes/tarefas/resumo?hora=23', {}, bearer=True)[1]['enviados'] == 0, 'uma vez por dia'
    assert sql("select count(*) from resumo_enviado where canais=''") != '0', 'quem não teve novidade fica marcado sem mensagem'
    assert '+234 views novas hoje' in corpo and 'Melhor da semana' in corpo, corpo
    # relatório semanal: só no domingo, na hora do cliente, uma vez por semana
    assert http('/api/v1/integracoes/tarefas/semanal?hora=23&dia=2026-12-23', {}, bearer=True)[1]['enviados'] == 0, 'só no domingo'
    assert http('/api/v1/integracoes/tarefas/semanal?hora=21&dia=2026-12-27', {}, bearer=True)[1]['enviados'] == 0, 'antes da hora do cliente'
    assert http('/api/v1/integracoes/tarefas/semanal?hora=23&dia=2026-12-27', {}, bearer=True)[1]['enviados'] == 1, 'só a ana tem vídeos'
    linhas = sql("select canal||'|'||para from email_outbox where assunto='Arara: seu relatório da semana' order by canal")
    assert linhas.split() == ['EMAIL|ana@exemplo.com', 'WHATSAPP|5511999998888'], linhas
    corpo = sql("select corpo from email_outbox where canal='EMAIL' and assunto='Arara: seu relatório da semana'")
    assert 'Desempenho dos últimos 7 dias' in corpo and 'Baixar relatório' in corpo and 'TikTok' in corpo, corpo
    assert http('/api/v1/integracoes/tarefas/semanal?hora=23&dia=2026-12-27', {}, bearer=True)[1]['enviados'] == 0, 'uma vez por semana'
    # administrador: o resumo vai para o WhatsApp do operador, sem depender de compra com telefone
    adm = R.sessao('adm@exemplo.com', 'ADMIN'); admid = sql("select id from app_user where email='adm@exemplo.com'")
    publicacao(admid, 'IG_REELS', 'PUBLISHED', url='https://www.instagram.com/reel/abc/')
    assert http('/api/v1/integracoes/tarefas/resumo?hora=23', {}, bearer=True)[1]['enviados'] == 1
    assert sql("select para from email_outbox where canal='WHATSAPP' and assunto like 'Arara: seu resumo%' order by id desc limit 1") == '5511977776666'
    # sugestões: travadas até 10 vídeos medidos, com a frase de pouco dado
    st, sg, _ = http('/api/v1/dashboard/desempenho/sugestoes', cookie=ana); assert st == 200, sg
    assert sg['pronto'] is False and sg['minimo'] == 10 and sg['medidos'] == 1 and 'pouco dado' in sg['mensagem'] and sg['sugestoes'] == [], sg
    assert http('/api/v1/dashboard/desempenho/sugestoes', cookie=bia)[1]['medidos'] == 0
    for i in range(9):
        p_ = publicacao(uid, 'TIKTOK', 'PUBLISHED', url=f'https://www.tiktok.com/@ana/video/73110001{i}', topico=f'Video {i}')
        sql(f"insert into metrica_video(publication_id,dia,provedor,views,likes,comentarios,compartilhamentos) values('{p_}',current_date,'TIKTOK',{100 * (i + 1)},5,1,0)")
    st, sg, _ = http('/api/v1/dashboard/desempenho/sugestoes', cookie=ana)
    assert sg['pronto'] is True and sg['medidos'] == 10 and sg['padroes']['porRede'][0]['rede'] == 'TikTok' and 'primeira versão' in sg['mensagem'], sg
    # reconectar não apaga o que o login não devolve (id do Instagram do login unificado, pasta do Drive); o que o login traz, prevalece
    st, d, _ = http('/api/v1/me/integracoes/meta/iniciar', {}, cookie=ana); q1 = urllib.parse.parse_qs(urllib.parse.urlparse(d['url']).query)
    get(f"/api/v1/public/integracoes/meta/retorno?code=mgood&state={q1['state'][0]}")
    sql("""update social_connection set detalhes=detalhes||'{"drive_pasta":"pasta1","ig_usuario":"velho"}'::jsonb where provider='META'""")
    st, d, _ = http('/api/v1/me/integracoes/meta/iniciar', {}, cookie=ana); q2 = urllib.parse.parse_qs(urllib.parse.urlparse(d['url']).query)
    st, h = get(f"/api/v1/public/integracoes/meta/retorno?code=mgood&state={q2['state'][0]}"); assert h['Location'].endswith('conectado=meta'), h['Location']
    assert sql("select detalhes->>'drive_pasta' from social_connection where provider='META'") == 'pasta1', 'preserva o que o login não devolve'
    assert sql("select conta from social_connection where provider='META'") == '@velho'.replace('velho', sql("select detalhes->>'ig_usuario' from social_connection where provider='META'"))
    # elenco no painel: catálogo do sistema + o do usuário, isolamento, etapas por tipo, só quem produz conclui etapa
    st, el, _ = http('/api/v1/dashboard/elenco', cookie=ana); assert st == 200, el
    assert [a['nome'] for a in el['atores']] == ['Protagonista'] and el['atores'][0]['sistema'] is True and el['atores'][0]['status'] == 'PRONTO', el['atores']
    assert {d['slug'] for d in el['dubladores']} == {'pm_santa', 'pm_alex', 'pf_dora'} and 'garagem' in {c['slug'] for c in el['cenarios']}
    assert [t['codigo'] for t in el['tipos']] == ['3D', '2.5D', '2D', 'IA'] and len(el['tipos'][3]['etapas']) == 5
    st, novo, _ = http('/api/v1/dashboard/elenco/atores', {'nome': 'Dona Marlene', 'tipo': 'IA', 'voz': 'Dora', 'aparencia': 'senhora de avental'}, cookie=ana); assert st == 200, novo
    assert http('/api/v1/dashboard/elenco/atores', {'nome': 'dona marlene', 'tipo': '3D'}, cookie=ana)[0] == 409, 'mesmo nome (sem acento/caixa) não repete'
    assert http('/api/v1/dashboard/elenco/atores', {'nome': 'X', 'tipo': '3D'}, cookie=ana)[0] == 400
    assert http('/api/v1/dashboard/elenco/atores', {'nome': 'Fulano', 'tipo': '4D'}, cookie=ana)[0] == 400
    assert http('/api/v1/dashboard/elenco/atores', {'nome': 'Fulano', 'tipo': '3D', 'voz': 'inexistente'}, cookie=ana)[0] == 400
    ma = [a for a in http('/api/v1/dashboard/elenco', cookie=ana)[1]['atores'] if a['nome'] == 'Dona Marlene'][0]
    assert ma['status'] == 'EM_CRIACAO' and ma['etapaAtual'] == 'REFERENCIAS' and ma['voz'] == 'pf_dora' and [e['feita'] for e in ma['etapas']] == [True, False, False, True, False], ma
    assert [a['nome'] for a in http('/api/v1/dashboard/elenco', cookie=bia)[1]['atores']] == ['Protagonista'], 'ator de um usuário não aparece para outro'
    assert http(f"/api/v1/dashboard/elenco/atores/{novo['id']}/etapas/REFERENCIAS", {}, cookie=ana, method='PUT')[0] == 403, 'cliente não conclui etapa de produção'
    assert http(f"/api/v1/dashboard/elenco/atores/{novo['id']}/etapas/MODELO", {}, bearer=True, method='PUT')[0] == 400, 'etapa que o tipo não tem'
    for e in ('REFERENCIAS', 'CONSISTENCIA', 'APROVACAO'): assert http(f"/api/v1/dashboard/elenco/atores/{novo['id']}/etapas/{e}", {}, bearer=True, method='PUT')[0] == 200
    assert sql(f"select status from ator where id='{novo['id']}'") == 'PRONTO', 'todas as etapas feitas = pronto'
    assert http(f"/api/v1/dashboard/elenco/atores/{novo['id']}", cookie=bia, method='DELETE')[0] == 404
    # fila do visual 2.5D: o serviço do computador assume, envia as camadas, conclui as etapas; o dono aprova ou manda refazer
    def put_cru(path, corpo, tipo, bearer=True, cookie=None):
        h = {'Content-Type': tipo, 'X-Arara': '1'}
        if bearer: h['Authorization'] = 'Bearer ' + A.TOKEN
        if cookie: h['Cookie'] = 'arara_sessao=' + cookie
        rq = urllib.request.Request(A.BASE + path, data=corpo, headers=h, method='PUT')
        try:
            with urllib.request.urlopen(rq, timeout=15) as r: return r.status
        except urllib.error.HTTPError as e: return e.code
    png = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==')
    st, lz, _ = http('/api/v1/dashboard/elenco/atores', {'nome': 'Lampião Zumbi', 'tipo': '2.5D', 'voz': 'Dora', 'descricao': 'cangaceiro assombrado', 'aparencia': 'chapéu de couro'}, cookie=ana); assert st == 200, lz
    lid = lz['id']
    assert http('/api/v1/elenco/fila', cookie=ana)[0] == 403, 'cliente não vê a fila de produção'
    fila = http('/api/v1/elenco/fila', bearer=True)[1]['items']
    assert [f['nome'] for f in fila] == ['Lampião Zumbi'] and fila[0]['aparencia'] == 'chapéu de couro', fila
    assert http(f'/api/v1/elenco/atores/{lid}/assumir', {}, cookie=ana)[0] == 403
    st, ass, _ = http(f'/api/v1/elenco/atores/{lid}/assumir', {}, bearer=True); assert st == 200 and ass['versao'] == 1 and ass['tentativas'] == 1, ass
    assert http(f'/api/v1/elenco/atores/{lid}/assumir', {}, bearer=True)[0] == 409, 'ninguém assume duas vezes'
    assert http('/api/v1/elenco/fila', bearer=True)[1]['items'] == [], 'em produção sai da fila'
    assert http(f'/api/v1/elenco/atores/{lid}/etapa/PROFUNDIDADE', {}, bearer=True)[0] == 409, 'sem arquivos não conclui a profundidade'
    assert http(f'/api/v1/elenco/atores/{lid}/etapa/VOZ', {}, bearer=True)[0] == 400, 'só ARTE e PROFUNDIDADE'
    assert put_cru(f'/api/v1/elenco/atores/{lid}/visual/camada-01.png', png, 'image/png', bearer=False, cookie=ana) == 403
    assert put_cru(f'/api/v1/elenco/atores/{lid}/visual/camada-01.png', b'x', 'text/plain') == 415
    assert put_cru(f'/api/v1/elenco/atores/{lid}/visual/Camada%201.png', png, 'image/png') == 400, 'nome de arquivo com espaço/maiúscula'
    assert put_cru(f'/api/v1/elenco/atores/{lid}/visual/camada-01.png', b'', 'image/png') in (400, 413)
    for nome, tipo, corpo in (('camada-01.png', 'image/png', png), ('contato.png', 'image/png', png), ('previa.mp4', 'video/mp4', b'\x00\x00\x00\x18ftypmp42'), ('ator25d.json', 'application/json', b'{"camadas":[]}')):
        assert put_cru(f'/api/v1/elenco/atores/{lid}/visual/{nome}', corpo, tipo) == 200, nome
    assert http(f'/api/v1/elenco/atores/{lid}/etapa/ARTE', {}, bearer=True)[0] == 200
    antes = int(sql("select count(*) from job where kind='NOTIFY_ALERT' and dedupe_key like 'ator-revisao:%'"))
    assert http(f'/api/v1/elenco/atores/{lid}/etapa/PROFUNDIDADE', {}, bearer=True)[0] == 200
    assert int(sql("select count(*) from job where kind='NOTIFY_ALERT' and dedupe_key like 'ator-revisao:%'")) == antes + 1, 'avisa o operador que o visual espera revisão'
    lz2 = [a for a in http('/api/v1/dashboard/elenco', cookie=ana)[1]['atores'] if a['id'] == lid][0]
    assert lz2['visual']['estado'] == 'REVISAO' and 'previa.mp4' in lz2['visual']['arquivos'] and lz2['status'] == 'EM_CRIACAO', lz2
    assert http(f'/api/v1/dashboard/elenco/atores/{lid}/visual/aprovar', {}, cookie=bia)[0] == 404, 'só o dono aprova'
    rq = urllib.request.Request(A.BASE + f'/api/v1/dashboard/elenco/atores/{lid}/visual/contato.png', headers={'Cookie': 'arara_sessao=' + ana, 'X-Arara': '1'})
    with urllib.request.urlopen(rq, timeout=15) as r: assert r.status == 200 and r.headers['Content-Type'] == 'image/png' and r.read() == png
    assert http(f'/api/v1/dashboard/elenco/atores/{lid}/visual/contato.png', cookie=bia)[0] == 404, 'arquivo de ator alheio'
    assert http(f'/api/v1/dashboard/elenco/atores/{lid}/visual/refazer', {}, cookie=ana)[0] == 200, 'pode refazer em revisão'
    assert sql(f"select visual_estado||'|'||array_to_string(etapas_feitas,',') from ator where id='{lid}'") == 'AGUARDANDO|FICHA,VOZ', 'refazer volta à fila e desfaz arte e profundidade'
    st, ass, _ = http(f'/api/v1/elenco/atores/{lid}/assumir', {}, bearer=True); assert st == 200 and ass['versao'] == 2 and ass['tentativas'] == 1, ass
    assert sql(f"select count(*) from ator_arquivo where ator_id='{lid}'") == '0', 'a versão nova começa sem os arquivos antigos'
    for nome, tipo, corpo in (('contato.png', 'image/png', png), ('previa.mp4', 'video/mp4', b'\x00\x00\x00\x18ftypmp42'), ('ator25d.json', 'application/json', b'{}')):
        assert put_cru(f'/api/v1/elenco/atores/{lid}/visual/{nome}', corpo, tipo) == 200
    for e in ('ARTE', 'PROFUNDIDADE'): assert http(f'/api/v1/elenco/atores/{lid}/etapa/{e}', {}, bearer=True)[0] == 200
    assert http(f'/api/v1/dashboard/elenco/atores/{lid}/visual/aprovar', {}, cookie=ana)[0] == 200
    assert sql(f"select status||'|'||visual_estado from ator where id='{lid}'") == 'PRONTO|APROVADO', 'aprovado e com todas as etapas = pronto'
    assert http(f'/api/v1/dashboard/elenco/atores/{lid}/visual/aprovar', {}, cookie=ana)[0] == 409, 'não aprova duas vezes'
    # refazer com nota; falhas esgotam as tentativas; prazo vencido volta à fila
    assert http(f'/api/v1/dashboard/elenco/atores/{lid}/visual/refazer', {'nota': 'chapéu maior e cara de bravo'}, cookie=ana)[0] == 200
    assert sql(f"select status from ator where id='{lid}'") == 'EM_CRIACAO'
    assert http('/api/v1/elenco/fila', bearer=True)[1]['items'][0]['nota'] == 'chapéu maior e cara de bravo'
    assert http(f'/api/v1/dashboard/elenco/atores/{lid}/visual/refazer', {}, cookie=ana)[0] == 409, 'já está na fila'
    for i in (1, 2, 3):
        assert http(f'/api/v1/elenco/atores/{lid}/assumir', {}, bearer=True)[0] == 200
        st, f, _ = http(f'/api/v1/elenco/atores/{lid}/falha', {'erro': f'o desenho ficou ilegível ({i})'}, bearer=True); assert st == 200, f
        assert f['estado'] == ('FALHOU' if i == 3 else 'AGUARDANDO'), f
    assert http(f'/api/v1/elenco/atores/{lid}/assumir', {}, bearer=True)[0] == 409, 'esgotou as tentativas'
    assert int(sql("select count(*) from job where kind='NOTIFY_ALERT' and dedupe_key like 'ator-falhou:%'")) == 1, 'avisa quando desiste'
    assert http(f'/api/v1/dashboard/elenco/atores/{lid}/visual/refazer', {'nota': 'tenta de novo'}, cookie=ana)[0] == 200, 'depois de falhar dá para pedir de novo'
    assert http(f'/api/v1/elenco/atores/{lid}/assumir', {}, bearer=True)[0] == 200
    sql(f"update ator set visual_lease_ate=now()-interval '1 minute' where id='{lid}'")
    assert [f['nome'] for f in http('/api/v1/elenco/fila', bearer=True)[1]['items']] == ['Lampião Zumbi'], 'prazo vencido volta para a fila'
    assert http(f'/api/v1/elenco/atores/{lid}/assumir', {}, bearer=True)[0] == 200, 'e pode ser assumido de novo'
    assert http(f'/api/v1/dashboard/elenco/atores/{lid}', cookie=ana, method='DELETE')[0] in (200, 204)
    assert sql(f"select count(*) from ator_arquivo where ator_id='{lid}'") == '0', 'apagar o ator leva os arquivos'
    # o serviço de verdade (gerador simulado + Blender) conversando com esta API
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'producao-audiovisual'))
    from ator25d import servico as srv
    st, vv, _ = http('/api/v1/dashboard/elenco/atores', {'nome': 'Cabeça de Vento', 'tipo': '2.5D', 'voz': 'Santa', 'descricao': 'sonhador'}, cookie=ana); assert st == 200, vv
    api_srv = srv.Api(A.BASE, A.TOKEN)
    assert srv.rodada(api_srv, srv.gerador_de('simulado'), log=lambda m: None) == 1
    vz = [a for a in http('/api/v1/dashboard/elenco', cookie=ana)[1]['atores'] if a['id'] == vv['id']][0]
    assert vz['visual']['estado'] == 'REVISAO' and vz['etapaAtual'] == 'APROVACAO', vz
    assert sum(1 for n in vz['visual']['arquivos'] if n.startswith('camada-')) == 12 and {'ator25d.json', 'contato.png', 'previa.mp4'} <= set(vz['visual']['arquivos']), vz['visual']
    rq = urllib.request.Request(A.BASE + f"/api/v1/dashboard/elenco/atores/{vv['id']}/visual/previa.mp4", headers={'Cookie': 'arara_sessao=' + ana, 'X-Arara': '1'})
    with urllib.request.urlopen(rq, timeout=15) as r: assert r.headers['Content-Type'] == 'video/mp4' and r.read()[4:8] == b'ftyp'
    assert srv.rodada(api_srv, srv.gerador_de('simulado'), log=lambda m: None) == 0, 'em revisão não volta para a fila'
    assert http(f"/api/v1/dashboard/elenco/atores/{vv['id']}/visual/aprovar", {}, cookie=ana)[0] == 200
    # roteiro em modelo pelo painel: valida sem criar, aponta o que falta
    assert http('/api/v1/dashboard/roteiro/modelo', cookie=ana)[1]['modelo'].startswith('Vídeo sobre')
    st, rv, _ = http('/api/v1/dashboard/roteiro', {'texto': 'Vídeo sobre tapete\nAtores: Dona Marlene; Zé Ninguém\nVoz: Dora\nCenário: sala\nCena 1: ela tropeça'}, cookie=ana); assert st == 200, rv
    assert rv['pronto'] is False and any('Zé Ninguém' in b for b in rv['bloqueios']) and 'projetoId' not in rv and rv['cenario']['slug'] == 'sala', rv
    st, rv, _ = http('/api/v1/dashboard/roteiro', {'texto': 'Vídeo sobre tapete\nAtores: Dona Marlene\nVoz: Dora\nCenário: sala\nCena 1: ela tropeça'}, cookie=ana)
    assert rv['pronto'] is True and len(rv['avisos']) == 1 and 'Nenhuma fala entre aspas' in rv['avisos'][0] and rv['falas'] == [] and 'projetoId' not in rv, rv
    assert http('/api/v1/dashboard/roteiro', {'texto': ''}, cookie=ana)[1]['pronto'] is False
    # falas com nome do ator e aspas (marco 122): entram na ordem, com o identificador do ator; ator fora da lista e número bloqueiam
    st, rv, _ = http('/api/v1/dashboard/roteiro', {'texto': 'Vídeo sobre tapete\nAtores: Dona Marlene\nVoz: Dora\nCenário: sala\nCena 1: Marlene: "Ai, esse tapete me derruba." Dona Marlene: "Chega, vou trocar."'}, cookie=ana)
    assert rv['pronto'] is True and [f['quem'] for f in rv['falas']] == ['dona_marlene', 'dona_marlene'] and rv['falas'][0]['texto'] == 'Ai, esse tapete me derruba.', rv
    st, rv, _ = http('/api/v1/dashboard/roteiro', {'texto': 'Vídeo sobre tapete\nAtores: Dona Marlene\nVoz: Dora\nCenário: sala\nCena 1: Zé: "Oi." Marlene: "Tenho 3 tapetes."'}, cookie=ana)
    assert rv['pronto'] is False and any('Zé' in b or 'ze' in b.lower() for b in rv['bloqueios']) and any('por extenso' in b for b in rv['bloqueios']), rv
    # estilo da animação e Protagonista (3D) no roteiro em modelo (marco 122)
    base = 'Vídeo sobre tapete\nAtores: Protagonista\nVoz: Dora\nCenário: sala\n'
    st, rv, _ = http('/api/v1/dashboard/roteiro', {'texto': base + 'Cena 1: Protagonista: "Oi, tudo bem?" Protagonista: "Tchau."'}, cookie=ana)
    assert rv['pronto'] is True and rv['estilo']['slug'] == 'padrao' and rv['estilo']['motor'] == '3d_cartoon', rv
    st, rv, _ = http('/api/v1/dashboard/roteiro', {'texto': base + 'Estilo: Quiz low-poly\nCena 1: Protagonista: "Oi, tudo bem?"'}, cookie=ana)
    assert rv['pronto'] is False or rv['estilo']['motor'] == 'lowpoly_quiz', rv
    st, rv, _ = http('/api/v1/dashboard/roteiro', {'texto': base + 'Estilo: 2D papel\nCena 1: Protagonista: "Oi."'}, cookie=ana)
    assert rv['pronto'] is False and any('não serve para ator 3D' in b for b in rv['bloqueios']), rv
    st, rv, _ = http('/api/v1/dashboard/roteiro', {'texto': base + 'Estilo: inventado\nCena 1: Protagonista: "Oi."'}, cookie=ana)
    assert rv['pronto'] is False and any('Não conheço o estilo' in b for b in rv['bloqueios']), rv
    st, rv, _ = http('/api/v1/dashboard/roteiro', {'texto': 'Vídeo sobre tapete\nAtores: Protagonista; Dona Marlene\nVoz: Dora\nCenário: sala\nCena 1: Protagonista: "Oi."'}, cookie=ana)
    assert rv['pronto'] is False and any('misturar' in b for b in rv['bloqueios']), rv
    # reenvio do roteiro no mesmo projeto (marco 122): troca as falas, cancela a aprovação de roteiro pendente e abre tarefa nova
    txt1 = 'Vídeo sobre tapete\nAtores: Dona Marlene\nVoz: Dora\nCenário: sala\nCena 1: Marlene: "Ai, esse tapete me derruba." Dona Marlene: "Chega, vou trocar."'
    st, rv, _ = http('/api/v1/dashboard/roteiro', {'texto': txt1, 'criar': True}, cookie=ana); assert st == 200 and rv.get('projetoId'), rv
    proj = rv['projetoId']
    assert http(f'/api/v1/dashboard/projetos/{proj[:8]}/roteiro', {'texto': txt1}, cookie=ana)[0] == 409, 'sem produto e link ainda'
    assert http('/api/v1/dashboard/projetos/zzzzzzzz/roteiro', {'texto': txt1}, cookie=ana)[0] == 400
    assert http(f'/api/v1/dashboard/projetos/{proj[:8]}/roteiro', {'texto': txt1}, cookie=bia)[0] == 404, 'projeto de outro usuário'
    A.sql(f"UPDATE approval_request SET status='EXPIRED' WHERE project_id='{proj}' AND status='PENDING'; "
          f"INSERT INTO product_candidate(id,project_id,name,product_url,source_url) VALUES(gen_random_uuid(),'{proj}','Tapete','https://x.test/p','https://x.test/p'); "
          f"INSERT INTO affiliate_link(id,project_id,url) VALUES(gen_random_uuid(),'{proj}','https://s.test/a'); "
          f"UPDATE content_project SET status='WAITING_SCRIPT_APPROVAL' WHERE id='{proj}'; "
          f"INSERT INTO approval_request(id,project_id,project_version,status,expires_at,kind) SELECT gen_random_uuid(),'{proj}',version,'PENDING',now()+interval '1 hour','SCRIPT' FROM content_project WHERE id='{proj}'")
    txt2 = txt1.replace('Chega, vou trocar.', 'Chega, vou trocar agora mesmo.')
    st, rv, _ = http(f'/api/v1/dashboard/projetos/{proj[:8]}/roteiro', {'texto': 'Vídeo sobre tapete\nAtores: Zé Ninguém\nCena 1: Zé: "Oi."'}, cookie=ana)
    assert rv['pronto'] is False, 'roteiro com bloqueio não troca nada'
    assert A.sql(f"SELECT status FROM approval_request WHERE project_id='{proj}' AND kind='SCRIPT'") == 'PENDING'
    st, rv, _ = http(f'/api/v1/dashboard/projetos/{proj[:8]}/roteiro', {'texto': txt2}, cookie=ana)
    assert st == 200 and rv['pronto'] is True and rv['reenviado'] is True and rv['projetoId'] == proj, rv
    assert A.sql(f"SELECT status FROM approval_request WHERE project_id='{proj}' AND kind='SCRIPT'") == 'EXPIRED'
    assert A.sql(f"SELECT status FROM content_project WHERE id='{proj}'") == 'LINK_APPROVED'
    assert A.sql(f"SELECT count(*) FROM script_task WHERE project_id='{proj}'") == '1'
    assert A.sql(f"SELECT brief->>'roteiroModeloId' FROM content_project WHERE id='{proj}'") == str(rv['roteiroId'])
    st, tk, _ = http('/api/v1/script-tasks/claim', {'workerId': 'w', 'leaseSeconds': 60}, bearer=True)
    assert st == 200 and 'vou trocar agora mesmo' in json.dumps(tk['context']['roteiroModelo']['falas']), tk
    print('OK: reenvio de roteiro no mesmo projeto')
    # trocar o estilo de um projeto que já tem roteiro proposto: expira as aprovações e abre tarefa nova
    st, rp, _ = http('/api/v1/dashboard/roteiro', {'texto': base + 'Cena 1: Protagonista: "Oi, tudo bem?" Protagonista: "Tchau."', 'criar': True}, cookie=ana)
    assert rp['pronto'] is True and rp.get('projetoId'), rp
    pj = rp['projetoId']
    A.sql(f"UPDATE approval_request SET status='EXPIRED' WHERE project_id='{pj}' AND status='PENDING'; "
          f"INSERT INTO product_candidate(id,project_id,name,product_url,source_url) VALUES(gen_random_uuid(),'{pj}','Tapete','https://x.test/p','https://x.test/p'); "
          f"INSERT INTO affiliate_link(id,project_id,url) VALUES(gen_random_uuid(),'{pj}','https://s.test/a'); "
          f"UPDATE content_project SET status='WAITING_SCRIPT_APPROVAL' WHERE id='{pj}'; "
          f"INSERT INTO approval_request(id,project_id,project_version,status,expires_at,kind) SELECT gen_random_uuid(),'{pj}',version,'PENDING',now()+interval '1 hour','SCRIPT' FROM content_project WHERE id='{pj}'")
    assert http(f'/api/v1/dashboard/projetos/{pj[:8]}/estilo', {'estilo': 'inventado'}, cookie=ana)[0] == 404
    assert http(f'/api/v1/dashboard/projetos/{pj[:8]}/estilo', {'estilo': '2D papel'}, cookie=ana)[0] == 409, 'estilo 2D não serve ao Protagonista'
    assert http(f'/api/v1/dashboard/projetos/{pj[:8]}/estilo', {'estilo': 'padrao'}, cookie=bia)[0] == 404, 'projeto de outro usuário'
    st, re_, _ = http(f'/api/v1/dashboard/projetos/{pj[:8]}/estilo', {'estilo': 'Quiz low-poly'}, cookie=ana)
    assert st == 200 and re_['regenerou'] is True and re_['estilo']['motor'] == 'lowpoly_quiz', (st, re_)
    assert A.sql(f"SELECT status FROM approval_request WHERE project_id='{pj}' AND kind='SCRIPT'") == 'EXPIRED'
    assert A.sql(f"SELECT brief->>'preset' FROM content_project WHERE id='{pj}'") == re_['estilo']['slug']
    assert A.sql(f"SELECT count(*) FROM script_task WHERE project_id='{pj}'") == '1'
    print('OK: troca de estilo')
    st, ar, _ = http(f"/api/v1/elenco/atores/{vv['id']}/arquivos", bearer=True)
    assert st == 200 and 'ator25d.json' in ar['items'] and http(f"/api/v1/elenco/atores/{vv['id']}/arquivos", cookie=ana)[0] in (401, 403), ar
    assert http('/api/v1/dashboard/elenco', cookie=None)[0] in (401, 403)
    assert http('/api/v1/projects/' + str(uuid.uuid4()) + '/roteiro-modelo', bearer=True)[0] == 404 and http('/api/v1/projects/' + str(uuid.uuid4()) + '/roteiro-modelo', cookie=ana)[0] in (401, 403)
    print('OK: Kwai assistido, métricas, Drive e resumo do dia')
    # Swagger público da API aberta e dos webhooks, servido pela própria API (lista fechada de arquivos)
    with urllib.request.urlopen(A.BASE + '/api/v1/public/docs', timeout=15) as r: html = r.read().decode(); assert 'swagger-ui-bundle.js' in html and 'text/html' in r.headers['Content-Type']
    with urllib.request.urlopen(A.BASE + '/api/v1/public/docs/swagger-ui-bundle.js', timeout=15) as r: assert len(r.read()) > 1_000_000
    with urllib.request.urlopen(A.BASE + '/api/v1/open/openapi.yaml', timeout=15) as r: assert 'daily.summary:' in r.read().decode()
    for ruim in ('application.yml', 'index.html', '..%2Fapplication.yml'):
        try: urllib.request.urlopen(A.BASE + '/api/v1/public/docs/' + ruim, timeout=15); raise AssertionError(ruim)
        except urllib.error.HTTPError as e: assert e.code in (400, 404), (ruim, e.code)
    print('OK: Swagger público')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
