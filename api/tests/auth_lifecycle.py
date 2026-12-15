"""Teste opt-in do login: convite → senha → TOTP → sessão → isolamento entre usuários → recuperação → bloqueio.

Na raiz do repositório: python3 api/tests/auth_lifecycle.py   (Docker, Java 21 e porta 18088 livre)
PostgreSQL descartável e API isolada; nada toca o banco arara-dev. Senhas e códigos são fictícios.
"""
import base64
import hashlib
import hmac
import json
import os
import signal
import socket
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
NAME = 'arara-auth-test-' + uuid.uuid4().hex[:10]
TOKEN = 'token-ficticio-de-teste-isolado-mais-de-trinta'
PORT = 18088
SENHA = 'cavalo-bateria-grampo-9'
BASE = f'http://127.0.0.1:{PORT}'


def command(*args):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True).stdout.strip()


def sql(statement):
    return command('docker', 'exec', NAME, 'psql', '-U', 'arara', '-d', 'arara', '-At', '-c', statement)


def http(path, body=None, cookie=None, bearer=False, csrf=True, method=None, origin=None, headers=None):
    h = {'Content-Type': 'application/json', **(headers or {})}
    if bearer: h['Authorization'] = 'Bearer ' + TOKEN
    if cookie: h['Cookie'] = 'arara_sessao=' + cookie
    if csrf: h['X-Arara'] = '1'
    if origin: h['Origin'] = origin
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, headers=h, method=method or ('GET' if body is None else 'POST'))
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None), r.headers
    except urllib.error.HTTPError as e:
        raw = e.read()
        try: corpo = json.loads(raw) if raw else None
        except ValueError: corpo = None
        return e.code, corpo, e.headers


def cookie_de(headers):
    for v in headers.get_all('Set-Cookie') or []:
        if v.startswith('arara_sessao='):
            return v.split(';', 1)[0].split('=', 1)[1], v
    return None, None


def hotp(segredo, passo, digitos=6):
    h = hmac.new(segredo, struct.pack('>Q', passo), hashlib.sha1).digest()
    o = h[-1] & 15
    return str((struct.unpack('>I', h[o:o + 4])[0] & 0x7fffffff) % 10 ** digitos).zfill(digitos)


