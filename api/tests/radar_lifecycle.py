"""Teste opt-in do Radar de produtos (marco 060): escrita só do serviço, leitura e decisão pelo painel, idempotência.

Na raiz do repositório: python3 api/tests/radar_lifecycle.py   (Docker, Java 21 e porta 18089 livre)
"""
import base64, os, signal, socket, subprocess, sys, time, urllib.error, uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auth_lifecycle as A

A.NAME = 'arara-radar-test-' + uuid.uuid4().hex[:10]
A.PORT = 18089
A.BASE = f'http://127.0.0.1:{A.PORT}'
http, sql = A.http, A.sql


def sessao(email, role):
    _, segredo, _ = A.cadastrar(email, role, email.split('@')[0])
    st, c, _ = http('/api/v1/auth/login', {'email': email, 'senha': A.SENHA}); assert st == 200, (st, c)
    A.passou_o_tempo(email)
    st, c, h = http('/api/v1/auth/totp', {'mfaToken': c['mfaToken'], 'codigo': A.codigo_totp(segredo)}); assert st == 200, (st, c)
    return A.cookie_de(h)[0]


def cenario():
    # nichos e coleta (só serviço)
    st, n1, _ = http('/api/v1/radar/niches', {'slug': 'organizacao-casa', 'nome': 'Organização da casa', 'origem': 'SEED', 'score': 61.5}, bearer=True, method='PUT'); assert st == 200, (st, n1)
    st, n2, _ = http('/api/v1/radar/niches', {'slug': 'pets-pequenos', 'nome': 'Pets pequenos', 'origem': 'SUGERIDO', 'ativo': False, 'score': 72,
                                              'motivos': ['alta demanda', 'pouca concorrência']}, bearer=True, method='PUT'); assert st == 200, (st, n2)
    st, run, _ = http('/api/v1/radar/runs', {'fonte': 'google_trends', 'nicho': 'organizacao-casa'}, bearer=True); assert st == 201, (st, run)
    assert http('/api/v1/radar/runs', {'fonte': 'xx', 'nicho': 'nao-existe'}, bearer=True)[0] == 404
    itens = [{'termo': 'cabos', 'titulo': 'organizador de cabos magnético', 'url': 'https://exemplo.com/a', 'metricas': {'posicao': 1}},
             {'termo': 'cabos', 'titulo': 'velcro para cabos', 'metricas': {'posicao': 2}}]
    st, r, _ = http('/api/v1/radar/signals', {'runId': run['id'], 'itens': itens}, bearer=True); assert st == 200 and r['novos'] == 2, (st, r)
    st, r2, _ = http('/api/v1/radar/signals', {'runId': run['id'], 'itens': itens}, bearer=True); assert r2['novos'] == 0, 'repetir a coleta não duplica'
    assert http('/api/v1/radar/signals', {'runId': run['id'], 'itens': [{'titulo': 'x', 'url': 'http://inseguro.com'}]}, bearer=True)[0] == 400
    assert http('/api/v1/radar/runs/' + run['id'] + '/fim', {'status': 'OK', 'itens': 2}, bearer=True)[0] == 200
    assert http('/api/v1/radar/runs/' + run['id'] + '/fim', {'status': 'OK', 'itens': 2}, bearer=True)[0] == 409
    assert http('/api/v1/radar/signals', {'runId': run['id'], 'itens': itens}, bearer=True)[0] == 409, 'coleta encerrada não recebe sinais'

    prod = {'nicho': 'organizacao-casa', 'nome': 'Organizador de cabos magnético', 'marketplace': 'SHOPEE', 'url': 'https://shopee.com.br/produto-1',
            'preco': 39.9, 'avaliacao': 4.8, 'vendas': 1200, 'comissaoPct': 8, 'imagemUrl': 'https://exemplo.com/i.jpg', 'score': 77.5,
            'scoreDetalhe': {'demanda': 30, 'prova_social': 20}, 'sinaisIds': r['ids']}
    st, p, _ = http('/api/v1/radar/products', prod, bearer=True, method='PUT'); assert st == 200 and p['novo'] is True and p['status'] == 'NOVO', (st, p)
    assert http('/api/v1/radar/products', {**prod, 'url': 'http://sem-https.com'}, bearer=True, method='PUT')[0] == 400
    assert http('/api/v1/radar/products', {**prod, 'score': 120}, bearer=True, method='PUT')[0] == 400
    assert http('/api/v1/radar/products', {**prod, 'nicho': 'nao-existe'}, bearer=True, method='PUT')[0] == 404

    # usuários: lê, mas não escreve; só admin decide
    admin = sessao('admin@exemplo.com', 'ADMIN')
    comum = sessao('comum@exemplo.com', 'USER')
    for c in (admin, comum):
        assert http('/api/v1/radar/products', prod, cookie=c, method='PUT')[0] == 403, 'sessão não grava no Radar'
        assert http('/api/v1/radar/niches', {'slug': 'x-y', 'nome': 'Xy', 'origem': 'MANUAL'}, cookie=c, method='PUT')[0] == 403
    assert http('/api/v1/dashboard/radar/products', cookie=None)[0] == 401
    st, lista, _ = http('/api/v1/dashboard/radar/products', cookie=comum); assert st == 200 and len(lista['items']) == 1, (st, lista)
    item = lista['items'][0]; assert item['nicho'] == 'organizacao-casa' and item['scoreDetalhe']['demanda'] == 30 and item['score'] == 77.5, item
    st, nichos, _ = http('/api/v1/dashboard/radar/niches', cookie=comum); assert [n['slug'] for n in nichos['items']][0] == 'organizacao-casa'
    assert next(n for n in nichos['items'] if n['slug'] == 'organizacao-casa')['produtos'] == 1
    st, sug, _ = http('/api/v1/dashboard/radar/suggestions', cookie=comum); assert [s['slug'] for s in sug['items']] == ['pets-pequenos'], sug
    st, runs, _ = http('/api/v1/dashboard/radar/runs', cookie=comum); assert runs['items'][0]['fonte'] == 'google_trends' and runs['items'][0]['status'] == 'OK'
    assert http('/api/v1/dashboard/radar/products?nicho=nao-existe', cookie=comum)[1]['items'] == []
    assert http('/api/v1/dashboard/radar/products?status=ruim', cookie=comum)[0] == 400
    # paginação, total, busca e filtro por lista (072)
    for i in range(1, 6):
        http('/api/v1/radar/products', {**prod, 'marketplace': 'AMAZON', 'url': f'https://www.amazon.com.br/dp/B0TESTE{i:04d}', 'nome': f'Escorredor modelo {i} 100%_x', 'score': 50 - i,
             'scoreDetalhe': {'listas': ['amazon_bestsellers'] + (['amazon_new_releases'] if i % 2 else [])}, 'sinaisIds': None}, bearer=True, method='PUT')
    st, pg, _ = http('/api/v1/dashboard/radar/products?limit=2&offset=0', cookie=comum); assert st == 200 and pg['total'] == 6 and len(pg['items']) == 2, pg
    st, pg2, _ = http('/api/v1/dashboard/radar/products?limit=2&offset=4', cookie=comum); assert len(pg2['items']) == 2 and not ({i['id'] for i in pg['items']} & {i['id'] for i in pg2['items']})
    assert http('/api/v1/dashboard/radar/products?q=Escorredor', cookie=comum)[1]['total'] == 5
    assert http('/api/v1/dashboard/radar/products?q=100%25_x', cookie=comum)[1]['total'] == 5, 'curingas do LIKE são escapados'
    assert http('/api/v1/dashboard/radar/products?q=%25%25', cookie=comum)[1]['total'] == 0, 'só %% não casa tudo'
    assert http('/api/v1/dashboard/radar/products?lista=amazon_new_releases', cookie=comum)[1]['total'] == 3
    assert http('/api/v1/dashboard/radar/products?lista=qualquer', cookie=comum)[0] == 400
    assert http('/api/v1/dashboard/radar/products?offset=-1', cookie=comum)[0] == 400 and http('/api/v1/dashboard/radar/products?limit=201', cookie=comum)[0] == 400
    sql("delete from radar_product where url like '%B0TESTE%'")

    assert http(f"/api/v1/dashboard/radar/products/{item['id']}/decisao", {'status': 'APROVADO'}, cookie=comum)[0] == 403, 'usuário comum não decide'
    assert http(f"/api/v1/dashboard/radar/niches/{n2['id']}/ativo", {'ativo': True}, cookie=comum)[0] == 403
    assert http(f"/api/v1/dashboard/radar/products/{item['id']}/decisao", {'status': 'APROVADO'}, cookie=admin, csrf=False)[0] == 403, 'CSRF'
    assert http(f"/api/v1/dashboard/radar/products/{item['id']}/decisao", {'status': 'APROVADO'}, cookie=admin)[0] == 200
    # reenviar a coleta atualiza preço e score, mas preserva a decisão do operador
    st, p, _ = http('/api/v1/radar/products', {**prod, 'preco': 35.0, 'score': 80}, bearer=True, method='PUT')
    assert p['novo'] is False and p['status'] == 'APROVADO', p
    assert sql("select preco::text||'/'||score::text from radar_product") == '35.00/80.00'
    assert sql("select cardinality(sinais_ids) from radar_product") == '2'

    # VIROU_VIDEO exige projeto do próprio admin
    assert http(f"/api/v1/dashboard/radar/products/{item['id']}/decisao", {'status': 'VIROU_VIDEO'}, cookie=admin)[0] == 400
    assert http(f"/api/v1/dashboard/radar/products/{item['id']}/decisao", {'status': 'VIROU_VIDEO', 'projetoId': str(uuid.uuid4())}, cookie=admin)[0] == 404
    brief = {'produto': 'Organizador de cabos', 'uso': 'prender os cabos atrás da mesa do escritório', 'ideia': 'os cabos fazem greve', 'tom': 'caotico',
             'formato': '9:16', 'duracao': 30, 'preset': 'padrao'}
    st, proj, _ = http('/api/v1/dashboard/projects', brief, cookie=admin); assert st == 201
    assert http(f"/api/v1/dashboard/radar/products/{item['id']}/decisao", {'status': 'VIROU_VIDEO', 'projetoId': proj['id']}, cookie=comum)[0] == 403
    assert http(f"/api/v1/dashboard/radar/products/{item['id']}/decisao", {'status': 'VIROU_VIDEO', 'projetoId': proj['id']}, cookie=admin)[0] == 200
    assert http(f"/api/v1/dashboard/radar/products/{item['id']}/decisao", {'status': 'DESCARTADO'}, cookie=admin)[0] == 200
    assert http('/api/v1/dashboard/radar/products', cookie=comum)[1]['items'] == [], 'descartado some da lista padrão'
    assert len(http('/api/v1/dashboard/radar/products?status=DESCARTADO', cookie=comum)[1]['items']) == 1
    assert http(f"/api/v1/dashboard/radar/niches/{n2['id']}/ativo", {'ativo': True}, cookie=admin)[0] == 200
    assert http('/api/v1/dashboard/radar/suggestions', cookie=comum)[1]['items'] == [], 'nicho ligado deixa de ser sugestão'
    st, _, _ = http('/api/v1/radar/niches', {'slug': 'pets-pequenos', 'nome': 'Pets pequenos', 'origem': 'SUGERIDO', 'score': 74}, bearer=True, method='PUT')
    assert sql("select ativo from radar_niche where slug='pets-pequenos'") == 't', 'reenvio do worker não religa nem desliga o que o operador decidiu'
    for i in range(1, 6):
        http('/api/v1/radar/products', {**prod, 'marketplace': 'AMAZON', 'url': f'https://www.amazon.com.br/dp/B0TESTE{i:04d}', 'nome': f'Escorredor modelo {i}', 'sinaisIds': None}, bearer=True, method='PUT')
    # limpeza (só serviço): o velho sai, o novo, o aprovado e o ligado a vídeo ficam; a última coleta de cada fonte também
    assert http('/api/v1/radar/limpeza', cookie=comum, method='POST')[0] == 403 and http('/api/v1/radar/limpeza?dias=3', bearer=True, method='POST')[0] == 400
    sql("update radar_product set ultimo_visto=now()-interval '40 days' where url like '%B0TESTE000_'")   # 5 produtos antigos
    sql("update radar_product set status='APROVADO' where url like '%B0TESTE0001'")
    sql("update radar_signal set coletado_em=now()-interval '40 days'")
    sql("insert into radar_run(fonte,status,iniciado_em,terminou_em) values('fonte-velha','OK',now()-interval '40 days',now()-interval '40 days'),('fonte-velha','OK',now()-interval '50 days',now()-interval '50 days')")
    antes = int(sql("select count(*) from radar_product"))
    http('/api/v1/radar/niches', {'slug': 'sugerido-velho', 'nome': 'Sugerido velho', 'origem': 'SUGERIDO', 'ativo': False}, bearer=True, method='PUT')
    http('/api/v1/radar/niches', {'slug': 'sugerido-novo', 'nome': 'Sugerido novo', 'origem': 'SUGERIDO', 'ativo': False}, bearer=True, method='PUT')
    sql("update radar_niche set updated_at=now()-interval '40 days' where slug='sugerido-velho'")
    st, lim, _ = http('/api/v1/radar/limpeza?dias=30', bearer=True, method='POST'); assert st == 200 and lim['produtos'] == 4 and lim['sinais'] >= 1 and lim['coletas'] == 1 and lim['nichosSugeridos'] == 1, lim
    assert sql("select string_agg(slug,',') from radar_niche where slug like 'sugerido-%'") == 'sugerido-novo', 'sugerido recente fica'
    assert int(sql("select count(*) from radar_product")) == antes - 4 and sql("select count(*) from radar_product where url like '%B0TESTE0001'") == '1', 'aprovado e produto novo ficam'
    assert sql("select count(*) from radar_run where fonte='fonte-velha'") == '1', 'a última coleta de cada fonte fica'
    assert http('/api/v1/radar/limpeza?dias=30', bearer=True, method='POST')[1]['produtos'] == 0, 'repetir não apaga mais nada'
    print('OK: nichos, coletas, sinais idempotentes, produtos com upsert, leitura pelo painel, decisão só do admin e CSRF')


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
               'ARARA_API_TOKEN': A.TOKEN, 'ARARA_PORT': str(A.PORT), 'ARARA_VAULT_KEY': base64.b64encode(os.urandom(32)).decode()}
        process = subprocess.Popen(['/home/xande/.sdkman/candidates/maven/current/bin/mvn', '-o', '-q', '-f', 'api/pom.xml', 'spring-boot:run'],
                                   cwd=A.RAIZ, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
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
            os.killpg(process.pid, signal.SIGTERM)
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: os.killpg(process.pid, signal.SIGKILL); process.wait()
        subprocess.run(['docker', 'stop', A.NAME], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == '__main__':
    main()
