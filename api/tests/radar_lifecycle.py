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
    sql("update app_user set frentes='{RADAR,VIDEO3D}' where email='comum@exemplo.com'")   # convite padrão só traz o vídeo 3D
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

    dec = lambda c, status, **k: http(f"/api/v1/dashboard/radar/products/{item['id']}/decisao", {'status': status, **k}, cookie=c)
    assert http(f"/api/v1/dashboard/radar/niches/{n2['id']}/ativo", {'ativo': True}, cookie=comum)[0] == 403, 'curadoria do catálogo é do admin'
    assert http(f"/api/v1/dashboard/radar/products/{item['id']}/decisao", {'status': 'APROVADO'}, cookie=admin, csrf=False)[0] == 403, 'CSRF'
    assert http(f"/api/v1/dashboard/radar/products/{item['id']}/decisao", {'status': 'APROVADO'}, bearer=True)[0] == 403, 'o serviço não decide'
    assert dec(admin, 'APROVADO')[0] == 200
    # decisão é por usuário: o admin aprovou; o comum continua vendo o produto como NOVO
    assert http('/api/v1/dashboard/radar/products?status=ATIVOS', cookie=admin)[1]['total'] == 1 and http('/api/v1/dashboard/radar/products?status=ATIVOS', cookie=comum)[1]['total'] == 0
    assert http('/api/v1/dashboard/radar/products?status=NOVO', cookie=admin)[1]['total'] == 0 and http('/api/v1/dashboard/radar/products?status=NOVO', cookie=comum)[1]['total'] == 1
    assert http('/api/v1/dashboard/radar/products', cookie=admin)[1]['items'][0]['status'] == 'APROVADO'
    # reenviar a coleta atualiza preço e score, mas preserva a decisão do usuário
    st, p, _ = http('/api/v1/radar/products', {**prod, 'preco': 35.0, 'score': 80}, bearer=True, method='PUT')
    assert p['novo'] is False, p
    assert http('/api/v1/dashboard/radar/products?status=APROVADO', cookie=admin)[1]['total'] == 1
    assert sql("select preco::text||'/'||score::text from radar_product") == '35.00/80.00'
    assert sql("select cardinality(sinais_ids) from radar_product") == '2'
    assert dec(admin, 'NOVO')[0] == 200 and http('/api/v1/dashboard/radar/products?status=NOVO', cookie=admin)[1]['total'] == 1, 'NOVO desfaz a decisão'
    assert dec(admin, 'APROVADO')[0] == 200

    # VIROU_VIDEO exige projeto do próprio usuário
    assert dec(admin, 'VIROU_VIDEO')[0] == 400 and dec(admin, 'VIROU_VIDEO', projetoId=str(uuid.uuid4()))[0] == 404
    brief = {'produto': 'Organizador de cabos', 'uso': 'prender os cabos atrás da mesa do escritório', 'ideia': 'os cabos fazem greve', 'tom': 'caotico',
             'formato': '9:16', 'duracao': 30, 'preset': 'padrao'}
    st, proj, _ = http('/api/v1/dashboard/projects', brief, cookie=admin); assert st == 201
    assert dec(comum, 'VIROU_VIDEO', projetoId=proj['id'])[0] == 404, 'projeto de outro usuário'
    assert dec(admin, 'VIROU_VIDEO', projetoId=proj['id'])[0] == 200 and http('/api/v1/dashboard/radar/products?status=ATIVOS', cookie=admin)[1]['total'] == 1
    assert dec(admin, 'DESCARTADO')[0] == 200
    assert http('/api/v1/dashboard/radar/products', cookie=admin)[1]['items'] == [], 'descartado some da lista padrão do próprio usuário'
    assert len(http('/api/v1/dashboard/radar/products', cookie=comum)[1]['items']) == 1, 'mas não some para os outros'
    assert len(http('/api/v1/dashboard/radar/products?status=DESCARTADO', cookie=admin)[1]['items']) == 1
    assert dec(admin, 'APROVADO')[0] == 200

    # acompanhar nicho sugerido (por usuário) e produtos ligados ao grupo
    assert http('/api/v1/radar/niches', {'slug': 'pets-pequenos', 'nome': 'Pets pequenos', 'origem': 'SUGERIDO', 'score': 74, 'produtosIds': [item['id']]}, bearer=True, method='PUT')[0] == 200
    assert sql("select ativo from radar_niche where slug='pets-pequenos'") == 'f', 'reenvio do worker não mexe na curadoria'
    assert http('/api/v1/radar/niches', {'slug': 'pets-pequenos', 'nome': 'Pets pequenos', 'origem': 'SUGERIDO', 'produtosIds': ['x'] }, bearer=True, method='PUT')[0] == 400
    assert [s['slug'] for s in http('/api/v1/dashboard/radar/suggestions', cookie=admin)[1]['items']] == ['pets-pequenos']
    assert not any(n['slug'] == 'pets-pequenos' for n in http('/api/v1/dashboard/radar/niches', cookie=admin)[1]['items']), 'só aparece como nicho depois de acompanhar'
    assert http(f"/api/v1/dashboard/radar/niches/{n2['id']}/seguir", {'seguir': True}, cookie=admin, csrf=False)[0] == 403
    st, seg, _ = http(f"/api/v1/dashboard/radar/niches/{n2['id']}/seguir", {'seguir': True}, cookie=admin); assert st == 200 and seg['produtos'] == 1 and seg['seguindo'], seg
    assert http(f"/api/v1/dashboard/radar/niches/{n2['id']}/seguir", {'seguir': True}, cookie=admin)[0] == 200, 'repetir é inofensivo'
    assert http('/api/v1/dashboard/radar/suggestions', cookie=admin)[1]['items'] == [] and len(http('/api/v1/dashboard/radar/suggestions', cookie=comum)[1]['items']) == 1, 'acompanhar é por usuário'
    mine = next(n for n in http('/api/v1/dashboard/radar/niches', cookie=admin)[1]['items'] if n['slug'] == 'pets-pequenos'); assert mine['produtos'] == 1 and mine['seguindo']
    assert http('/api/v1/dashboard/radar/products?subnicho=pets-pequenos', cookie=admin)[1]['total'] == 1 and http('/api/v1/dashboard/radar/products?subnicho=outro-nicho', cookie=admin)[1]['total'] == 0
    assert http(f"/api/v1/dashboard/radar/niches/{uuid.uuid4()}/seguir", {'seguir': True}, cookie=admin)[0] == 404
    assert http(f"/api/v1/dashboard/radar/niches/{n2['id']}/seguir", {'seguir': False}, cookie=admin)[1]['seguindo'] is False
    http(f"/api/v1/dashboard/radar/niches/{n2['id']}/seguir", {'seguir': True}, cookie=admin)
    for i in range(1, 6):
        http('/api/v1/radar/products', {**prod, 'marketplace': 'AMAZON', 'url': f'https://www.amazon.com.br/dp/B0TESTE{i:04d}', 'nome': f'Escorredor modelo {i}', 'sinaisIds': None}, bearer=True, method='PUT')
    # limpeza (só serviço): o velho sai, o novo, o aprovado e o ligado a vídeo ficam; a última coleta de cada fonte também
    assert http('/api/v1/radar/limpeza', cookie=comum, method='POST')[0] == 403 and http('/api/v1/radar/limpeza?dias=3', bearer=True, method='POST')[0] == 400
    sql("update radar_product set ultimo_visto=now()-interval '40 days' where url like '%B0TESTE000_'")   # 5 produtos antigos
    sql("update radar_product set subnicho_id=null")
    sql("insert into radar_decision(user_id,product_id,status) select (select id from app_user where email='admin@exemplo.com'), id, 'APROVADO' from radar_product where url like '%B0TESTE0001'")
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
    agenda_e_link(admin, comum, prod)
    print('OK: nichos, coletas, sinais idempotentes, produtos com upsert, leitura pelo painel, decisão só do admin e CSRF')
    print('OK: agenda da coleta (vez, lease, rodar agora, só admin), comissão com origem e valor, link de afiliado e preferências de cada cliente')


