"""Teste opt-in dos webhooks de saída (marco 090): eventos por gatilho, assinatura, TLS verificado, repetição e desativação.

Na raiz do repositório: python3 api/tests/webhooks_lifecycle.py   (Docker, Java 21, openssl, keytool e portas 18098 a 18103 livres)
"""
import hashlib, hmac, json, os, ssl, subprocess, sys, tempfile, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auth_lifecycle as A
import radar_lifecycle as R

A.NAME = 'arara-hook-test-' + uuid.uuid4().hex[:10]
A.PORT = 18099
A.BASE = f'http://127.0.0.1:{A.PORT}'
OK_PORT, TLSERRO_PORT = 18101, 18102
PASTA = Path(tempfile.mkdtemp(prefix='arara-hook-'))
subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', PASTA / 'k.pem', '-out', PASTA / 'c.pem', '-days', '2', '-subj', '/CN=localhost',
                '-addext', 'subjectAltName=DNS:localhost'], check=True, capture_output=True)
subprocess.run(['keytool', '-importcert', '-noprompt', '-alias', 't', '-file', PASTA / 'c.pem', '-keystore', PASTA / 'ts.p12', '-storetype', 'PKCS12', '-storepass', 'changeit'], check=True, capture_output=True)
A.EXTRA_ENV = {'ARARA_WEBHOOK_PERMITIR_LOCAL': 'true', 'ARARA_WEBHOOK_POLL_MS': '1000', 'ARARA_WEBHOOK_ESPERA_S': '1',
               'JAVA_TOOL_OPTIONS': f'-Djavax.net.ssl.trustStore={PASTA}/ts.p12 -Djavax.net.ssl.trustStorePassword=changeit'}
http, sql = A.http, A.sql
BRIEF = {'produto': 'Organizador de cabos', 'uso': 'prender os cabos atrás da mesa do escritório', 'ideia': 'os cabos fazem greve', 'tom': 'caotico',
         'formato': '9:16', 'duracao': 30, 'preset': 'padrao'}
estado = {'modo': 'ok', 'recebidos': []}


