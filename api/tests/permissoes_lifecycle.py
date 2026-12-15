"""Teste opt-in das frentes por usuário (marco 081): acesso ao Radar, ao vídeo 3D e ao vídeo com link, e a administração pelo painel.

Na raiz do repositório: python3 api/tests/permissoes_lifecycle.py   (Docker, Java 21 e porta 18091 livre)
"""
import sys, uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auth_lifecycle as A
import radar_lifecycle as R

A.NAME = 'arara-frentes-test-' + uuid.uuid4().hex[:10]
A.PORT = 18091
A.BASE = f'http://127.0.0.1:{A.PORT}'
http, sql = A.http, A.sql

BRIEF = {'produto': 'Organizador de cabos', 'uso': 'prender os cabos atrás da mesa do escritório', 'ideia': 'os cabos fazem greve', 'tom': 'caotico',
         'formato': '9:16', 'duracao': 30, 'preset': 'padrao'}


def cenario():
    admin = R.sessao('admin@exemplo.com', 'ADMIN')
    user = R.sessao('cliente@exemplo.com', 'USER')
    uid = sql("select id from app_user where email='cliente@exemplo.com'")
    me = lambda c: http('/api/v1/me', cookie=c)[1]
    # convite sem frentes: só o vídeo 3D
    assert me(user)['frentes'] == ['VIDEO3D'], me(user)
    assert sorted(me(admin)['frentes']) == ['LINK', 'RADAR', 'VIDEO3D']
    # Radar fechado para quem não contratou; admin entra
    for caminho in ('niches', 'suggestions', 'products', 'runs'):
        st, corpo, _ = http(f'/api/v1/dashboard/radar/{caminho}', cookie=user)
        assert st == 403, (caminho, st)
        assert http(f'/api/v1/dashboard/radar/{caminho}', cookie=admin)[0] == 200, caminho
    assert http(f'/api/v1/dashboard/radar/products/{uuid.uuid4()}/decisao', {'status': 'APROVADO'}, cookie=user)[0] == 403
    assert http(f'/api/v1/dashboard/radar/niches/{uuid.uuid4()}/seguir', {'seguir': True}, cookie=user)[0] == 403
    # vídeo 3D sem link: origem padrão vira CLIENTE; AFILIADO exige a frente do link
    st, p, _ = http('/api/v1/dashboard/projects', BRIEF, cookie=user); assert st == 201 and p['origin'] == 'CLIENTE', (st, p)
    assert http('/api/v1/dashboard/projects', {**BRIEF, 'origin': 'AFILIADO'}, cookie=user)[0] == 403
    st, p, _ = http('/api/v1/dashboard/projects', BRIEF, cookie=admin); assert st == 201 and p['origin'] == 'AFILIADO'
    # administração: usuário comum não vê nem muda nada
    assert http('/api/v1/dashboard/admin/users', cookie=user)[0] == 403
    assert http(f'/api/v1/dashboard/admin/users/{uid}/frentes', {'frentes': ['RADAR', 'LINK', 'VIDEO3D']}, cookie=user, method='PUT')[0] == 403, 'não se promove sozinho'
    assert http('/api/v1/dashboard/admin/users', cookie=None)[0] == 401
    st, lista, _ = http('/api/v1/dashboard/admin/users', cookie=admin); assert st == 200 and len(lista['items']) == 2, lista
    assert {u['email']: u['frentes'] for u in lista['items']}['cliente@exemplo.com'] == ['VIDEO3D']
    aid = sql("select id from app_user where email='admin@exemplo.com'")
    assert http(f'/api/v1/dashboard/admin/users/{aid}/frentes', {'frentes': []}, cookie=admin, method='PUT')[0] == 409, 'admin sempre tem tudo'
    assert http(f'/api/v1/dashboard/admin/users/{uid}/frentes', {'frentes': ['VIDEO3D', 'LINK']}, cookie=admin, method='PUT', csrf=False)[0] == 403, 'CSRF'
    assert http(f'/api/v1/dashboard/admin/users/{uid}/frentes', {'frentes': ['OUTRA']}, cookie=admin, method='PUT')[0] == 400
    assert http(f'/api/v1/dashboard/admin/users/{uuid.uuid4()}/frentes', {'frentes': []}, cookie=admin, method='PUT')[0] == 404
    # a mudança vale já na próxima chamada (sem novo login)
    assert http(f'/api/v1/dashboard/admin/users/{uid}/frentes', {'frentes': ['VIDEO3D', 'LINK', 'VIDEO3D']}, cookie=admin, method='PUT')[1]['frentes'] == ['VIDEO3D', 'LINK']
    assert sorted(me(user)['frentes']) == ['LINK', 'VIDEO3D']
    st, p, _ = http('/api/v1/dashboard/projects', BRIEF, cookie=user); assert st == 201 and p['origin'] == 'AFILIADO'
    assert http('/api/v1/dashboard/radar/products', cookie=user)[0] == 403
    assert http(f'/api/v1/dashboard/admin/users/{uid}/frentes', {'frentes': ['RADAR']}, cookie=admin, method='PUT')[0] == 200
    assert http('/api/v1/dashboard/radar/products', cookie=user)[0] == 200
    assert http('/api/v1/dashboard/projects', BRIEF, cookie=user)[0] == 403, 'sem VIDEO3D não cria vídeo'
    assert http(f'/api/v1/dashboard/admin/users/{uid}/frentes', {'frentes': []}, cookie=admin, method='PUT')[0] == 200
    assert me(user)['frentes'] == [] and http('/api/v1/dashboard/radar/products', cookie=user)[0] == 403
    # convites com frentes (painel só para USER; serviço também para ADMIN)
    st, conv, _ = http('/api/v1/dashboard/admin/invites', {'email': 'novo@exemplo.com', 'role': 'USER', 'frentes': ['RADAR', 'RADAR']}, cookie=admin); assert st == 201 and conv['frentes'] == ['RADAR'], (st, conv)
    assert sql("select array_to_string(frentes,',') from user_invite where email='novo@exemplo.com'") == 'RADAR'
    assert http('/api/v1/dashboard/admin/invites', {'email': 'adm2@exemplo.com', 'role': 'ADMIN'}, cookie=admin)[0] == 403
    assert http('/api/v1/dashboard/admin/invites', {'email': 'x@exemplo.com', 'role': 'USER'}, cookie=user)[0] == 403
    assert http('/api/v1/admin/invites', {'email': 'y@exemplo.com', 'role': 'USER', 'frentes': ['XYZ']}, bearer=True)[0] == 400
    assert http('/api/v1/admin/invites', {'email': 'y@exemplo.com', 'role': 'USER'}, cookie=admin)[0] == 403, 'rota do serviço continua fechada a sessões'
    print('OK: frentes por usuário, Radar e vídeo protegidos, administração só do admin')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
