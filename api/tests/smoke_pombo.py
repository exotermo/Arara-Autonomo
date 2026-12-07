"""Teste de integração opt-in: PostgreSQL local + Pombo HTTP simulado, sem WhatsApp."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import subprocess
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = 'http://127.0.0.1:8085'
TOKEN = 'arara-token-local-de-teste-com-mais-de-trinta'
SECRET = 'segredo-local-teste'
received = []
class FakePombo(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length', '0')))
        if self.path == '/oauth/token':
            response, status = {'access_token': 'test-token'}, 200
        elif self.path == '/api/v1/messages':
            received.append((self.headers.get('Idempotency-Key'), json.loads(body)))
            response, status = {'id': 'fake-message-id', 'status': 'QUEUED'}, 202
        else:
            response, status = {}, 404
        payload=json.dumps(response).encode()
        self.send_response(status); self.send_header('Content-Type','application/json'); self.end_headers(); self.wfile.write(payload)

def call(path, *, body=None, headers=None, method='POST'):
    request=urllib.request.Request(BASE+path, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(request,timeout=3) as result:
            payload=result.read()
            return result.status, json.loads(payload) if payload else None
    except urllib.error.HTTPError as exc:
        return exc.code, None

root=Path(__file__).resolve().parents[2]
server=ThreadingHTTPServer(('127.0.0.1',18090),FakePombo)
threading.Thread(target=server.serve_forever,daemon=True).start()
env=os.environ.copy()
env.update({'JAVA_HOME':'/home/xande/.sdkman/candidates/java/21.0.12-tem',
            'ARARA_DATABASE_PASSWORD':'arara_dev_teste_unico', 'ARARA_API_TOKEN':TOKEN,
            'ARARA_POMBO_OUTBOUND_ENABLED':'true','ARARA_POMBO_POLL_MS':'500',
            'POMBO_BASE_URL':'http://127.0.0.1:18090','POMBO_CLIENT_ID':'fake','POMBO_CLIENT_SECRET':'fake',
            'POMBO_CHANNEL_ID':'canal-test','POMBO_OPERATOR_PHONE':'5511999999999',
            'POMBO_WEBHOOK_SECRET':SECRET,'POMBO_TENANT_ID':'tenant-test',
            'POMBO_INTEGRATION_ID':'integracao-test','POMBO_OPERATOR_CONTACT_ID':'contato-test'})
env['PATH']=env['JAVA_HOME']+'/bin:'+env['PATH']
process=subprocess.Popen(['mvn','-o','-f','api/pom.xml','spring-boot:run'],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
try:
    headers={'Authorization':'Bearer '+TOKEN,'Content-Type':'application/json'}
    for _ in range(60):
        try:
            status,_=call('/api/v1/projects/00000000-0000-0000-0000-000000000000',headers=headers,method='GET')
            if status==404: break
        except (OSError,urllib.error.URLError): pass
        time.sleep(.5)
    else: raise RuntimeError('API não iniciou')
    status,project=call('/api/v1/projects',headers=headers,body=json.dumps({'topic':'Pombo simulado'}).encode())
    assert status==201
    status,approval=call('/api/v1/projects/'+project['id']+'/topic-approval',headers=headers,body=b'')
    assert status==201
    for _ in range(30):
        matches=[m for m in received if m[0]=='arara-approval-'+approval['approvalId']]
        if matches: break
        time.sleep(.5)
    else: raise AssertionError('Notificação não chegou ao Pombo simulado')
    assert 'Pombo simulado' in matches[0][1]['text']
    event={'eventId':'fake-'+project['id'],'eventType':'MESSAGE_RECEIVED','tenantId':'tenant-test','integrationId':'integracao-test','channel':{'id':'canal-test','type':'WHATSAPP'},'contact':{'id':'contato-test'},'message':{'text':'APROVAR '+approval['approvalId']}}
    body=json.dumps(event).encode(); timestamp=str(int(time.time()))
    signature=hmac.new(SECRET.encode(),timestamp.encode()+b'.'+body,hashlib.sha256).hexdigest()
    webhook={'Content-Type':'application/json','X-Webhook-Timestamp':timestamp,'X-Webhook-Id':'fake-'+project['id'],'X-Signature':'sha256='+signature}
    assert call('/api/v1/pombo/webhook',headers=webhook,body=body)[0]==202
    assert call('/api/v1/pombo/webhook',headers=webhook,body=body)[0]==202
    assert call('/api/v1/projects/'+project['id'],headers=headers,method='GET')[1]['status']=='TOPIC_APPROVED'
    candidate={'name':'Pano de teste','productUrl':'https://example.com/produto','priceText':'R$ 19,90','availabilityText':'Em estoque','sourceUrl':'https://example.com/ofertas'}
    assert call('/api/v1/projects/'+project['id']+'/affiliate-link',headers=headers,body=json.dumps({'url':'https://example.com/afiliado'}).encode())[0]==409
    status,product=call('/api/v1/projects/'+project['id']+'/candidate',headers=headers,body=json.dumps(candidate).encode())
    assert status==201 and product['kind']=='PRODUCT'
    def approve(approval_id, label):
        event['eventId']=label+'-'+project['id']
        event['message']['text']='APROVAR '+approval_id
        raw=json.dumps(event).encode(); ts=str(int(time.time()))
        sign=hmac.new(SECRET.encode(),ts.encode()+b'.'+raw,hashlib.sha256).hexdigest()
        h={'Content-Type':'application/json','X-Webhook-Timestamp':ts,'X-Webhook-Id':label+'-'+project['id'],'X-Signature':'sha256='+sign}
        assert call('/api/v1/pombo/webhook',headers=h,body=raw)[0]==202
    for _ in range(30):
        if any(m[0]=='arara-approval-'+product['approvalId'] and 'Pano de teste' in m[1]['text'] for m in received): break
        time.sleep(.5)
    else: raise AssertionError('Notificação de produto não chegou')
    approve(product['approvalId'],'product')
    assert call('/api/v1/projects/'+project['id'],headers=headers,method='GET')[1]['status']=='PRODUCT_APPROVED'
    status,link=call('/api/v1/projects/'+project['id']+'/affiliate-link',headers=headers,body=json.dumps({'url':'https://example.com/afiliado'}).encode())
    assert status==201 and link['kind']=='LINK'
    for _ in range(30):
        if any(m[0]=='arara-approval-'+link['approvalId'] and 'https://example.com/afiliado' in m[1]['text'] for m in received): break
        time.sleep(.5)
    else: raise AssertionError('Notificação do link não chegou')
    approve(link['approvalId'],'link')
    assert call('/api/v1/projects/'+project['id'],headers=headers,method='GET')[1]['status']=='LINK_APPROVED'
    print('OK: tema, produto, link, bloqueio por etapa, Pombo simulado e replay idempotente')
finally:
    import signal
    os.killpg(process.pid,signal.SIGTERM)
    process.wait(timeout=10)
    server.shutdown()