class Receptor(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_POST(self):
        corpo = self.rfile.read(int(self.headers.get('Content-Length', 0))).decode()
        estado['recebidos'].append({'caminho': self.path, 'cab': dict(self.headers), 'corpo': corpo})
        codigo = {'ok': 200, 'erro': 500, '410': 410}[estado['modo']]
        self.send_response(codigo); self.send_header('Content-Length', '0'); self.end_headers()


def servidor(porta):
    srv = ThreadingHTTPServer(('127.0.0.1', porta), Receptor)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(PASTA / 'c.pem', PASTA / 'k.pem')
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def esperar(cond, seg=25):
    for _ in range(seg * 5):
        if cond(): return True
        time.sleep(.2)
    return False


def tipos(): return [json.loads(r['corpo'])['type'] for r in estado['recebidos']]


def cenario():
    s1, s2 = servidor(OK_PORT), servidor(TLSERRO_PORT)
    try: corpo()
    finally: s1.shutdown(); s2.shutdown()


def corpo():
    ana = R.sessao('ana@exemplo.com', 'USER'); bia = R.sessao('bia@exemplo.com', 'USER'); nada = R.sessao('nada@exemplo.com', 'USER')
    sql("update app_user set frentes='{VIDEO3D}' where email in ('ana@exemplo.com','bia@exemplo.com')"); sql("update app_user set frentes='{}' where email='nada@exemplo.com'")
    url = f'https://localhost:{OK_PORT}/hook?x=1'
    # cadastro: plano, evento conhecido, endereço válido, CSRF
    assert http('/api/v1/me/webhooks', {'url': url, 'eventos': ['video.ready']}, cookie=nada)[0] == 403
    assert http('/api/v1/me/webhooks', {'url': url, 'eventos': ['video.pronto']}, cookie=ana)[0] == 400
    assert http('/api/v1/me/webhooks', {'url': url, 'eventos': ['video.ready']}, cookie=ana, csrf=False)[0] == 403
    for ruim in ('ftp://exemplo.com/x', f'https://usuario:senha@localhost:{OK_PORT}/', 'https://nao-existe.invalid/x', 'isto nao e url'):
        assert http('/api/v1/me/webhooks', {'url': ruim, 'eventos': ['video.ready']}, cookie=ana)[0] == 400, ruim
    st, w, _ = http('/api/v1/me/webhooks', {'url': url, 'eventos': ['project.created', 'video.ready']}, cookie=ana); assert st == 201 and w['segredo'].startswith('whsec_'), (st, w)
    segredo, wid = w['segredo'], w['id']
    assert sql("select position('whsec_' in convert_from(segredo_cifrado,'LATIN1')) from webhook_endpoint") == '0', 'segredo cifrado em repouso'
    assert segredo not in str(http('/api/v1/me/webhooks', cookie=ana)[1]), 'o segredo só aparece na criação'
    # evento real: criar projeto dispara project.created, assinado, só com ids (nada do conteúdo privado)
    st, p, _ = http('/api/v1/dashboard/projects', BRIEF, cookie=ana); assert st == 201, (st, p)
    assert esperar(lambda: 'project.created' in tipos()), 'webhook não chegou'
    r = estado['recebidos'][0]; corpo_ = json.loads(r['corpo']); cab = {k.lower(): v for k, v in r['cab'].items()}
    assert r['caminho'] == '/hook?x=1' and corpo_['projectId'] == p['id'] and corpo_['data'] == {'status': 'DRAFT', 'origin': 'CLIENTE'}, corpo_
    assert 'Organizador' not in r['corpo'] and 'escritório' not in r['corpo'], 'nada de conteúdo privado no webhook'
    t, v1 = [x.split('=', 1)[1] for x in cab['arara-signature'].split(',')]
    assert hmac.compare_digest(v1, hmac.new(segredo.encode(), f'{t}.{r["corpo"]}'.encode(), hashlib.sha256).hexdigest()) and abs(time.time() - int(t)) < 60, 'assinatura HMAC'
    assert cab['arara-event-id'] == str(corpo_['id']) and cab['content-type'] == 'application/json' and cab['user-agent'] == 'Arara-Webhooks/1'
    # só os eventos inscritos, só do dono
    pid = p['id']; antes = len(estado['recebidos'])
    sql(f"update content_project set status='WAITING_SCRIPT_APPROVAL' where id='{pid}'")   # não inscrito
    sql(f"update content_project set status='WAITING_VIDEO_APPROVAL' where id='{pid}'")    # inscrito: video.ready
    assert esperar(lambda: 'video.ready' in tipos()) and tipos().count('video.ready') == 1 and len(estado['recebidos']) == antes + 1, tipos()
    st, pb, _ = http('/api/v1/dashboard/projects', BRIEF, cookie=bia); assert st == 201
    time.sleep(3); assert len(estado['recebidos']) == antes + 1, 'evento de outro usuário não vaza'
    # botão de teste
    assert http(f'/api/v1/me/webhooks/{wid}/teste', {}, cookie=bia)[0] == 404
    assert http(f'/api/v1/me/webhooks/{wid}/teste', {}, cookie=ana)[0] == 200 and esperar(lambda: 'webhook.test' in tipos())
    st, ent, _ = http(f'/api/v1/me/webhooks/{wid}/entregas', cookie=ana); assert {e['status'] for e in ent['items']} == {'ENVIADO'} and ent['items'][0]['httpStatus'] == 200, ent
    assert http(f'/api/v1/me/webhooks/{wid}/entregas', cookie=bia)[0] == 404
    # TLS verificado: certificado emitido para "localhost" não vale para o endereço 127.0.0.1
    st, w2, _ = http('/api/v1/me/webhooks', {'url': f'https://127.0.0.1:{TLSERRO_PORT}/', 'eventos': ['webhook.test']}, cookie=ana)
    st, w2, _ = http('/api/v1/me/webhooks', {'url': f'https://127.0.0.1:{TLSERRO_PORT}/', 'eventos': ['video.approved']}, cookie=ana); assert st == 201
    sql(f"update content_project set status='VIDEO_APPROVED' where id='{pid}'")
    assert esperar(lambda: sql(f"select count(*) from webhook_delivery where endpoint_id='{w2['id']}' and erro like 'falha de TLS%'") != '0'), 'TLS com nome errado deve falhar'
    assert http(f'/api/v1/me/webhooks/{w2["id"]}', cookie=ana, method='DELETE')[0] == 200
    # falha do receptor: repete até o limite, marca FALHOU; 5 falhas seguidas desativam o endpoint
    estado['modo'] = 'erro'
    for _ in range(5):
        sql(f"update content_project set status='DRAFT' where id='{pid}'"); sql(f"update content_project set status='WAITING_VIDEO_APPROVAL' where id='{pid}'")
    assert esperar(lambda: sql(f"select ativo from webhook_endpoint where id='{wid}'") == 'f', 90), 'desativa depois de entregas seguidas falhando'
    assert sql(f"select count(*) from webhook_delivery where endpoint_id='{wid}' and status='FALHOU' and tentativas=6 and erro='HTTP 500'") == '5'
    assert sql(f"select count(*) from webhook_delivery where endpoint_id='{wid}' and status='PENDENTE'") == '0'
    assert 'Muitas entregas' in sql(f"select desativado_motivo from webhook_endpoint where id='{wid}'")
    n = len(estado['recebidos']); sql(f"update content_project set status='DRAFT' where id='{pid}'"); sql(f"update content_project set status='WAITING_VIDEO_APPROVAL' where id='{pid}'")
    time.sleep(3); assert len(estado['recebidos']) == n and http(f'/api/v1/me/webhooks/{wid}/teste', {}, cookie=ana)[0] == 404, 'desativado não recebe'
    # reativar zera as falhas e volta a entregar
    estado['modo'] = 'ok'
    assert http(f'/api/v1/me/webhooks/{wid}', {'ativo': True}, cookie=ana, method='PATCH')[1]['ativo'] is True and sql(f"select falhas_seguidas from webhook_endpoint where id='{wid}'") == '0'
    sql(f"update content_project set status='DRAFT' where id='{pid}'"); sql(f"update content_project set status='WAITING_VIDEO_APPROVAL' where id='{pid}'")
    assert esperar(lambda: len(estado['recebidos']) > n), 'reativado volta a receber'
    # 410: o receptor pede para parar de chamar
    estado['modo'] = '410'; n = len(estado['recebidos'])
    sql(f"update content_project set status='DRAFT' where id='{pid}'"); sql(f"update content_project set status='WAITING_VIDEO_APPROVAL' where id='{pid}'")
    assert esperar(lambda: sql(f"select ativo from webhook_endpoint where id='{wid}'") == 'f') and '410' in sql(f"select desativado_motivo from webhook_endpoint where id='{wid}'")
    # edição, isolamento e limite
    assert http(f'/api/v1/me/webhooks/{wid}', {'eventos': ['*']}, cookie=ana, method='PATCH')[0] == 200 and http(f'/api/v1/me/webhooks/{wid}', {'eventos': ['x.y']}, cookie=ana, method='PATCH')[0] == 400
    assert http(f'/api/v1/me/webhooks/{wid}', {'ativo': False}, cookie=bia, method='PATCH')[0] == 404 and http(f'/api/v1/me/webhooks/{wid}', cookie=bia, method='DELETE')[0] == 404
    for i in range(9): assert http('/api/v1/me/webhooks', {'url': url + str(i), 'eventos': ['*']}, cookie=ana)[0] == 201
    assert http('/api/v1/me/webhooks', {'url': url, 'eventos': ['*']}, cookie=ana)[0] == 409
    assert http(f'/api/v1/me/webhooks/{wid}', cookie=ana, method='DELETE')[0] == 200 and sql(f"select count(*) from webhook_delivery where endpoint_id='{wid}'") == '0'
    print('OK: webhooks (gatilhos por dono, assinatura HMAC, TLS verificado, repetição, desativação, 410, isolamento e limites)')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
