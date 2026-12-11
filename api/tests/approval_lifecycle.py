"""Teste opt-in: PostgreSQL descartável, API isolada e nenhum envio ao Pombo."""
import concurrent.futures
import hashlib
import hmac
import json
import os
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.request
import uuid
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

NAME='arara-expiry-test-'+uuid.uuid4().hex[:10]
TOKEN='token-ficticio-de-teste-isolado-mais-de-trinta'
SECRET='segredo-ficticio-testes'
PORT=18086
MESSAGES=[]
class FakePombo(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        body=self.rfile.read(int(self.headers.get('Content-Length','0')))
        if self.path=='/oauth/token': result={'access_token':'token-ficticio'}; status=200
        elif self.path=='/api/v1/messages': MESSAGES.append(json.loads(body)); result={'id':str(uuid.uuid5(uuid.NAMESPACE_URL, self.headers.get('Idempotency-Key')))}; status=202
        else: result={}; status=404
        encoded=json.dumps(result).encode(); self.send_response(status); self.send_header('Content-Type','application/json'); self.end_headers(); self.wfile.write(encoded)

def command(*args):
    return subprocess.run(args,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True).stdout.strip()

def api(path, body=None, headers=None, method=None):
    h={'Authorization':'Bearer '+TOKEN,'Content-Type':'application/json'}
    h.update(headers or {})
    data=None if body is None else json.dumps(body).encode()
    request=urllib.request.Request(f'http://127.0.0.1:{PORT}'+path,data=data,headers=h,method=method or ('GET' if body is None else 'POST'))
    try:
        with urllib.request.urlopen(request,timeout=5) as response:
            raw=response.read(); return response.status,json.loads(raw) if raw else None
    except urllib.error.HTTPError as error:
        return error.code,None

def sql(statement):
    return command('docker','exec',NAME,'psql','-U','arara','-d','arara','-At','-c',statement)

def expire(approval):
    identifier=str(uuid.UUID(approval))
    sql("UPDATE approval_request SET expires_at=now()-interval '1 second' WHERE id='"+identifier+"'")
    for _ in range(50):
        if sql("SELECT status FROM approval_request WHERE id='"+identifier+"'")=='EXPIRED': return
        time.sleep(.1)
    raise AssertionError('expiração automática não ocorreu')

def webhook(approval):
    event={'eventId':str(uuid.uuid4()),'eventType':'MESSAGE_RECEIVED','tenantId':'tenant','integrationId':'integration',
           'channel':{'id':'channel','type':'WHATSAPP'},'contact':{'id':'contact'},'message':{'text':'APROVAR '+approval}}
    body=json.dumps(event).encode(); stamp=str(int(time.time()))
    sig=hmac.new(SECRET.encode(),stamp.encode()+b'.'+body,hashlib.sha256).hexdigest()
    req=urllib.request.Request(f'http://127.0.0.1:{PORT}/api/v1/pombo/webhook',data=body,headers={'Content-Type':'application/json','X-Webhook-Id':event['eventId'],'X-Webhook-Timestamp':stamp,'X-Signature':'sha256='+sig})
    with urllib.request.urlopen(req,timeout=5) as response: return response.status

def run_av_worker(project_id, env):
    # Reuse Claude's episode unchanged; only adapt its scene path to the API contract.
    episode=Path('experimentos/episodio-01-cabo-curto')
    package=json.loads((episode/'pacote.json').read_text())
    package['visual']['cena']=str(episode/package['visual']['cena'])
    status,submitted=api('/api/v1/projects/'+project_id+'/script-approval',package)
    assert status==201 and webhook(submitted['approvalId'])==202
    package_id=str(uuid.UUID(submitted['id']))
    work=Path.home()/'arara-producao'/'testes-api'
    subprocess.run(['python3','producao-audiovisual/worker/worker.py','--uma-vez',
                    '--api',f'http://127.0.0.1:{PORT}','--lease','30','--trabalho',str(work),
                    '--','--teste'],env={**os.environ,'ARARA_API_TOKEN':env['ARARA_API_TOKEN']},check=True)
    directory=work/f"{package_id}-v{submitted['version']}"
    local=json.loads((directory/'resultado_enviado.json').read_text())
    stored=json.loads(sql(f"SELECT result FROM production_package WHERE id='{package_id}'"))
    assert stored==local and stored['status']=='parcial', stored.get('erros')
    assert sql(f"SELECT state FROM production_package WHERE id='{package_id}'")=='PRODUCED_PARTIAL'
    assert 'folha_teste' in stored['artefatos']
    for artifact in stored['artefatos'].values():
        path=Path(artifact['caminho']).resolve()
        assert path.is_relative_to(directory/'saida')
        assert path.stat().st_size==artifact['bytes']
        assert hashlib.sha256(path.read_bytes()).hexdigest()==artifact['sha256']
    print(f"OK: resultado persistido e {len(stored['artefatos'])} artefatos conferidos em {directory}")

def main():
    sock=socket.socket(); result=sock.connect_ex(('127.0.0.1',PORT)); sock.close()
    if result==0: raise RuntimeError('Porta de teste já está ocupada')
    process=None
    fake=ThreadingHTTPServer(('127.0.0.1',0),FakePombo)
    threading.Thread(target=fake.serve_forever,daemon=True).start()
    try:
        command('docker','run','-d','--rm','--name',NAME,'-e','POSTGRES_DB=arara','-e','POSTGRES_USER=arara','-e','POSTGRES_PASSWORD=teste-isolado','-p','127.0.0.1::5432','postgres:16.11')
        port=command('docker','port',NAME,'5432/tcp').rsplit(':',1)[1]
        for _ in range(80):
            if subprocess.run(['docker','exec',NAME,'pg_isready','-U','arara','-d','arara'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0: break
            time.sleep(.25)
        else: raise RuntimeError('PostgreSQL não iniciou')
        env=os.environ.copy(); env.update({'JAVA_HOME':'/home/xande/.sdkman/candidates/java/21.0.12-tem','ARARA_DATABASE_PASSWORD':'teste-isolado',
            'ARARA_DATABASE_URL':'jdbc:postgresql://127.0.0.1:'+port+'/arara','ARARA_API_TOKEN':TOKEN,'ARARA_PORT':str(PORT),
            'ARARA_POMBO_OUTBOUND_ENABLED':'true','ARARA_POMBO_POLL_MS':'250','POMBO_BASE_URL':'http://127.0.0.1:'+str(fake.server_port),'POMBO_CLIENT_ID':'ficticio','POMBO_CLIENT_SECRET':'ficticio','POMBO_OPERATOR_PHONE':'5511999999999','ARARA_EXPIRY_POLL_MS':'250','POMBO_WEBHOOK_SECRET':SECRET,
            'POMBO_TENANT_ID':'tenant','POMBO_INTEGRATION_ID':'integration','POMBO_CHANNEL_ID':'channel','POMBO_OPERATOR_CONTACT_ID':'contact'})
        env['PATH']=env['JAVA_HOME']+'/bin:'+env['PATH']
        process=subprocess.Popen(['/home/xande/.sdkman/candidates/maven/current/bin/mvn','-o','-q','-f','api/pom.xml','spring-boot:run'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        for _ in range(100):
            if process.poll() is not None: raise RuntimeError('API não iniciou')
            try:
                if api('/api/v1/projects/00000000-0000-0000-0000-000000000000')[0]==404: break
            except (OSError,urllib.error.URLError): pass
            time.sleep(.5)
        else: raise RuntimeError('Tempo de inicialização excedido')
        # Exercita a migração V6 sobre dados anteriores sem tocar no schema da API.
        migration=Path('api/src/main/resources/db/migration/V6__renovacao_aprovacao.sql').read_text()
        setup="""CREATE SCHEMA migration_case; SET search_path TO migration_case;
        CREATE TABLE approval_request(id uuid PRIMARY KEY,project_id uuid,kind text,status text,created_at timestamptz,expires_at timestamptz);
        CREATE TABLE audit_event(project_id uuid,event_type text);
        INSERT INTO approval_request VALUES
          ('00000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000010','TOPIC','PENDING',now()-interval '11 hours',now()+interval '13 hours'),
          ('00000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000010','PRODUCT','PENDING',now(),now()+interval '5 hours'),
          ('00000000-0000-0000-0000-000000000003','00000000-0000-0000-0000-000000000010','LINK','APPROVED',now()-interval '11 hours',now()+interval '13 hours');
        """
        check="""DO $$ BEGIN
          IF (SELECT EXTRACT(EPOCH FROM (expires_at-created_at))::int FROM approval_request WHERE id='00000000-0000-0000-0000-000000000001')<>36000 THEN RAISE EXCEPTION 'prazo antigo'; END IF;
          IF (SELECT EXTRACT(EPOCH FROM (expires_at-created_at))::int FROM approval_request WHERE id='00000000-0000-0000-0000-000000000002')<>18000 THEN RAISE EXCEPTION 'prazo menor alterado'; END IF;
          IF (SELECT EXTRACT(EPOCH FROM (expires_at-created_at))::int FROM approval_request WHERE id='00000000-0000-0000-0000-000000000003')<>86400 THEN RAISE EXCEPTION 'pedido aprovado alterado'; END IF;
          IF (SELECT count(*) FROM audit_event)<>1 THEN RAISE EXCEPTION 'auditoria'; END IF;
        END $$; DROP SCHEMA migration_case CASCADE;"""
        subprocess.run(['docker','exec','-i',NAME,'psql','-v','ON_ERROR_STOP=1','-U','arara','-d','arara'],input=setup+migration+check,text=True,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        status,project=api('/api/v1/projects',{'topic':'Cenário fictício'}); assert status==201
        pid=project['id']; status,first=api('/api/v1/projects/'+pid+'/topic-approval',{}); assert status==201
        first_id=first['approvalId']
        for _ in range(50):
            if any(first_id in message['text'] for message in MESSAGES): break
            time.sleep(.1)
        else: raise AssertionError('notificação fictícia não recebida')
        path_notification='/api/v1/projects/'+pid+'/approvals/'+first_id+'/notification'
        for _ in range(50):
            status,notification=api(path_notification)
            if status==200 and notification['jobStatus']=='DONE': break
            time.sleep(.1)
        else: raise AssertionError('estado da notificação não registrado')
        assert notification['pomboMessageId']==str(uuid.uuid5(uuid.NAMESPACE_URL,'arara-approval-'+first_id))
        assert notification['deliveryStatus']=='UNKNOWN'
        assert api('/api/v1/projects/00000000-0000-0000-0000-000000000000/approvals/'+first_id+'/notification')[0]==404
        message=next(message['text'] for message in MESSAGES if first_id in message['text'])
        assert 'Prazo:' in message and '24 horas' not in message
        assert sql("SELECT EXTRACT(EPOCH FROM (expires_at-created_at))::int FROM approval_request WHERE id='"+first_id+"'")=='36000'
        assert api('/api/v1/projects/'+pid+'/approvals/'+first_id+'/renew',{})[0]==409
        expire(first_id)
        assert webhook(first_id)==202 and api('/api/v1/projects/'+pid)[1]['status']=='WAITING_TOPIC_APPROVAL'
        path='/api/v1/projects/'+pid+'/approvals/'+first_id+'/renew'
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:api(path,{}),range(2)))
        assert all(status==201 for status,_ in results),results
        assert results[0][1]['approvalId']==results[1][1]['approvalId']
        assert sorted(r[1]['replayed'] for r in results)==[False,True]
        next_id=results[0][1]['approvalId']; assert next_id!=first_id
        assert sql("SELECT count(*) FROM audit_event WHERE project_id='"+pid+"' AND event_type='TOPIC_APPROVAL_EXPIRED'")=='1'
        assert webhook(first_id)==202 and api('/api/v1/projects/'+pid)[1]['status']=='WAITING_TOPIC_APPROVAL'
        assert webhook(next_id)==202 and api('/api/v1/projects/'+pid)[1]['status']=='TOPIC_APPROVED'
        status,product=api('/api/v1/projects/'+pid+'/candidate',{'name':'Produto fictício','productUrl':'https://example.com/p','sourceUrl':'https://example.com/s'}); assert status==201
        expire(product['approvalId']); product_path='/api/v1/projects/'+pid+'/approvals/'+product['approvalId']+'/renew'
        assert api(product_path,{})[0]==400
        status,renewed=api(product_path,{'reviewConfirmed':True}); assert status==201
        assert webhook(renewed['approvalId'])==202 and api('/api/v1/projects/'+pid)[1]['status']=='PRODUCT_APPROVED'
        replace='/api/v1/projects/'+pid+'/candidate/replace/'+renewed['approvalId']
        new_product={'name':'Substituto de teste','productUrl':'https://example.com/novo','sourceUrl':'https://example.com/novo'}
        status,replacement=api(replace,new_product); assert status==201
        assert api(replace,new_product)[0]==409
        assert sql("SELECT name FROM product_candidate WHERE superseded_approval_id='"+renewed['approvalId']+"'")=='Produto fictício'
        assert api('/api/v1/projects/'+pid+'/affiliate-link',{'url':'https://example.com/l'})[0]==409
        assert webhook(renewed['approvalId'])==202 and api('/api/v1/projects/'+pid)[1]['status']=='WAITING_PRODUCT_APPROVAL'
        assert webhook(replacement['approvalId'])==202
        assert api(replace,new_product)[0]==409
        status,context=api('/api/v1/projects/'+pid+'/affiliate-context'); assert status==200
        assert context['name']=='Substituto de teste'
        assert api('/api/v1/projects/'+pid+'/affiliate-link',{'url':'https://example.com/l','candidateId':context['candidate_id'],'projectVersion':context['project_version']-1})[0]==409
        status,link=api('/api/v1/projects/'+pid+'/affiliate-link',{'url':'https://example.com/l','candidateId':context['candidate_id'],'projectVersion':context['project_version']}); assert status==201
        assert api('/api/v1/projects/'+pid+'/affiliate-context')[0]==409
        expire(link['approvalId']); link_path='/api/v1/projects/'+pid+'/approvals/'+link['approvalId']+'/renew'
        assert api(link_path,{})[0]==400
        status,new_link=api(link_path,{'reviewConfirmed':True}); assert status==201
        assert webhook(new_link['approvalId'])==202
        script='/api/v1/projects/'+pid+'/script-approval'
        package={'versao_contrato':'0.2','roteiro':{'texto_narracao':'Texto exato.'},'visual':{'cena':'experimentos/../cena.py'}}
        assert api(script,package)[0]==400
        package['visual']['cena']='experimentos/ficticio/cena.py'
        status,submitted=api(script,package); assert status==201
        listing='/api/v1/production-packages'
        route=listing+'/'+submitted['id']
        claim={'workerId':'worker-a','leaseSeconds':1800}
        key={'Idempotency-Key':'a'}
        assert not api(listing)[1]['items']
        assert api(route+'/claim',claim,key)[0]==409
        assert webhook(submitted['approvalId'])==202
        assert api(listing)[1]['items'][0]['id']==submitted['id']
        def reserve(worker):
            return api(route+'/claim',dict(claim,workerId=worker),{'Idempotency-Key':worker})
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            claims=list(pool.map(reserve,['a','b']))
        assert sorted(status for status,_ in claims)==[200,409]
        winner=next(i for i,(status,_) in enumerate(claims) if status==200)
        first=claims[winner][1]; assert reserve(['a','b'][winner])[1]==first
        assert first['package']['roteiro']==package['roteiro']
        def expire_lease():
            sql("UPDATE production_package SET lease_until=now()-interval '1 second' WHERE id='"+submitted['id']+"'")
        assert api(route+'/heartbeat',{'leaseId':first['leaseId']})[0]==200
        expire_lease()
        assert api(route+'/heartbeat',{'leaseId':first['leaseId']})[0]==409
        assert api(listing)[1]['items']
        status,second=reserve(['a','b'][winner]); assert status==200 and second['leaseId']!=first['leaseId']
        result={'versao_contrato':'0.2','pacote_id':submitted['id'],'pacote_versao':submitted['version'],'status':'parcial','artefatos':{},'erros':[],'etapas':[]}
        def finish(lease):
            return api(route+'/result',{'leaseId':lease,'result':result},{'Idempotency-Key':'resultado'})
        assert finish(first['leaseId'])[0]==409
        final=finish(second['leaseId']); assert final==(200,{'id':submitted['id'],'status':'PRODUCED_PARTIAL'})
        assert finish(second['leaseId'])==final
        result['status']='falhou'; assert finish(second['leaseId'])[0]==409
        status,later=api(script,package); assert status==201 and later['version']>submitted['version']
        assert webhook(later['approvalId'])==202
        sql("UPDATE approval_request SET decided_at=now()-interval '11 hours' WHERE id='"+later['approvalId']+"'")
        assert not api(listing)[1]['items']
        assert api(listing+'/'+later['id']+'/claim',claim,key)[0]==409
        if os.environ.get('ARARA_TEST_REAL_AV_WORKER')=='1':
            run_av_worker(pid, env)
        print('OK: roteiro aprovado, disputa de reserva, heartbeat, recuperação, resultado idempotente e limite de início')
        print('OK: prazo de 10 horas, migração de pedidos antigos, aviso simulado, expiração auditada, renovação concorrente e revisão de produto/link')
    finally:
        if process:
            os.killpg(process.pid,signal.SIGTERM)
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: os.killpg(process.pid,signal.SIGKILL); process.wait()
        fake.shutdown(); fake.server_close()
        subprocess.run(['docker','stop',NAME],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

if __name__=='__main__': main()
