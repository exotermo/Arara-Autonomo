"""Teste opt-in de uso/custos (068) e Arquivos (069): envio em streaming, cota, download com Range, exclusão e isolamento.

Na raiz do repositório: python3 api/tests/arquivos_lifecycle.py   (Docker, Java 21 e porta 18090 livre)
"""
import base64, hashlib, os, shutil, signal, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request, uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auth_lifecycle as A
import radar_lifecycle as R

A.NAME = 'arara-arq-test-' + uuid.uuid4().hex[:10]
A.PORT = 18090
A.BASE = f'http://127.0.0.1:{A.PORT}'
http, sql = A.http, A.sql
PASTA = tempfile.mkdtemp(prefix='arara-arquivos-')


def bruto(caminho, metodo='GET', corpo=None, cookie=None, bearer=False, cabecalhos=None, csrf=True):
    h = dict(cabecalhos or {})
    if bearer: h['Authorization'] = 'Bearer ' + A.TOKEN
    if cookie: h['Cookie'] = 'arara_sessao=' + cookie
    if csrf: h['X-Arara'] = '1'
    req = urllib.request.Request(A.BASE + caminho, data=corpo, headers=h, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return r.status, r.read(), r.headers
    except urllib.error.HTTPError as e: return e.code, e.read(), e.headers


def pacote(cookie, dono_sql, conteudo, nome):
    """Projeto criado pela API + pacote com vídeo final já aprovado (linhas mínimas, como depois do VIDEO_APPROVED)."""
    brief = {'produto': nome, 'uso': 'uso do produto para o teste de arquivos', 'ideia': 'a ideia do vídeo de teste', 'tom': 'fofo', 'formato': '9:16', 'duracao': 30, 'preset': 'padrao'}
    st, proj, _ = http('/api/v1/dashboard/projects', brief, cookie=cookie); assert st == 201, (st, proj)
    pid, aid, pkg = proj['id'], str(uuid.uuid4()), str(uuid.uuid4())
    sha = hashlib.sha256(conteudo).hexdigest()
    sql(f"insert into approval_request(id,project_id,project_version,status,expires_at) values('{aid}','{pid}',1,'APPROVED',now()+interval '1 day')")
    sql(f"""insert into production_package(id,project_id,version,approval_id,package) values('{pkg}','{pid}',1,'{aid}','{{"roteiro":{{"titulo":"{nome}"}}}}')""")
    sql(f"insert into package_final(package_id,sha256,bytes,local_path) values('{pkg}','{sha}',{len(conteudo)},'/tmp/x.mp4')")
    return pid, pkg, sha


def enviar(pkg, sha, conteudo, bearer=True, cookie=None, tamanho=None):
    return bruto(f'/api/v1/production-packages/{pkg}/final-file?sha256={sha}', 'PUT', conteudo, cookie=cookie, bearer=bearer,
                 cabecalhos={'Content-Type': 'video/mp4'})


def cenario():
    admin = R.sessao('admin@exemplo.com', 'ADMIN'); comum = R.sessao('comum@exemplo.com', 'USER'); outro = R.sessao('outro@exemplo.com', 'USER')
    video = os.urandom(3_000_000)
    pid, pkg, sha = pacote(comum, None, video, 'Video 1')

    # --- envio (só serviço, confere SHA e tamanho) ---
    assert enviar(pkg, sha, video, bearer=False, cookie=comum)[0] == 403, 'sessão de usuário não envia pelo worker'
    assert enviar(pkg, '0' * 64, video)[0] == 409, 'SHA diferente do aprovado'
    assert enviar(pkg, sha, video[:-1])[0] == 409, 'tamanho diferente do aprovado'
    ruim = bytearray(video); ruim[10] ^= 1
    assert enviar(pkg, sha, bytes(ruim))[0] == 422, 'conteúdo adulterado com o tamanho certo'
    assert not any(Path(PASTA, '.tmp').iterdir()), 'sem sobras temporárias'
    st, corpo, _ = enviar(pkg, sha, video); assert st == 200 and b'"replayed":false' in corpo, (st, corpo)
    assert b'"replayed":true' in enviar(pkg, sha, video)[1]
    assert enviar(str(uuid.uuid4()), sha, video)[0] == 409

    # --- lista, isolamento ---
    st, c, _ = http('/api/v1/dashboard/files', cookie=comum); assert st == 200 and len(c['items']) == 1 and c['usadosBytes'] == len(video) and c['cotaBytes'] == 10 * 1024 ** 3, c
    item = c['items'][0]; assert item['titulo'] == 'Video 1' and item['emPublicacao'] is False
    assert http('/api/v1/dashboard/files', cookie=outro)[1]['items'] == []
    assert http('/api/v1/dashboard/files', cookie=admin)[1]['items'] == [], 'o admin não vê arquivo de outro usuário'
    assert http('/api/v1/dashboard/files')[0] == 401

    # --- download com Range ---
    url = f"/api/v1/dashboard/files/{item['id']}/download"
    st, corpo, h = bruto(url, cookie=comum); assert st == 200 and hashlib.sha256(corpo).hexdigest() == sha
    assert 'attachment' in h['Content-Disposition'] and h['X-Content-Type-Options'] == 'nosniff' and h['Content-Type'] == 'video/mp4'
    st, corpo, h = bruto(url, cookie=comum, cabecalhos={'Range': 'bytes=100-199'}); assert st == 206 and corpo == video[100:200], st
    assert bruto(url, cookie=outro)[0] == 404 and bruto(url, cookie=admin)[0] == 404 and bruto(url)[0] == 401

    # --- cota ---
    sql("update app_user set quota_bytes=4000000 where email='comum@exemplo.com'")
    video2 = os.urandom(2_000_000); _, pkg2, sha2 = pacote(comum, None, video2, 'Video 2')
    st, corpo, _ = enviar(pkg2, sha2, video2); assert st == 413, (st, corpo)
    assert len(http('/api/v1/dashboard/files', cookie=comum)[1]['items']) == 1

    # --- publicação em andamento impede excluir ---
    sql(f"insert into publication_kit(package_id,version,metadata,sha256,thumb_vertical,thumb_horizontal) values('{pkg}',1,'{{}}','{'a' * 64}','\\x00','\\x00')")
    pub = str(uuid.uuid4())
    sql(f"insert into publication(id,package_id,project_id,destination,mode,visibility,state) values('{pub}','{pkg}','{pid}','YOUTUBE','DRY_RUN','PRIVATE','PUBLISHING')")
    assert http('/api/v1/dashboard/files', cookie=comum)[1]['items'][0]['emPublicacao'] is True
    assert http(f"/api/v1/dashboard/files/{item['id']}?confirmar=true", cookie=comum, method='DELETE')[0] == 409, 'publicação em andamento'
    sql(f"update publication set state='REHEARSED' where id='{pub}'")

    # --- exclusão ---
    assert http(f"/api/v1/dashboard/files/{item['id']}", cookie=comum, method='DELETE')[0] == 400, 'exige confirmar=true'
    assert http(f"/api/v1/dashboard/files/{item['id']}?confirmar=true", cookie=outro, method='DELETE')[0] == 404
    assert http(f"/api/v1/dashboard/files/{item['id']}?confirmar=true", cookie=comum, method='DELETE', csrf=False)[0] == 403
    caminho = Path(PASTA, sql(f"select caminho from user_file where id='{item['id']}'")); assert caminho.is_file()
    st, r, _ = http(f"/api/v1/dashboard/files/{item['id']}?confirmar=true", cookie=comum, method='DELETE'); assert st == 200 and r['excluido'], (st, r)
    assert not caminho.exists() and http('/api/v1/dashboard/files', cookie=comum)[1]['items'] == []
    assert bruto(url, cookie=comum)[0] == 404
    assert sql(f"select count(*) from audit_event where project_id='{pid}' and event_type='FILE_DELETED'") == '1'
    st, corpo, _ = enviar(pkg2, sha2, video2); assert st == 200, 'depois de liberar espaço o outro vídeo cabe'

    # --- uso e custos (068) ---
    ev = {'fonte': 'claude-cena', 'chave': 'claude-1', 'kind': 'CLAUDE', 'quantidade': 12, 'unidade': 'turnos', 'custoUsd': 0.4321, 'meta': {'modelo': 'claude-sonnet'}}
    assert http(f'/api/v1/production-packages/{pkg}/usage', ev, cookie=comum)[0] == 403
    st, r, _ = http(f'/api/v1/production-packages/{pkg}/usage', ev, bearer=True); assert st == 200 and r['replayed'] is False, (st, r)
    assert http(f'/api/v1/production-packages/{pkg}/usage', ev, bearer=True)[1]['replayed'] is True
    assert http(f'/api/v1/production-packages/{pkg}/usage', {**ev, 'chave': 'g1', 'fonte': 'render', 'kind': 'GPU', 'quantidade': 540, 'unidade': 'segundos', 'custoUsd': 0}, bearer=True)[0] == 200
    assert http(f'/api/v1/production-packages/{pkg}/usage', {**ev, 'chave': 'x', 'custoUsd': -1}, bearer=True)[0] == 400
    assert http(f'/api/v1/production-packages/{uuid.uuid4()}/usage', ev, bearer=True)[0] == 404
    st, u, _ = http('/api/v1/me/uso', cookie=comum); assert st == 200, (st, u)
    assert abs(float(u['totalUsd']) - 0.4321) < 1e-6 and float(u['totalBrl']) == round(0.4321 * float(u['usdBrl']), 2), u
    assert {t['kind'] for t in u['porTipo']} == {'CLAUDE', 'GPU'} and u['porVideo'][0]['projectId'] == pid and u['porVideo'][0]['chamadasClaude'] == 1
    assert u['armazenamento']['usadosBytes'] == len(video2) and u['armazenamento']['cotaBytes'] == 4000000
    assert http('/api/v1/me/uso', cookie=outro)[1]['porVideo'] == [] and http('/api/v1/me/uso?mes=2020-13', cookie=comum)[0] == 400
    assert http('/api/v1/me/uso?mes=2020-01', cookie=comum)[1]['totalUsd'] in (0, 0.0, '0', 0E-6) or float(http('/api/v1/me/uso?mes=2020-01', cookie=comum)[1]['totalUsd']) == 0
    print('OK: envio em streaming com SHA e tamanho, cota 413, lista e download com Range isolados por dono, exclusão confirmada, uso e custos idempotentes')


def main():
    sock = socket.socket(); busy = sock.connect_ex(('127.0.0.1', A.PORT)) == 0; sock.close()
    if busy: raise RuntimeError('Porta de teste já está ocupada')
    process = None
    try:
        A.command('docker', 'run', '-d', '--rm', '--name', A.NAME, '-e', 'POSTGRES_DB=arara', '-e', 'POSTGRES_USER=arara',
                  '-e', 'POSTGRES_PASSWORD=teste-isolado', '-p', '127.0.0.1::5432', 'postgres:16.11')
        port = A.command('docker', 'port', A.NAME, '5432/tcp').rsplit(':', 1)[1]
        for _ in range(80):
            if subprocess.run(['docker', 'exec', A.NAME, 'pg_isready', '-U', 'arara', '-d', 'arara'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0: break
            time.sleep(.25)
        else: raise RuntimeError('PostgreSQL não iniciou')
        java = '/home/xande/.sdkman/candidates/java/21.0.12-tem'
        env = {**os.environ, 'JAVA_HOME': java, 'PATH': java + '/bin:' + os.environ['PATH'],
               'ARARA_DATABASE_PASSWORD': 'teste-isolado', 'ARARA_DATABASE_URL': f'jdbc:postgresql://127.0.0.1:{port}/arara',
               'ARARA_API_TOKEN': A.TOKEN, 'ARARA_PORT': str(A.PORT), 'ARARA_VAULT_KEY': base64.b64encode(os.urandom(32)).decode(), 'ARARA_FILES_DIR': PASTA}
        process = subprocess.Popen(['/home/xande/.sdkman/candidates/maven/current/bin/mvn', '-o', '-q', '-f', 'api/pom.xml', 'spring-boot:run'],
                                   cwd=A.RAIZ, env=env, stdout=open(os.environ['ARARA_TEST_LOG'], 'w') if os.environ.get('ARARA_TEST_LOG') else subprocess.DEVNULL, stderr=subprocess.STDOUT, start_new_session=True)
        for _ in range(120):
            if process.poll() is not None: raise RuntimeError('API não iniciou')
            try:
                if http('/api/v1/projects/00000000-0000-0000-0000-000000000000', bearer=True)[0] == 404: break
            except (OSError, urllib.error.URLError): pass
            time.sleep(.5)
        else: raise RuntimeError('Tempo de inicialização excedido')
        cenario()
    finally:
        if process:
            try: os.killpg(process.pid, signal.SIGTERM); process.wait(timeout=10)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try: os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError: pass
        subprocess.run(['docker', 'stop', A.NAME], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        shutil.rmtree(PASTA, ignore_errors=True)


if __name__ == '__main__':
    main()