def agenda_e_link(admin, comum, prod):
    # comissão: origem e valor em R$ na listagem
    amz = {**prod, 'marketplace': 'AMAZON', 'url': 'https://www.amazon.com.br/dp/B0ABCDEF12', 'preco': 50, 'comissaoPct': 8, 'comissaoOrigem': 'TABELA', 'score': 90}
    assert http('/api/v1/radar/products', amz, bearer=True, method='PUT')[0] == 200
    assert http('/api/v1/radar/products', {**amz, 'comissaoOrigem': 'CHUTE'}, bearer=True, method='PUT')[0] == 400
    it = next(i for i in http('/api/v1/dashboard/radar/products', cookie=admin)[1]['items'] if i['marketplace'] == 'AMAZON')
    assert it['comissaoOrigem'] == 'TABELA' and float(it['comissaoValor']) == 4.0, it
    shp = next(i for i in http('/api/v1/dashboard/radar/products', cookie=admin)[1]['items'] if i['marketplace'] == 'SHOPEE')
    assert shp['comissaoOrigem'] == 'API', shp
    # link de afiliado: exige a frente LINK e a credencial da loja
    assert http(f"/api/v1/dashboard/radar/products/{it['id']}/link", {}, cookie=comum)[0] == 403
    st, d, _ = http(f"/api/v1/dashboard/radar/products/{it['id']}/link", {}, cookie=admin); assert st == 409 and 'SEM_CREDENCIAL' in d['message'], (st, d)
    assert http('/api/v1/me/integracoes/amazon/credenciais', {'campos': {'tag': 'admin-20'}}, cookie=admin, method='PUT')[0] == 200
    st, d, _ = http(f"/api/v1/dashboard/radar/products/{it['id']}/link", {}, cookie=admin)
    assert st == 200 and d['url'] == 'https://www.amazon.com.br/dp/B0ABCDEF12?tag=admin-20' and d['conversor'] == 'AMAZON', (st, d)
    assert sql(f"select status from radar_decision where product_id='{it['id']}'") == 'APROVADO'
    # agenda: só admin lê e muda; o serviço pergunta a vez e pega o lease
    assert http('/api/v1/dashboard/admin/radar/agenda', cookie=comum)[0] == 403
    st, ag, _ = http('/api/v1/dashboard/admin/radar/agenda', cookie=admin); assert st == 200 and ag['horarios'] == ['04:30'] and ag['lumi'] is True, ag
    assert http('/api/v1/dashboard/admin/radar/agenda', {'ativo': True, 'horarios': ['25:00'], 'fontes': ['amazon_br'], 'lumi': True}, cookie=admin, method='PUT')[0] == 400
    assert http('/api/v1/dashboard/admin/radar/agenda', {'ativo': True, 'horarios': ['04:30'], 'fontes': ['tiktok'], 'lumi': True}, cookie=admin, method='PUT')[0] == 400
    st, ag, _ = http('/api/v1/dashboard/admin/radar/agenda', {'ativo': True, 'horarios': ['23:59', '00:00'], 'fontes': ['amazon_br', 'shopee_feed'], 'lumi': False}, cookie=admin, method='PUT')
    assert st == 200 and ag['horarios'] == ['00:00', '23:59'] and ag['fontes'] == ['shopee_feed', 'amazon_br'], ag
    assert http('/api/v1/radar/agenda/vez', {'dono': 'x'}, cookie=admin)[0] == 403
    st, v, _ = http('/api/v1/radar/agenda/vez', {'dono': 'host:1'}, bearer=True)
    assert st == 200 and v['rodar'] is True and v['fontes'] == ['amazon_br', 'shopee_feed'] and v['lumi'] is False, v   # 00:00 de hoje já passou
    assert http('/api/v1/radar/agenda/vez', {'dono': 'host:2'}, bearer=True)[1] == {'rodar': False, 'motivo': 'outra coleta em andamento'}
    assert http('/api/v1/radar/agenda/fim', {'status': 'OK', 'dono': 'host:2'}, bearer=True)[0] == 409, 'só o dono do lease encerra'
    # progresso: só o dono informa; o painel vê a etapa e os produtos atualizados desde o início, por loja
    prog = {'etapa': 'amazon_br', 'indice': 2, 'total': 5, 'passos': {'semear': {'status': 'OK', 's': 3}}}
    assert http('/api/v1/radar/agenda/progresso', {'dono': 'host:2', 'progresso': prog}, bearer=True)[0] == 409
    assert http('/api/v1/radar/agenda/progresso', {'dono': 'host:1', 'progresso': prog}, cookie=admin)[0] == 403
    assert http('/api/v1/radar/agenda/progresso', {'dono': 'host:1', 'progresso': prog}, bearer=True)[0] == 200
    assert http('/api/v1/radar/products', {**amz, 'preco': 51}, bearer=True, method='PUT')[0] == 200
    st, ag, _ = http('/api/v1/dashboard/admin/radar/agenda', cookie=admin)
    assert ag['progresso']['etapa'] == 'amazon_br' and ag['progresso']['passos']['semear']['status'] == 'OK' and ag['atualizadosPorLoja'] == {'AMAZON': 1}, ag
    assert http('/api/v1/radar/agenda/fim', {'status': 'PARCIAL', 'dono': 'host:1', 'resumo': {'amazon_br': {'status': 'OK'}}}, bearer=True)[0] == 200
    st, v, _ = http('/api/v1/radar/agenda/vez', {'dono': 'host:1'}, bearer=True); assert v['rodar'] is False and v['motivo'] == 'fora do horário', v
    st, ag, _ = http('/api/v1/dashboard/admin/radar/agenda', cookie=admin); assert ag['progresso'] is None and ag['atualizadosPorLoja'] == {}, ag
    assert http('/api/v1/dashboard/admin/radar/rodar-agora', {}, cookie=admin)[1]['pedirAgora'] is True
    st, v, _ = http('/api/v1/radar/agenda/vez', {'dono': 'host:1'}, bearer=True); assert v['rodar'] is True and v['pedido'] is True, v
    # lease vencido: a próxima pergunta marca a anterior como interrompida e roda de novo (pedido)
    sql("update radar_agenda set rodando_desde=now()-interval '4 hours', pedir_agora=true")
    st, v, _ = http('/api/v1/radar/agenda/vez', {'dono': 'host:3'}, bearer=True); assert v['rodar'] is True, v
    st, ag, _ = http('/api/v1/dashboard/admin/radar/agenda', cookie=admin); assert ag['ultimaStatus'] == 'INTERROMPIDA' and ag['rodandoDesde'], ag
    http('/api/v1/dashboard/admin/radar/agenda', {'ativo': False, 'horarios': ['00:00'], 'fontes': ['amazon_br'], 'lumi': True}, cookie=admin, method='PUT')
    http('/api/v1/radar/agenda/fim', {'status': 'OK', 'dono': 'host:3'}, bearer=True)
    sql("update radar_agenda set ultima_inicio=now()-interval '2 days'")
    assert http('/api/v1/radar/agenda/vez', {'dono': 'h'}, bearer=True)[1]['motivo'] == 'agenda desligada'
    preferencias(admin, comum)


