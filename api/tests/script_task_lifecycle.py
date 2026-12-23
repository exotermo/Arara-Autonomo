"""Teste opt-in da etapa de roteiro: PostgreSQL descartável, API isolada, Pombo e Lumi simulados.

Na raiz do repositório: python3 api/tests/script_task_lifecycle.py   (Docker, Java 21 e porta 18087 livre)
Nada vai ao WhatsApp nem ao banco arara-dev; o contêiner é removido no fim.
"""
import concurrent.futures
import copy
import hashlib
import hmac
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / 'worker-pesquisa'))
from arara_pesquisa.roteiro import proposta as P  # noqa: E402

NAME = 'arara-roteiro-test-' + uuid.uuid4().hex[:10]
TOKEN = 'token-ficticio-de-teste-isolado-mais-de-trinta'
LUMI_TOKEN = 'lumi-ficticio-de-teste-isolado-mais-de-trinta'
SECRET = 'segredo-ficticio-testes'
PORT = 18087
MESSAGES = []
LUMI = {'modo': 'valida', 'chamadas': 0}
TEXTO = ('Três cabos, um carregador e uma extensão viraram um ninho de cobra embaixo da mesa. '
         'O Chupa-Cabra de Osasco puxou o fone e derrubou o monitor inteiro, caralho! '
         'Solução: uma fita organizadora de cabos. Agora cada fio tem seu lugar, e a mesa parece de escritório de revista.')
VALIDA = {   # formato v2 (contrato 0.3): narrador e personagem, ação e mostra_produto por fala
    'titulo': 'Ninho de cabos', 'apelido': 'Chupa-Cabra de Osasco', 'cenario': 'escritorio',
    'premissa': 'Os cabos embaixo da mesa viram um ninho e derrubam tudo; a fita organizadora resolve.',
    'produto_visual': 'Rolo de fita de velcro preta que abraça vários cabos juntos.',
    'falas': [{'quem': 'narrador', 'texto': 'Três cabos, um carregador e uma extensão viraram um ninho de cobra embaixo da mesa.', 'acao': 'Close nos cabos embolados.', 'mostra_produto': False},
              {'quem': 'narrador', 'texto': 'O Chupa-Cabra de Osasco puxou o fone e derrubou o monitor inteiro, caralho!', 'acao': 'Ele puxa o fone e o monitor cai.', 'mostra_produto': False},
              {'quem': 'personagem', 'texto': 'Solução: uma fita organizadora de cabos.', 'acao': 'Mostra a fita e enrola os cabos.', 'mostra_produto': True},
              {'quem': 'personagem', 'texto': 'Agora cada fio tem seu lugar, e a mesa parece de escritório de revista.', 'acao': 'Mesa arrumada.', 'mostra_produto': False}],
    'referencias': ['mesa', 'monitor'],
    'afirmacoes': [{'texto': 'Prende vários cabos juntos', 'fontes': [1]}],
    'censura': ['caralho'], 'ressalvas': [],
}