def codigo_totp(b32, deslocamento=0):
    segredo = base64.b32decode(b32 + '=' * (-len(b32) % 8))
    return hotp(segredo, int(time.time()) // 30 + deslocamento)


def passou_o_tempo(email):
    """Simula o relógio andando 30 s: libera um código novo (o reuso no mesmo passo já foi testado à parte)."""
    sql(f"update app_user set totp_last_step=0 where email='{email}'")


def convidar(email, role='USER'):
    st, c, _ = http('/api/v1/admin/invites', {'email': email, 'role': role}, bearer=True)
    assert st == 201, (st, c)
    return c['codigo']


def cadastrar(email, role='USER', nome='Zé Teste'):
    """Convite completo; devolve (cookie, segredo_b32, codigos_recuperacao, passo_usado)."""
    codigo = convidar(email, role)
    st, c, _ = http(f'/api/v1/auth/convite/{codigo}'); assert st == 200 and c['email'] == email, (st, c)
    st, c, _ = http(f'/api/v1/auth/convite/{codigo}/senha', {'nome': nome, 'senha': SENHA}); assert st == 200, (st, c)
    segredo = c['segredo']; assert c['uri'].startswith('otpauth://totp/Arara:'), c
    st, c, _ = http(f'/api/v1/auth/convite/{codigo}/ativar', {'codigo': codigo_totp(segredo)}); assert st == 200, (st, c)
    return codigo, segredo, c


def scenario_convite_e_primeiro_acesso():
    # projeto criado antes de existirem contas (como os atuais): sem dono
    brief = {'produto': 'Fita de velcro', 'uso': 'prender os cabos atrás da TV da sala', 'ideia': 'os cabos fazem greve',
             'tom': 'caotico', 'formato': '9:16', 'duracao': 30, 'preset': 'padrao'}
    st, antigo, _ = http('/api/v1/dashboard/projects', brief, bearer=True); assert st == 201, (st, antigo)
    globals()['ANTIGO'] = antigo['id']
    assert sql(f"select owner_id is null from content_project where id='{antigo['id']}'") == 't'

    # sem token nem sessão: tudo recusado; convite exige o token de serviço
    assert http('/api/v1/dashboard/projects')[0] == 401
    assert http('/api/v1/admin/invites', {'email': 'a@b.com'})[0] == 401
    assert http('/api/v1/auth/convite/naoexiste')[0] == 404

    codigo = convidar('admin@exemplo.com', 'ADMIN')
    assert sql("select count(*) from user_invite where code_hash=" + f"'{hashlib.sha256(codigo.encode()).hexdigest()}'") == '1'
    assert codigo not in sql('select code_hash from user_invite'), 'o código não pode estar em claro'
    # senha fraca é recusada; senha com o e-mail dentro também
    assert http(f'/api/v1/auth/convite/{codigo}/senha', {'nome': 'Admin', 'senha': 'curta'})[0] == 400
    assert http(f'/api/v1/auth/convite/{codigo}/senha', {'nome': 'Admin', 'senha': 'admin@exemplo.com-123'})[0] == 400
    st, c, _ = http(f'/api/v1/auth/convite/{codigo}/senha', {'nome': 'Admin', 'senha': SENHA}); assert st == 200, (st, c)
    segredo = c['segredo']
    # ativar sem código certo não cria conta
    assert http(f'/api/v1/auth/convite/{codigo}/ativar', {'codigo': '000000'})[0] == 400
    assert sql("select count(*) from app_user") == '0'
    # CSRF: sem o cabeçalho X-Arara e com Origin estranho a chamada é recusada
    assert http(f'/api/v1/auth/convite/{codigo}/ativar', {'codigo': codigo_totp(segredo)}, csrf=False)[0] == 403
    assert http(f'/api/v1/auth/convite/{codigo}/ativar', {'codigo': codigo_totp(segredo)}, origin='https://evil.example')[0] == 403
    st, c, h = http(f'/api/v1/auth/convite/{codigo}/ativar', {'codigo': codigo_totp(segredo)}); assert st == 200, (st, c)
    token, set_cookie = cookie_de(h)
    assert token and 'HttpOnly' in set_cookie and 'SameSite=Strict' in set_cookie, set_cookie
    assert len(c['codigosDeRecuperacao']) == 10 and c['projetosHerdados'] >= 1, c
    # o convite é de uso único
    assert http(f'/api/v1/auth/convite/{codigo}')[0] == 404
    # nada sensível em claro no banco
    assert sql("select password_hash from app_user").startswith('$argon2id$v=19$m=19456,t=2,p=1$')
    assert sql(f"select count(*) from user_session where token_hash='{token}'") == '0', 'só o hash da sessão fica no banco'
    assert segredo.encode() not in subprocess.run(['docker', 'exec', NAME, 'psql', '-U', 'arara', '-d', 'arara', '-At', '-c', 'select totp_secret_enc from app_user'],
                                                   capture_output=True).stdout
    assert sql(f"select owner_id is not null from content_project where id='{ANTIGO}'") == 't', 'o primeiro admin herda os projetos'
    globals().update(ADMIN_COOKIE=token, ADMIN_SEGREDO=segredo, ADMIN_RECUP=c['codigosDeRecuperacao'], ADMIN_PASSO=int(time.time()) // 30)
    print('ok convite e primeiro acesso')


def scenario_sessao_e_rotas():
    st, eu, _ = http('/api/v1/me', cookie=ADMIN_COOKIE); assert st == 200 and eu['role'] == 'ADMIN' and eu['quotaBytes'] == 10 * 1024 ** 3, (st, eu)
    st, lista, _ = http('/api/v1/dashboard/projects', cookie=ADMIN_COOKIE)
    assert st == 200 and ANTIGO in {p['id'] for p in lista['items']}
    brief = {'produto': 'Gancho', 'uso': 'pendurar a toalha atrás da porta', 'ideia': 'a toalha foge do gancho', 'tom': 'fofo',
             'formato': '9:16', 'duracao': 30, 'preset': 'padrao'}
    assert http('/api/v1/dashboard/projects', brief, cookie=ADMIN_COOKIE, csrf=False)[0] == 403
    st, novo, _ = http('/api/v1/dashboard/projects', brief, cookie=ADMIN_COOKIE); assert st == 201, (st, novo)
    assert sql(f"select owner_id from content_project where id='{novo['id']}'") == sql("select id from app_user")
    assert http(f"/api/v1/projects/{novo['id']}/topic-approval", {}, cookie=ADMIN_COOKIE)[0] == 201
    # o usuário não alcança rotas de robô nem de administração
    assert http('/api/v1/admin/invites', {'email': 'x@y.com'}, cookie=ADMIN_COOKIE)[0] == 403
    assert http('/api/v1/production-packages', cookie=ADMIN_COOKIE)[0] == 403
    assert http(f"/api/v1/projects/{novo['id']}", cookie=ADMIN_COOKIE)[0] == 403
    # o token de serviço segue funcionando como antes
    assert http('/api/v1/dashboard/projects', bearer=True)[0] == 200
    globals()['PROJ_ADMIN'] = novo['id']
    print('ok sessão e rotas')


def scenario_login_totp_e_recuperacao():
    st, c, _ = http('/api/v1/auth/login', {'email': 'ADMIN@exemplo.com', 'senha': 'senha errada demais'}); assert st == 401, (st, c)
    st2, c2, _ = http('/api/v1/auth/login', {'email': 'ninguem@exemplo.com', 'senha': 'senha errada demais'})
    assert st2 == 401 and c2['message'] == c['message'] if c and 'message' in c else st2 == 401, 'mesma resposta para conta inexistente'
    st, c, _ = http('/api/v1/auth/login', {'email': 'ADMIN@exemplo.com', 'senha': SENHA}); assert st == 200 and c['etapa'] == 'totp', (st, c)
    mfa = c['mfaToken']
    assert http('/api/v1/auth/totp', {'mfaToken': mfa, 'codigo': '123456'})[0] == 401
    # o código usado na ativação não vale de novo na mesma janela (reuso), o do passo seguinte vale
    seg = ADMIN_SEGREDO
    ultimo = int(sql('select totp_last_step from app_user'))
    proximo = hotp(base64.b32decode(seg + '=' * (-len(seg) % 8)), ultimo + 1)
    assert http('/api/v1/auth/totp', {'mfaToken': mfa, 'codigo': hotp(base64.b32decode(seg + '=' * (-len(seg) % 8)), ultimo)})[0] == 401
    st, c, h = http('/api/v1/auth/totp', {'mfaToken': mfa, 'codigo': proximo}); assert st == 200 and c['email'] == 'admin@exemplo.com', (st, c)
    token2, _ = cookie_de(h)
    assert http('/api/v1/me', cookie=token2)[0] == 200
    assert http('/api/v1/auth/totp', {'mfaToken': mfa, 'codigo': proximo})[0] == 401, 'o desafio é de uso único'

    # código de recuperação: vale uma vez só
    rec = ADMIN_RECUP[0]
    st, c, _ = http('/api/v1/auth/login', {'email': 'admin@exemplo.com', 'senha': SENHA}); mfa = c['mfaToken']
    st, c, h = http('/api/v1/auth/totp', {'mfaToken': mfa, 'codigo': rec}); assert st == 200 and c['recuperacaoRestantes'] == 9, (st, c)
    st, c, _ = http('/api/v1/auth/login', {'email': 'admin@exemplo.com', 'senha': SENHA})
    assert http('/api/v1/auth/totp', {'mfaToken': c['mfaToken'], 'codigo': rec})[0] == 401

    # logout invalida a sessão no servidor
    token3, _ = cookie_de(h)
    assert http('/api/v1/auth/logout', {}, cookie=token3)[0] == 200
    assert http('/api/v1/me', cookie=token3)[0] == 401
    globals()['SESSAO2'] = token2
    print('ok login, TOTP e recuperação')


def scenario_isolamento():
    _, segredo_b, c = cadastrar('outra@exemplo.com', 'USER', 'Outra Pessoa')
    st, _, h = http('/api/v1/auth/login', {'email': 'outra@exemplo.com', 'senha': SENHA})
    # sessão do usuário B vem da ativação; refaz o login para pegar o cookie
    st, c, _ = http('/api/v1/auth/login', {'email': 'outra@exemplo.com', 'senha': SENHA}); assert st == 200, (st, c)
    passou_o_tempo('outra@exemplo.com')
    codigo = codigo_totp(segredo_b)
    st, c, h = http('/api/v1/auth/totp', {'mfaToken': c['mfaToken'], 'codigo': codigo}); assert st == 200, (st, c)
    b, _ = cookie_de(h)
    st, lista, _ = http('/api/v1/dashboard/projects', cookie=b); assert st == 200 and lista['items'] == [], lista
    assert http(f'/api/v1/dashboard/projects/{PROJ_ADMIN}', cookie=b)[0] == 404, 'projeto de outro usuário não aparece'
    assert http(f'/api/v1/dashboard/projects/{PROJ_ADMIN}/archive', {}, cookie=b)[0] == 404
    assert http(f'/api/v1/projects/{ANTIGO}/topic-approval', {}, cookie=b)[0] == 404
    assert http(f'/api/v1/projects/{PROJ_ADMIN}/approvals/{uuid.uuid4()}/renew', {}, cookie=b)[0] == 404
    # o admin não vê o projeto do usuário comum? vê só os seus (e os sem dono); o do usuário B não é dele
    brief = {'produto': 'Pote', 'uso': 'guardar mantimentos na despensa', 'ideia': 'o pote vira um personagem', 'tom': 'fofo',
             'formato': '9:16', 'duracao': 30, 'preset': 'padrao'}
    st, pb, _ = http('/api/v1/dashboard/projects', brief, cookie=b); assert st == 201
    assert http(f"/api/v1/dashboard/projects/{pb['id']}", cookie=ADMIN_COOKIE)[0] == 404
    globals()['COOKIE_B'] = b
    print('ok isolamento entre usuários')


def scenario_conta():
    # trocar a senha exige a senha atual E um código; encerra as outras sessões
    novo = 'outra-senha-comprida-77x'
    passou_o_tempo('admin@exemplo.com')
    assert http('/api/v1/me/senha', {'atual': 'errada errada errada', 'nova': novo, 'codigo': codigo_totp(ADMIN_SEGREDO)}, cookie=ADMIN_COOKIE)[0] == 403
    st, c, _ = http('/api/v1/me/senha', {'atual': SENHA, 'nova': 'curta', 'codigo': codigo_totp(ADMIN_SEGREDO)}, cookie=ADMIN_COOKIE); assert st == 400, (st, c)
    passou_o_tempo('admin@exemplo.com')
    st, c, _ = http('/api/v1/me/senha', {'atual': SENHA, 'nova': novo, 'codigo': codigo_totp(ADMIN_SEGREDO)}, cookie=ADMIN_COOKIE); assert st == 200, (st, c)
    assert http('/api/v1/me', cookie=ADMIN_COOKIE)[0] == 200
    assert http('/api/v1/me', cookie=SESSAO2)[0] == 401, 'as outras sessões caem'
    st, c, _ = http('/api/v1/auth/login', {'email': 'admin@exemplo.com', 'senha': SENHA}); assert st == 401
    assert http('/api/v1/auth/login', {'email': 'admin@exemplo.com', 'senha': novo})[0] == 200
    st, ses, _ = http('/api/v1/me/sessoes', cookie=ADMIN_COOKIE); assert st == 200 and any(s['atual'] for s in ses['items']), ses
    outra = next((s for s in ses['items'] if not s['atual']), None)
    if outra: assert http(f"/api/v1/me/sessoes/{outra['id']}", cookie=ADMIN_COOKIE, method='DELETE')[0] == 200
    assert http(f"/api/v1/me/sessoes/{uuid.uuid4()}", cookie=ADMIN_COOKIE, method='DELETE')[0] == 404
    print('ok conta: senha e sessões')


def scenario_bloqueio():
    for _ in range(5):
        assert http('/api/v1/auth/login', {'email': 'bloqueio@exemplo.com', 'senha': 'errada errada errada'})[0] == 401
    st, c, _ = http('/api/v1/auth/login', {'email': 'bloqueio@exemplo.com', 'senha': 'errada errada errada'})
    assert st == 429, (st, c)
    # os chutes de TOTP do cenário anterior contam na mesma conta: com a senha certa ela também está bloqueada
    st, c, _ = http('/api/v1/auth/login', {'email': 'outra@exemplo.com', 'senha': SENHA}); assert st == 429, (st, c)
    print('ok bloqueio por tentativas')


def scenario_forca_bruta_no_totp():
    """Chutar o código da 2ª etapa também esgota as tentativas (a falha precisa persistir apesar do 401)."""
    st, c, _ = http('/api/v1/auth/login', {'email': 'outra@exemplo.com', 'senha': SENHA}); assert st == 200
    mfa = c['mfaToken']
    for i in range(5):
        assert http('/api/v1/auth/totp', {'mfaToken': mfa, 'codigo': '%06d' % (i + 1)})[0] == 401
    assert int(sql("select max(attempts) from mfa_challenge")) >= 5, 'as tentativas do desafio têm de ficar gravadas'
    st, c, _ = http('/api/v1/auth/totp', {'mfaToken': mfa, 'codigo': '999999'})
    assert st in (401, 429), (st, c)
    assert int(sql("select count(*) from login_attempt where not ok")) >= 5
    print('ok força bruta no TOTP')


def main():
    sock = socket.socket(); busy = sock.connect_ex(('127.0.0.1', PORT)) == 0; sock.close()
    if busy: raise RuntimeError('Porta de teste já está ocupada')
    process = None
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
               'ARARA_API_TOKEN': TOKEN, 'ARARA_PORT': str(PORT), 'ARARA_VAULT_KEY': base64.b64encode(os.urandom(32)).decode()}
        process = subprocess.Popen(['/home/xande/.sdkman/candidates/maven/current/bin/mvn', '-o', '-q', '-f', 'api/pom.xml', 'spring-boot:run'],
                                   cwd=RAIZ, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(120):
            if process.poll() is not None: raise RuntimeError('API não iniciou')
            try:
                if http('/api/v1/projects/00000000-0000-0000-0000-000000000000', bearer=True)[0] == 404: break
            except (OSError, urllib.error.URLError): pass
            time.sleep(.5)
        else: raise RuntimeError('Tempo de inicialização excedido')
        scenario_convite_e_primeiro_acesso()
        scenario_sessao_e_rotas()
        scenario_login_totp_e_recuperacao()
        scenario_isolamento()
        scenario_conta()
        scenario_forca_bruta_no_totp()
        scenario_bloqueio()
        print('OK: convite → senha Argon2id → TOTP → sessão por cookie → isolamento entre usuários → recuperação → bloqueio')
    finally:
        if process:
            os.killpg(process.pid, signal.SIGTERM)
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: os.killpg(process.pid, signal.SIGKILL); process.wait()
        subprocess.run(['docker', 'stop', NAME], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == '__main__':
    main()