def preferencias(admin, comum):
    # cada cliente escolhe o que vê: lojas, nichos, preço e comissão mínima (a coleta continua uma só)
    base = '/api/v1/dashboard/radar/preferencias'
    st, pr, _ = http(base, cookie=comum); assert st == 200 and pr['lojas'] == ['SHOPEE', 'AMAZON', 'MERCADO_LIVRE'] and pr['achadosPorDia'] == 3, pr
    antes = http('/api/v1/dashboard/radar/products', cookie=comum)[1]
    assert {i['marketplace'] for i in antes['items']} == {'SHOPEE', 'AMAZON'} and antes['preferencias'] is True, antes
    for ruim in ({'lojas': []}, {'lojas': ['EBAY']}, {'precoMin': 50, 'precoMax': 10}, {'comissaoMinPct': 101}, {'achadosPorDia': 11}, {'nichos': ['nao-existe']}):
        st, d, _ = http(base, ruim, cookie=comum, method='PUT'); assert st == 400 and d.get('message'), (ruim, st, d)
    st, pr, _ = http(base, {'lojas': ['AMAZON'], 'nichos': ['organizacao-casa'], 'precoMax': 100, 'comissaoMinPct': 5, 'achadosPorDia': 5}, cookie=comum, method='PUT')
    assert st == 200 and pr['lojas'] == ['AMAZON'] and pr['nichos'] == ['organizacao-casa'] and float(pr['precoMax']) == 100, pr
    st, lista, _ = http('/api/v1/dashboard/radar/products', cookie=comum)
    assert lista['items'] and {i['marketplace'] for i in lista['items']} == {'AMAZON'}, lista
    assert http(base, {'lojas': ['AMAZON'], 'comissaoMinPct': 9}, cookie=comum, method='PUT')[0] == 200
    assert http('/api/v1/dashboard/radar/products', cookie=comum)[1]['items'] == [], 'Amazon a 8% fica abaixo da comissão mínima'
    assert len(http('/api/v1/dashboard/radar/products?todas=true', cookie=comum)[1]['items']) == len(antes['items']), 'todas=true ignora as preferências'
    assert {i['marketplace'] for i in http('/api/v1/dashboard/radar/products', cookie=admin)[1]['items']} == {'SHOPEE', 'AMAZON'}, 'preferência é de cada um'
    sql("update app_user set frentes='{VIDEO3D}' where email='comum@exemplo.com'")
    assert http(base, cookie=comum)[0] == 403 and http(base, {'lojas': ['AMAZON']}, cookie=comum, method='PUT')[0] == 403
    sql("update app_user set frentes='{RADAR,VIDEO3D}' where email='comum@exemplo.com'")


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
               'ARARA_API_TOKEN': A.TOKEN, 'ARARA_PORT': str(A.PORT), 'ARARA_VAULT_KEY': base64.b64encode(os.urandom(32)).decode(), **getattr(A, 'EXTRA_ENV', {})}
        process = subprocess.Popen(['/home/xande/.sdkman/candidates/maven/current/bin/mvn', '-o', '-q', '-f', 'api/pom.xml', 'spring-boot:run'],
                                   cwd=A.RAIZ, env=env, stdout=open(os.environ['ARARA_TEST_LOG'], 'w') if os.environ.get('ARARA_TEST_LOG') else subprocess.DEVNULL, stderr=subprocess.STDOUT if os.environ.get('ARARA_TEST_LOG') else subprocess.DEVNULL, start_new_session=True)
        for _ in range(120):
            if process.poll() is not None: raise RuntimeError('API não iniciou')
            try:
                if http('/api/v1/projects/00000000-0000-0000-0000-000000000000', bearer=True)[0] == 404: break
            except (OSError, urllib.error.URLError): pass
            time.sleep(.5)
        else: raise RuntimeError('Tempo de inicialização excedido')
        cenario()
    finally:
        if process and process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: os.killpg(process.pid, signal.SIGKILL); process.wait()
        subprocess.run(['docker', 'stop', A.NAME], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == '__main__':
    main()