class FakePombo(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length', '0')))
        if self.path == '/oauth/token': result, status = {'access_token': 'token-ficticio'}, 200
        elif self.path == '/api/v1/messages':
            MESSAGES.append(json.loads(body)); status = 202
            result = {'id': str(uuid.uuid5(uuid.NAMESPACE_URL, self.headers.get('Idempotency-Key')))}
        else: result, status = {}, 404
        self.send_response(status); self.send_header('Content-Type', 'application/json'); self.end_headers()
        self.wfile.write(json.dumps(result).encode())


class FakeLumi(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_POST(self):
        pedido = json.loads(self.rfile.read(int(self.headers.get('Content-Length', '0'))) or b'{}')
        LUMI['chamadas'] += 1
        assert self.headers.get('Authorization') == 'Bearer ' + LUMI_TOKEN
        revisor = 'revisor' in str((pedido.get('messages') or [{}])[0].get('content', '')).lower()[:400]
        if revisor and LUMI['modo'] == 'valida':       # revisor de coerência (nota direta)
            content = json.dumps({'nota': 5, 'motivo': 'coerente'}, ensure_ascii=False)
        else:
            content = json.dumps(VALIDA, ensure_ascii=False) if LUMI['modo'] == 'valida' else 'isto não é json'
        body = json.dumps({'choices': [{'message': {'content': content}}]}).encode()
        self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(body)


def command(*args):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True).stdout.strip()

def sql(statement):
    return command('docker', 'exec', NAME, 'psql', '-U', 'arara', '-d', 'arara', '-At', '-c', statement)

def api(path, body=None, headers=None, method=None):
    h = {'Authorization': 'Bearer ' + TOKEN, 'Content-Type': 'application/json'}; h.update(headers or {})
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(f'http://127.0.0.1:{PORT}' + path, data=data, headers=h, method=method or ('GET' if body is None else 'POST'))
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            raw = r.read()
            if r.headers.get_content_type().startswith('image/'): return r.status, raw
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try: return e.code, json.loads(raw) if raw else None
        except ValueError: return e.code, None

def webhook(action, approval):
    event = {'eventId': str(uuid.uuid4()), 'eventType': 'MESSAGE_RECEIVED', 'tenantId': 'tenant', 'integrationId': 'integration',
             'channel': {'id': 'channel', 'type': 'WHATSAPP'}, 'contact': {'id': 'contact'}, 'message': {'text': f'{action} {approval}'}}
    body = json.dumps(event).encode(); stamp = str(int(time.time()))
    sig = hmac.new(SECRET.encode(), stamp.encode() + b'.' + body, hashlib.sha256).hexdigest()
    req = urllib.request.Request(f'http://127.0.0.1:{PORT}/api/v1/pombo/webhook', data=body, headers={
        'Content-Type': 'application/json', 'X-Webhook-Id': event['eventId'], 'X-Webhook-Timestamp': stamp, 'X-Signature': 'sha256=' + sig})
    with urllib.request.urlopen(req, timeout=5) as r: return r.status

def project_status(pid):
    return api('/api/v1/projects/' + pid)[1]['status']

def link_approved_project(topic, preset=None):
    """Tema, produto e link aprovados pelo callback simulado; devolve o projeto. Com preset, o projeto nasce pelo
    assistente do painel (brief com o preset de animação) em vez de POST /projects."""
    if preset:
        brief = {'produto': topic, 'uso': 'prender os cabos atrás da TV da sala', 'ideia': 'os cabos fazem greve',
                 'tom': 'caotico', 'formato': '9:16', 'duracao': 30, 'preset': preset}
        status, project = api('/api/v1/dashboard/projects', brief)
    else:
        status, project = api('/api/v1/projects', {'topic': topic})
    assert status == 201, project
    pid = project['id']
    assert webhook('APROVAR', api(f'/api/v1/projects/{pid}/topic-approval', {})[1]['approvalId']) == 202
    status, cand = api(f'/api/v1/projects/{pid}/candidate', {'name': 'Fita organizadora de cabos', 'productUrl': 'https://example.com/p', 'sourceUrl': 'https://example.com/s'})
    assert status == 201 and webhook('APROVAR', cand['approvalId']) == 202
    status, link = api(f'/api/v1/projects/{pid}/affiliate-link', {'url': 'https://example.com/l'})
    assert status == 201 and webhook('APROVAR', link['approvalId']) == 202
    assert project_status(pid) == 'LINK_APPROVED'
    return pid

def tasks(pid):
    return api(f'/api/v1/projects/{pid}/script-tasks')[1]['tasks']

def run_agent(lumi_url, lumi_token=LUMI_TOKEN, timeout=120):
    env = {**os.environ, 'PYTHONPATH': str(RAIZ / 'worker-pesquisa'), 'ARARA_API_URL': f'http://127.0.0.1:{PORT}',
           'ARARA_API_TOKEN': TOKEN, 'LUMI_URL': lumi_url, 'LUMI_API_TOKEN': lumi_token, 'ROTEIRO_WORKER_ID': 'agente-teste',
           'ROTEIRO_ESCRITOR': 'lumi', 'ROTEIRO_REVISOR': 'lumi'}   # o teste simula o Lumi (o padrão é o Claude)
    r = subprocess.run([sys.executable, '-m', 'arara_pesquisa.roteiro', '--uma-vez', '--lease', '300'], cwd=RAIZ, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout)
    return r.returncode, r.stdout

def claim(worker):
    return api('/api/v1/script-tasks/claim', {'workerId': worker, 'leaseSeconds': 120})

def package_for(task):
    proposal = P.validar(copy.deepcopy(VALIDA), task['context'], RECURSOS)
    return P.montar_pacote(proposal, task, RECURSOS, '2026-12-11T12:00:00+00:00')

def propose(task, package, key=None):
    return api(f"/api/v1/script-tasks/{task['taskId']}/proposal", {'leaseId': task['leaseId'], 'package': package},
               {'Idempotency-Key': key or f"proposal-{task['taskId']}-{task['leaseId']}"})

def ready_now(task_id):
    sql(f"UPDATE script_task SET available_at=now() WHERE id='{uuid.UUID(task_id)}'")

def count(statement):
    return int(sql(statement))

RECURSOS = P.carregar_recursos()


def scenario_agent(lumi_port):
    """Projeto A: tarefa nasce com o link, Lumi desligado, resposta inválida, geração, aprovação e cena."""
    pid = link_approved_project('Cabos embolados na mesa')
    [task] = tasks(pid); tid = task['id']
    assert task['effective_status'] == 'PENDING' and task['created_by'] == 'pombo'
    assert api(f'/api/v1/projects/{pid}/script-tasks', {})[0:2] == (200, {'taskId': tid, 'status': 'PENDING', 'projectVersion': task['project_version'], 'replayed': True})
    closed = socket.socket(); closed.bind(('127.0.0.1', 0)); dead = closed.getsockname()[1]; closed.close()
    code, out = run_agent(f'http://127.0.0.1:{dead}')
    assert code == 2 and 'LUMI_INDISPONIVEL' in out, out
    t = api(f'/api/v1/script-tasks/{tid}')[1]
    assert t['stored_status'] == 'PENDING' and t['attempts'] == 1 and t['last_error_code'] == 'LUMI_INDISPONIVEL'
    code, out = run_agent(f'http://127.0.0.1:{lumi_port}')
    assert code == 0 and 'Nenhuma tarefa' in out, 'backoff deveria segurar a tarefa: ' + out
    ready_now(tid); LUMI['modo'] = 'invalida'; LUMI['chamadas'] = 0
    code, out = run_agent(f'http://127.0.0.1:{lumi_port}')
    assert code == 2 and 'LUMI_RESPOSTA_INVALIDA' in out and LUMI['chamadas'] == 3, out
    assert count(f"SELECT count(*) FROM approval_request WHERE project_id='{pid}' AND kind='SCRIPT'") == 0
    ready_now(tid); LUMI['modo'] = 'valida'
    code, out = run_agent(f'http://127.0.0.1:{lumi_port}')
    assert code == 0 and 'Proposta enviada' in out, out
    t = api(f'/api/v1/script-tasks/{tid}')[1]
    assert t['effective_status'] == 'WAITING_SCRIPT_APPROVAL' and t['scene_status'] == 'NEEDS_SCENE' and t['attempts'] == 3
    approval = t['approval_id']; package_id = t['package_id']
    for _ in range(50):
        message = next((m['text'] for m in MESSAGES if approval in m['text']), None)
        if message: break
        time.sleep(.1)
    else: raise AssertionError('pedido SCRIPT não chegou ao Pombo simulado')
    assert all(f['texto'] in message for f in VALIDA['falas']) and 'o Chupa-Cabra de Osasco' in message and 'escritorio' in message, message
    assert 'escrita pelo Claude' in message and 'APROVAR ' + approval in message, message
    stored = json.loads(sql(f"SELECT package FROM production_package WHERE id='{package_id}'"))
    assert stored['produto']['afirmacoes'][0]['fontes'] == ['https://example.com/p']
    # Só o callback autorizado aprova; a API de tarefas não tem rota de decisão.
    assert webhook('APROVAR', approval) == 202 and project_status(pid) == 'SCRIPT_APPROVED'
    assert api(f'/api/v1/script-tasks/{tid}')[1]['effective_status'] == 'SCRIPT_APPROVED'
    listing = '/api/v1/production-packages'
    assert not api(listing)[1]['items']  # cena pendente: o worker audiovisual ainda não vê
    pending = api(listing + '?status=NEEDS_SCENE')[1]['items']
    assert [i['id'] for i in pending] == [package_id] and pending[0]['scene'] == f'experimentos/roteiros/{tid}/cena.py'
    route = f'{listing}/{package_id}'
    assert api(route + '/claim', {'workerId': 'av', 'leaseSeconds': 600}, {'Idempotency-Key': 'av-1'})[0] == 409
    view = api(route)[1]
    assert view['approvalStatus'] == 'APPROVED' and view['sceneStatus'] == 'NEEDS_SCENE' and view['current'] is True
    assert view['package']['roteiro']['texto_narracao'] == TEXTO
    assert api(route + '/scene', {'path': 'experimentos/outra/cena.py', 'sha256': 'a' * 64})[0] == 400
    scene = {'path': f'experimentos/roteiros/{tid}/cena.py', 'sha256': 'b' * 64}
    assert api(route + '/scene', scene) == (200, {'id': package_id, 'sceneStatus': 'READY', 'replayed': False})
    assert api(route + '/scene', scene)[1]['replayed'] is True
    assert api(route + '/scene', dict(scene, sha256='c' * 64))[0] == 409
    assert [i['id'] for i in api(listing)[1]['items']] == [package_id]
    status, claimed = api(route + '/claim', {'workerId': 'av', 'leaseSeconds': 600}, {'Idempotency-Key': 'av-1'})
    assert status == 200 and claimed['package']['visual']['cena_sha256'] == 'b' * 64
    assert claimed['package']['roteiro']['apelido'] == {'nome': 'Chupa-Cabra de Osasco', 'artigo': 'o'}
    print('OK: link aprovado → tarefa → Lumi desligado → resposta inválida → proposta → WhatsApp simulado → aprovação → cena → worker')


def scenario_consistency():
    """Projeto B: concorrência, lease vencido, produto trocado, repetição após resposta perdida, falha e rejeição."""
    pid = link_approved_project('Fone embolado')
    [task] = tasks(pid); tid = task['id']
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        results = list(pool.map(claim, ['w1', 'w2']))
    assert sorted(s for s, _ in results) == [200, 204], results
    first = next(b for s, b in results if s == 200)
    assert first['taskId'] == tid and first['context']['scenePath'] == f'experimentos/roteiros/{tid}/cena.py'
    assert [s['id'] for s in first['context']['sources']] == [1, 2]
    sql(f"UPDATE script_task SET lease_until=now()-interval '1 second' WHERE id='{tid}'")
    status, second = claim('w2'); assert status == 200 and second['leaseId'] != first['leaseId'] and second['attempt'] == 2
    assert propose(first, package_for(first))[0] == 409  # lease antigo não envia nada
    assert api(f'/api/v1/script-tasks/{tid}/heartbeat', {'leaseId': first['leaseId']})[0] == 409
    assert api(f'/api/v1/script-tasks/{tid}/heartbeat', {'leaseId': second['leaseId']})[0] == 200
    # Produto trocado durante a geração (como a substituição faz: novo candidato e nova versão).
    old = sql(f"SELECT id FROM product_candidate WHERE project_id='{pid}'")
    approval = sql(f"SELECT id FROM approval_request WHERE project_id='{pid}' AND kind='PRODUCT'")
    sql(f"UPDATE product_candidate SET superseded_approval_id='{approval}' WHERE id='{old}'; "
        f"INSERT INTO product_candidate(id,project_id,name,product_url,source_url) VALUES('{uuid.uuid4()}','{pid}','Fita organizadora de cabos 2','https://example.com/o','https://example.com/o'); "
        f"UPDATE content_project SET version=version+1 WHERE id='{pid}'")
    status, body = propose(second, package_for(second))
    assert status == 409 and body['status'] == 'SUPERSEDED', (status, body)
    assert api(f'/api/v1/script-tasks/{tid}')[1]['stored_status'] == 'SUPERSEDED'
    assert count(f"SELECT count(*) FROM approval_request WHERE project_id='{pid}' AND kind='SCRIPT'") == 0
    assert project_status(pid) == 'LINK_APPROVED'
    status, created = api(f'/api/v1/projects/{pid}/script-tasks', {}); assert status == 201 and created['taskId'] != tid
    status, task = claim('w1'); assert status == 200 and task['taskId'] == created['taskId']
    assert task['context']['product']['name'] == 'Fita organizadora de cabos 2'
    package = package_for(task)
    package['produto']['afirmacoes'][0]['fontes'] = ['https://example.com/p']  # fonte do produto antigo
    assert propose(task, package)[0] == 400
    package = package_for(task)
    bad = copy.deepcopy(package); bad['roteiro']['texto_narracao'] = TEXTO.replace('Três', '3')
    assert propose(task, bad)[0] == 400
    status, sent = propose(task, package); assert status == 201 and not sent['replayed']
    again = propose(task, package)  # resposta perdida: mesma chave e mesmo corpo
    assert again[0] == 200 and again[1]['approvalId'] == sent['approvalId'] and again[1]['replayed'] is True
    changed = copy.deepcopy(package); changed['roteiro']['titulo'] = 'Outro título'
    assert propose(task, changed)[0] == 409
    assert count(f"SELECT count(*) FROM approval_request WHERE project_id='{pid}' AND kind='SCRIPT'") == 1
    assert count(f"SELECT count(*) FROM job WHERE dedupe_key='approval:{sent['approvalId']}'") == 1
    assert claim('w3')[0] == 204  # SUBMITTED não volta para a fila
    assert webhook('REJEITAR', sent['approvalId']) == 202 and project_status(pid) == 'REJECTED'
    view = api(f"/api/v1/script-tasks/{created['taskId']}")[1]
    assert view['effective_status'] == 'SCRIPT_REJECTED' and view['package_state'] == 'AVAILABLE'
    assert api(f'/api/v1/projects/{pid}/script-tasks', {})[0] == 409
    print('OK: concorrência, lease vencido, produto trocado, fonte fora da base, repetição idempotente e rejeição consultável')


def scenario_expiry_and_failure():
    """Projeto C: falhas esgotadas, recuperação pelo operador, vencimento e nova geração."""
    pid = link_approved_project('Carregador longe da cama')
    [task] = tasks(pid); tid = task['id']
    sql(f"UPDATE script_task SET max_attempts=1 WHERE id='{tid}'")
    status, t = claim('w'); assert status == 200
    status, body = api(f'/api/v1/script-tasks/{tid}/failure', {'leaseId': t['leaseId'], 'code': 'LUMI_INDISPONIVEL', 'message': 'fora\x07', 'retryable': True})
    assert status == 200 and body['status'] == 'FAILED'
    assert claim('w')[0] == 204
    assert api(f'/api/v1/script-tasks/{tid}/retry', {})[1] == {'taskId': tid, 'status': 'PENDING'}
    assert api(f'/api/v1/script-tasks/{tid}/retry', {})[0] == 409
    status, t = claim('w'); assert status == 200 and t['attempt'] == 1
    status, sent = propose(t, package_for(t)); assert status == 201
    sql(f"UPDATE approval_request SET expires_at=now()-interval '1 second' WHERE id='{sent['approvalId']}'")
    assert api(f'/api/v1/script-tasks/{tid}')[1]['effective_status'] == 'SCRIPT_EXPIRED'
    assert webhook('APROVAR', sent['approvalId']) == 202 and project_status(pid) == 'WAITING_SCRIPT_APPROVAL'
    status, created = api(f'/api/v1/projects/{pid}/script-tasks', {})
    assert status == 201 and created['projectVersion'] == sent['version']
    status, t2 = claim('w'); assert status == 200 and t2['taskId'] == created['taskId']
    status, sent2 = propose(t2, package_for(t2)); assert status == 201 and sent2['version'] == sent['version'] + 1
    assert webhook('APROVAR', sent['approvalId']) == 202 and project_status(pid) == 'WAITING_SCRIPT_APPROVAL'
    assert webhook('APROVAR', sent2['approvalId']) == 202 and project_status(pid) == 'SCRIPT_APPROVED'
    statuses = sql(f"SELECT string_agg(status,',' ORDER BY created_at) FROM approval_request WHERE project_id='{pid}' AND kind='SCRIPT'")
    assert statuses == 'EXPIRED,APPROVED', statuses
    events = sql(f"SELECT string_agg(event_type,',' ORDER BY id) FROM audit_event WHERE project_id='{pid}' AND event_type LIKE 'SCRIPT_TASK%'")
    assert events == 'SCRIPT_TASK_CREATED,SCRIPT_TASK_FAILED,SCRIPT_TASK_RETRIED,SCRIPT_TASK_SUBMITTED,SCRIPT_TASK_CREATED,SCRIPT_TASK_SUBMITTED', events
    print('OK: falha esgotada, nova tentativa do operador, vencimento consultável e nova geração na versão seguinte')


def scenario_real_lumi():
    """Opcional (ARARA_TEST_REAL_LUMI=1): o Lumi real gera a proposta de um projeto fictício."""
    pid = link_approved_project('Cabos embolados atrás da mesa do computador')
    [task] = tasks(pid); tid = task['id']
    url = os.environ.get('LUMI_URL', 'http://127.0.0.1:8088')
    for rodada in range(1, 4):
        inicio = time.time()
        code, out = run_agent(url, os.environ['LUMI_API_TOKEN'], timeout=1500)
        print(f'Lumi real, rodada {rodada}: {time.time() - inicio:.0f} s, saída {code}: {out.strip().splitlines()[-1]}')
        view = api(f'/api/v1/script-tasks/{tid}')[1]
        if view['effective_status'] == 'WAITING_SCRIPT_APPROVAL': break
        assert view['last_error_code'] in ('LUMI_RESPOSTA_INVALIDA', 'PROPOSTA_RECUSADA_API'), view
        ready_now(tid)
    else:
        print('Lumi real: nenhuma proposta válida em três tentativas; a tarefa continua consultável:', view['effective_status'])
        return
    for _ in range(50):
        message = next((m['text'] for m in MESSAGES if view['approval_id'] in m['text']), None)
        if message: break
        time.sleep(.1)
    assert message and 'Apelido: ' in message
    print('--- mensagem que iria ao WhatsApp (Pombo simulado) ---\n' + message)


def main():
    sock = socket.socket(); busy = sock.connect_ex(('127.0.0.1', PORT)) == 0; sock.close()
    if busy: raise RuntimeError('Porta de teste já está ocupada')
    process = None
    pombo = ThreadingHTTPServer(('127.0.0.1', 0), FakePombo); lumi = ThreadingHTTPServer(('127.0.0.1', 0), FakeLumi)
    for server in (pombo, lumi): threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        command('docker', 'run', '-d', '--rm', '--name', NAME, '-e', 'POSTGRES_DB=arara', '-e', 'POSTGRES_USER=arara',
                '-e', 'POSTGRES_PASSWORD=teste-isolado', '-p', '127.0.0.1::5432', 'postgres:16.11')
        port = command('docker', 'port', NAME, '5432/tcp').rsplit(':', 1)[1]
        for _ in range(80):
            if subprocess.run(['docker', 'exec', NAME, 'pg_isready', '-U', 'arara', '-d', 'arara'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0: break
            time.sleep(.25)
        else: raise RuntimeError('PostgreSQL não iniciou')
        java = '/home/xande/.sdkman/candidates/java/21.0.12-tem'
        env = {**os.environ, 'JAVA_HOME': java, 'PATH': java + '/bin:' + os.environ['PATH'],
               'ARARA_DATABASE_PASSWORD': 'teste-isolado', 'ARARA_DATABASE_URL': f'jdbc:postgresql://127.0.0.1:{port}/arara',
               'ARARA_API_TOKEN': TOKEN, 'ARARA_PORT': str(PORT), 'ARARA_POMBO_OUTBOUND_ENABLED': 'true', 'ARARA_POMBO_POLL_MS': '250',
               'POMBO_BASE_URL': f'http://127.0.0.1:{pombo.server_port}', 'POMBO_CLIENT_ID': 'ficticio', 'POMBO_CLIENT_SECRET': 'ficticio',
               'POMBO_OPERATOR_PHONE': '5511999999999', 'ARARA_EXPIRY_POLL_MS': '250', 'POMBO_WEBHOOK_SECRET': SECRET,
               'POMBO_TENANT_ID': 'tenant', 'POMBO_INTEGRATION_ID': 'integration', 'POMBO_CHANNEL_ID': 'channel', 'POMBO_OPERATOR_CONTACT_ID': 'contact'}
        process = subprocess.Popen(['/home/xande/.sdkman/candidates/maven/current/bin/mvn', '-o', '-q', '-f', 'api/pom.xml', 'spring-boot:run'],
                                   cwd=RAIZ, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(120):
            if process.poll() is not None: raise RuntimeError('API não iniciou')
            try:
                if api('/api/v1/projects/00000000-0000-0000-0000-000000000000')[0] == 404: break
            except (OSError, urllib.error.URLError): pass
            time.sleep(.5)
        else: raise RuntimeError('Tempo de inicialização excedido')
        scenario_agent(lumi.server_port)
        scenario_consistency()
        scenario_expiry_and_failure()
        if os.environ.get('ARARA_TEST_REAL_LUMI') == '1':
            scenario_real_lumi()
    finally:
        if process:
            os.killpg(process.pid, signal.SIGTERM)
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: os.killpg(process.pid, signal.SIGKILL); process.wait()
        for server in (pombo, lumi): server.shutdown(); server.server_close()
        subprocess.run(['docker', 'stop', NAME], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == '__main__':
    main()
