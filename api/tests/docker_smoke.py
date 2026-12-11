"""Smoke opt-in: Compose com nome e volume descartáveis; nunca usa o projeto arara-dev."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[2]
PROJECT = 'arara-docker-test-' + uuid.uuid4().hex[:10]
TOKEN = 'token-ficticio-para-teste-docker-mais-de-32'
SECRET = 'segredo-ficticio-de-webhook'

def free_port():
    sock = socket.socket(); sock.bind(('127.0.0.1', 0))
    port = sock.getsockname()[1]; sock.close(); return port

def request(port, path, method='GET', data=None, headers=None):
    req = urllib.request.Request(f'http://127.0.0.1:{port}{path}', data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=3) as res:
            raw=res.read(); return res.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as error:
        return error.code, None

def main():
    api_port, db_port, proxy_port = free_port(), free_port(), free_port()
    while len({api_port,db_port,proxy_port}) != 3: api_port, db_port, proxy_port = free_port(), free_port(), free_port()
    env = {key:value for key,value in os.environ.items() if not key.startswith(('ARARA_', 'POMBO_', 'COMPOSE_'))}
    env.update({'ARARA_DATABASE_PASSWORD':'banco-ficticio','ARARA_API_TOKEN':TOKEN,
                'ARARA_API_HOST_PORT':str(api_port),'ARARA_DB_HOST_PORT':str(db_port),'ARARA_CALLBACK_PROXY_PORT':str(proxy_port),
                'POMBO_WEBHOOK_SECRET':SECRET,'POMBO_TENANT_ID':'tenant-teste','POMBO_INTEGRATION_ID':'integracao-teste',
                'ARARA_POMBO_OUTBOUND_ENABLED':'false'})
    with tempfile.TemporaryDirectory(prefix='arara-docker-smoke-') as directory:
        override=Path(directory)/'override.yaml'
        override.write_text('services:\n  api:\n    image: videos-compras-afiliados-api:latest\n  callback-proxy:\n    image: videos-compras-afiliados-callback-proxy:latest\n')
        compose=['docker','compose','--env-file','/dev/null','-p',PROJECT,'-f',str(ROOT/'compose.yaml'),'-f',str(override)]
        def run(*args): return subprocess.run(compose+list(args),env=env,cwd=ROOT,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        def wait_health():
            for _ in range(120):
                try:
                    status,body=request(api_port,'/healthz')
                    if status==200 and body.get('status')=='UP': return
                except (OSError,urllib.error.URLError): pass
                time.sleep(.5)
            raise RuntimeError('API de teste não ficou saudável')
        try:
            run('--profile','callback','up','-d','--no-build','api','callback-proxy')
            wait_health()
            assert request(api_port,'/api/v1/projects/00000000-0000-0000-0000-000000000000')[0]==401
            body=json.dumps({'topic':'teste fictício'}).encode()
            auth={'Content-Type':'application/json','Authorization':'Bearer '+TOKEN}
            status,project=request(api_port,'/api/v1/projects','POST',body,auth); assert status==201
            event={'eventId':str(uuid.uuid4()),'eventType':'WEBHOOK_TEST','tenantId':'tenant-teste','integrationId':'integracao-teste'}
            body=json.dumps(event).encode(); timestamp=str(int(time.time()))
            signature=hmac.new(SECRET.encode(),timestamp.encode()+b'.'+body,hashlib.sha256).hexdigest()
            headers={'Content-Type':'application/json','X-Webhook-Id':event['eventId'],'X-Webhook-Timestamp':timestamp,'X-Signature':'sha256='+signature}
            assert request(api_port,'/api/v1/pombo/webhook','POST',body,headers)[0]==202
            for _ in range(30):
                try:
                    if request(proxy_port,'/healthz')[0]==404: break
                except (OSError,urllib.error.URLError): pass
                time.sleep(.25)
            else: raise RuntimeError('Proxy de teste não iniciou')
            assert request(proxy_port,'/api/v1/pombo/webhook','POST',body,headers)[0]==202
            assert request(proxy_port,'/api/v1/projects')[0]==404
            run('stop','postgres')
            run('restart','api')
            time.sleep(2)
            assert run('ps','-q','api').stdout.strip(), 'API encerrou enquanto banco estava parado'
            run('start','postgres'); wait_health()
            assert request(api_port,'/api/v1/projects/'+project['id'],headers=auth)[0]==200
            print('OK: Compose isolado, saúde, autenticação, proxy, callback HMAC e recuperação após banco parar e persistência após reinício da API')
        finally:
            subprocess.run(compose+['--profile','callback','down','-v','--remove-orphans'],env=env,cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

if __name__=='__main__': main()
