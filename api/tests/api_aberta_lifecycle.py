"""Teste opt-in das chaves de API e da API aberta v1 (marco 089).

Na raiz do repositório: python3 api/tests/api_aberta_lifecycle.py   (Docker, Java 21 e porta 18097 livre)
"""
import hashlib, sys, uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auth_lifecycle as A
import radar_lifecycle as R

A.NAME = 'arara-open-test-' + uuid.uuid4().hex[:10]
A.PORT = 18097
A.BASE = f'http://127.0.0.1:{A.PORT}'
http, sql = A.http, A.sql
BRIEF = {'produto': 'Organizador de cabos', 'uso': 'prender os cabos atrás da mesa do escritório', 'ideia': 'os cabos fazem greve', 'tom': 'caotico',
         'formato': '9:16', 'duracao': 30, 'preset': 'padrao'}
TODOS = ['projects:read', 'projects:write', 'radar:read', 'radar:write', 'files:read', 'events:read', 'presets:read', 'presets:write']


def k(chave, caminho, corpo=None, **kw): return http('/api/v1/open' + caminho, corpo, csrf=False, headers={'Authorization': 'Bearer ' + chave}, **kw)


def cenario():
    ana = R.sessao('ana@exemplo.com', 'USER'); bia = R.sessao('bia@exemplo.com', 'USER'); sem = R.sessao('sem@exemplo.com', 'USER')
    sql("update app_user set frentes='{VIDEO3D,RADAR}' where email in ('ana@exemplo.com','bia@exemplo.com')")
    sql("update app_user set frentes='{VIDEO3D}' where email='sem@exemplo.com'")
    # criação: plano obrigatório, escopo conhecido e coberto pelo plano, CSRF, mostrada uma vez
    nada = R.sessao('nada@exemplo.com', 'USER'); sql("update app_user set frentes='{}' where email='nada@exemplo.com'")
    assert http('/api/v1/me/api-keys', {'nome': 'x', 'escopos': ['projects:read']}, cookie=nada)[0] == 403, 'sem plano não há API'
    assert http('/api/v1/me/api-keys', {'nome': 'x', 'escopos': ['projects:ler']}, cookie=ana)[0] == 400
    assert http('/api/v1/me/api-keys', {'nome': 'x', 'escopos': ['radar:read']}, cookie=sem)[0] == 403, 'escopo fora do plano'
    assert http('/api/v1/me/api-keys', {'nome': 'x', 'escopos': ['projects:read']}, cookie=ana, csrf=False)[0] == 403
    st, c, _ = http('/api/v1/me/api-keys', {'nome': 'n8n', 'escopos': TODOS}, cookie=ana); assert st == 201 and c['chave'].startswith('ak_' + c['prefixo'] + '_'), c
    chave = c['chave']
    assert sql(f"select key_hash='{hashlib.sha256(chave.encode()).hexdigest()}' and key_hash<>'{chave}' from api_key") == 't', 'só o hash fica'
    st, l, _ = http('/api/v1/me/api-keys', cookie=ana); assert chave not in str(l) and l['items'][0]['prefixo'] == c['prefixo'] and set(l['escopos']) == set(TODOS), l
    # autenticação: só chave, só na API aberta
    assert k(chave, '/me')[1]['email'] == 'ana@exemplo.com' and set(k(chave, '/me')[1]['frentes']) == {'VIDEO3D', 'RADAR'}
    assert http('/api/v1/open/me')[0] == 401 and http('/api/v1/open/me', cookie=ana)[0] == 401, 'cookie não autentica na API aberta'
    assert k('ak_' + 'x' * 8 + '_' + 'y' * 43, '/me')[0] == 401 and http('/api/v1/open/me', bearer=True)[0] == 401, 'nem chave errada nem token de serviço'
    assert http('/api/v1/dashboard/projects', csrf=False, headers={'Authorization': 'Bearer ' + chave})[0] == 403 and http('/api/v1/me', csrf=False, headers={'Authorization': 'Bearer ' + chave})[0] == 403, 'chave não alcança o painel'
    import urllib.request
    with urllib.request.urlopen(A.BASE + '/api/v1/open/openapi.yaml', timeout=15) as x: assert x.status == 200 and b'openapi: 3.1.0' in x.read(), 'especificação pública'
    # projetos: cria como o painel, isolamento entre usuários
    st, p, _ = k(chave, '/projects', BRIEF); assert st == 201 and p['status'] == 'DRAFT' and p['origin'] == 'CLIENTE', (st, p)
    assert k(chave, '/projects', {**BRIEF, 'duracao': 5})[0] == 400, 'valida como o painel'
    assert [i['id'] for i in k(chave, '/projects')[1]['items']] == [p['id']] and k(chave, f'/projects/{p["id"]}')[1]['topic']
    st, d, _ = http('/api/v1/me/api-keys', {'nome': 'bia', 'escopos': TODOS}, cookie=bia); chave_bia = d['chave']
    assert k(chave_bia, '/projects')[1]['items'] == [] and k(chave_bia, f'/projects/{p["id"]}')[0] == 404, 'cada chave vê só o que é do dono'
    assert k(chave, f'/projects/{p["id"]}/video')[0] == 404 and k(chave_bia, f'/projects/{p["id"]}/video')[0] == 404
    # escopos limitados
    st, so, _ = http('/api/v1/me/api-keys', {'nome': 'leitura', 'escopos': ['projects:read']}, cookie=ana); chave_ro = so['chave']
    assert k(chave_ro, '/projects')[0] == 200 and k(chave_ro, '/projects', BRIEF)[0] == 403 and k(chave_ro, '/radar/products')[0] == 403 and k(chave_ro, '/events')[0] == 403
    # eventos por cursor
    st, e, _ = k(chave, '/events'); assert st == 200 and [x['type'] for x in e['items']] == ['PROJECT_CREATED'] and e['next'] > 0, e
    assert k(chave, f'/events?after={e["next"]}')[1]['items'] == [] and k(chave_bia, '/events')[1]['items'] == [] and k(chave, '/events?limit=0')[0] == 400
    # Radar: decisão é do usuário da chave
    assert http('/api/v1/radar/niches', {'slug': 'cozinha', 'nome': 'Cozinha', 'origem': 'SEED', 'score': 50}, bearer=True, method='PUT')[0] == 200
    assert http('/api/v1/radar/products', {'nicho': 'cozinha', 'nome': 'Panela', 'marketplace': 'SHOPEE', 'url': 'https://shopee.com.br/p1', 'preco': 30.0, 'avaliacao': 4.7, 'vendas': 10,
                                           'comissaoPct': 9, 'score': 80, 'scoreDetalhe': {}, 'sinaisIds': None}, bearer=True, method='PUT')[0] == 200
    st, rp, _ = k(chave, '/radar/products'); assert st == 200 and rp['total'] == 1 and rp['items'][0]['status'] == 'NOVO', rp
    pid = rp['items'][0]['id']
    assert k(chave, f'/radar/products/{pid}/decision', {'status': 'APROVADO'})[0] == 200 and k(chave, '/radar/products?status=APROVADO')[1]['total'] == 1
    assert k(chave_bia, '/radar/products?status=APROVADO')[1]['total'] == 0, 'decisão de uma chave não aparece para outro usuário'
    assert k(chave, f'/radar/products/{pid}/decision', {'status': 'VIROU_VIDEO'})[0] == 400 and k(chave, '/radar/products?nicho=Cozinha%27')[0] == 400
    # revogação, expiração e conta desativada valem na hora
    assert http(f'/api/v1/me/api-keys/{c["id"]}', cookie=bia, method='DELETE')[0] == 404, 'não revoga chave alheia'
    sql(f"update api_key set expira_em=now()-interval '1 minute' where id='{so['id']}'"); assert k(chave_ro, '/me')[0] == 401, 'expirada'
    sql("update app_user set disabled_at=now() where email='bia@exemplo.com'"); assert k(chave_bia, '/me')[0] == 401, 'conta desativada'
    assert http(f'/api/v1/me/api-keys/{c["id"]}', cookie=ana, method='DELETE')[0] == 200 and k(chave, '/me')[0] == 401, 'revogada'
    assert [i['id'] for i in http('/api/v1/me/api-keys', cookie=ana)[1]['items']] == [so['id']]
    # limite de chaves por usuário e de pedidos por minuto
    for i in range(9): assert http('/api/v1/me/api-keys', {'nome': f'k{i}', 'escopos': ['projects:read']}, cookie=ana)[0] == 201
    assert http('/api/v1/me/api-keys', {'nome': 'a mais', 'escopos': ['projects:read']}, cookie=ana)[0] == 409
    sql(f"update api_key set expira_em=null where id='{so['id']}'")
    codigos = [k(chave_ro, '/me')[0] for _ in range(70)]
    assert 429 in codigos and codigos[0] == 200, 'limite por chave'
    print('OK: chaves de API (hash, escopos, plano, revogação, expiração) e API aberta v1 (projetos, Radar, eventos) com isolamento e limite')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
