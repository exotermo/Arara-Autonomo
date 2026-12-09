"""Teste de integração opt-in: PostgreSQL local + Pombo HTTP simulado, sem WhatsApp."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import subprocess
import threading
import time
import uuid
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
            response, status = {'id': str(uuid.uuid5(uuid.NAMESPACE_URL, self.headers.get('Idempotency-Key'))), 'status': 'QUEUED'}, 202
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
    for _ in range(30):
        status,notification=call('/api/v1/projects/'+project['id']+'/approvals/'+approval['approvalId']+'/notification',headers=headers,method='GET')
        if status==200 and notification['jobStatus']=='DONE': break
        time.sleep(.5)
    else: raise AssertionError('Estado de notificação não ficou disponível')
    assert notification['pomboMessageId']==str(uuid.uuid5(uuid.NAMESPACE_URL, matches[0][0]))
    assert notification['deliveryStatus']=='UNKNOWN'
    assert call('/api/v1/projects/00000000-0000-0000-0000-000000000000/approvals/'+approval['approvalId']+'/notification',headers=headers,method='GET')[0]==404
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
    from concurrent.futures import ThreadPoolExecutor
    research={'topic':'Utensílios de cozinha','observedAt':'2026-12-07T12:00:00Z','evidence':[{'source':'youtube_search','url':'https://www.youtube.com/watch?v=abc','title':'Cozinha','observedAt':'2026-12-07T12:00:00Z','windowDays':7,'viewsTotal':500,'rank':3,'publishedAt':'2026-12-01T10:00:00Z'}], 'analysis':{'model':'ceia-research/lumi-4b','decision':'REVISAR','justification':'Tema pertinente para revisão','evidenceIds':[1],'cautions':'Vendas não comprovadas'}}
    payload=json.dumps(research).encode(); ih={**headers,'Idempotency-Key':'research-test-'+project['id']}
    with ThreadPoolExecutor(max_workers=2) as executor:
        replies=list(executor.map(lambda _:call('/api/v1/research-submissions',headers=ih,body=payload),range(2)))
    assert all(code==201 for code,_ in replies), replies
    assert replies[0][1]['projectId']==replies[1][1]['projectId'] and replies[0][1]['approvalId']==replies[1][1]['approvalId'] and sorted([r[1]['replayed'] for r in replies])==[False,True]
    research_id=replies[0][1]['projectId']
    status,evidence=call('/api/v1/projects/'+research_id+'/research',headers=headers,method='GET')
    assert status==200 and evidence['evidence'][0]['viewsTotal']==500 and evidence['analysis']['decision']=='REVISAR'
    for _ in range(30):
        if any(m[0]=='arara-approval-'+replies[0][1]['approvalId'] and 'Lumi (sugestão, não aprovação)' in m[1]['text'] for m in received): break
        time.sleep(.5)
    else: raise AssertionError('Notificação com análise Lumi não chegou')
    # Uma sugestão de pesquisa percorre o mesmo callback de aprovação humana.
    approve(replies[0][1]['approvalId'],'research-approved')
    assert call('/api/v1/projects/'+research_id,headers=headers,method='GET')[1]['status']=='TOPIC_APPROVED'
    # Não permitir que outra decisão sobrescreva uma aprovação já concluída.
    event['eventId']='research-conflict-'+project['id']
    event['message']['text']='REJEITAR '+replies[0][1]['approvalId']
    raw=json.dumps(event).encode(); ts=str(int(time.time()))
    sign=hmac.new(SECRET.encode(),ts.encode()+b'.'+raw,hashlib.sha256).hexdigest()
    h={'Content-Type':'application/json','X-Webhook-Timestamp':ts,'X-Webhook-Id':event['eventId'],'X-Signature':'sha256='+sign}
    assert call('/api/v1/pombo/webhook',headers=h,body=raw)[0]==202
    assert call('/api/v1/projects/'+research_id,headers=headers,method='GET')[1]['status']=='TOPIC_APPROVED'
    # Contato não autorizado não pode decidir um projeto distinto.
    status,rejected=call('/api/v1/research-submissions',headers={**headers,'Idempotency-Key':'reject-test-'+project['id']},body=payload)
    assert status==201
    event['eventId']='unauthorized-'+project['id']; event['contact']['id']='intruso'
    event['message']['text']='REJEITAR '+rejected['approvalId']
    raw=json.dumps(event).encode(); ts=str(int(time.time()))
    sign=hmac.new(SECRET.encode(),ts.encode()+b'.'+raw,hashlib.sha256).hexdigest()
    h={'Content-Type':'application/json','X-Webhook-Timestamp':ts,'X-Webhook-Id':event['eventId'],'X-Signature':'sha256='+sign}
    assert call('/api/v1/pombo/webhook',headers=h,body=raw)[0]==403
    assert call('/api/v1/projects/'+rejected['projectId'],headers=headers,method='GET')[1]['status']=='WAITING_TOPIC_APPROVAL'
    event['contact']['id']='contato-test'; event['eventId']='reject-'+project['id']
    raw=json.dumps(event).encode(); ts=str(int(time.time()))
    sign=hmac.new(SECRET.encode(),ts.encode()+b'.'+raw,hashlib.sha256).hexdigest()
    h={'Content-Type':'application/json','X-Webhook-Timestamp':ts,'X-Webhook-Id':event['eventId'],'X-Signature':'sha256='+sign}
    assert call('/api/v1/pombo/webhook',headers=h,body=raw)[0]==202
    assert call('/api/v1/projects/'+rejected['projectId'],headers=headers,method='GET')[1]['status']=='REJECTED'
    different={**research,'topic':'Outro tema'}
    assert call('/api/v1/research-submissions',headers=ih,body=json.dumps(different).encode())[0]==409
    invalid={**research,'evidence':[{**research['evidence'][0],'url':'https://example.com/'}]}
    assert call('/api/v1/research-submissions',headers={**ih,'Idempotency-Key':'invalid-test-'+project['id']},body=json.dumps(invalid).encode())[0]==400
    if os.environ.get('ARARA_TEST_REAL_LUMI')=='1':
        import sys
        sys.path.insert(0,str(root/'worker-pesquisa'))
        from arara_pesquisa.tendencias.enviar import build_submission
        from arara_pesquisa.tendencias.lumi import analyze
        fixture=json.loads((root/'worker-pesquisa/tests/fixtures/relatorio-lumi.json').read_text())
        submission=build_submission(fixture,0)
        result=analyze(submission)
        a=result['analysis']
        submission['analysis']={'model':result['model'],'decision':a['decisao'],'justification':a['justificativa'],
                                'evidenceIds':a['evidencias'],'cautions':a['cautelas']}
        status,created=call('/api/v1/research-submissions',headers={**headers,'Idempotency-Key':'lumi-test-'+project['id']},body=json.dumps(submission).encode())
        assert status==201,(status,created)
        status,stored=call('/api/v1/projects/'+created['projectId']+'/research',headers=headers,method='GET')
        assert status==200 and stored['analysis']['model']=='ceia-research/lumi-4b'
        for _ in range(30):
            if any(m[0]=='arara-approval-'+created['approvalId'] and 'Lumi (sugestão, não aprovação)' in m[1]['text'] for m in received): break
            time.sleep(.5)
        else: raise AssertionError('Notificação com análise real não chegou')
        approve(created['approvalId'],'real-lumi-approved')
        assert call('/api/v1/projects/'+created['projectId'],headers=headers,method='GET')[1]['status']=='TOPIC_APPROVED'
        print('OK: Lumi real na CPU → evidências → PostgreSQL → aprovação simulada')
    print('OK: aprovar, rejeitar, contato não autorizado e decisão repetida; tema, produto, link e evidências; deduplicação concorrente')
finally:
    import signal
    os.killpg(process.pid,signal.SIGTERM)
    process.wait(timeout=10)
    server.shutdown()
