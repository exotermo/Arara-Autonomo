"""Teste opt-in do Piloto de afiliado assistido (marco 113).

Na raiz do repositório: python3 api/tests/piloto_lifecycle.py   (Docker, Java 21 e porta 18095 livre)
"""
import sys, time, uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import radar_lifecycle as R
A = R.A
A.PORT = 18095
A.BASE = f'http://127.0.0.1:{A.PORT}'
A.EXTRA_ENV = {'ARARA_PILOTO_ATIVO': 'true', 'ARARA_PILOTO_HORA_MIN': '0', 'ARARA_PILOTO_ATRASO_MS': '1000', 'ARARA_PILOTO_POLL_MS': '1500', 'ARARA_IDEIA_PRAZO_POLL_MS': '1000', 'ARARA_IDEIA_PRAZO_ATRASO_MS': '1000'}
http, sql = A.http, A.sql


def cenario():
    http('/api/v1/radar/niches', {'slug': 'casa', 'nome': 'Casa', 'origem': 'SEED', 'score': 60}, bearer=True, method='PUT')
    for i, (nome, score) in enumerate([('Produto bom', 90), ('Produto médio', 70), ('Produto fraco', 40)], 1):
        st, _, _ = http('/api/v1/radar/products', {'nicho': 'casa', 'nome': nome, 'marketplace': 'SHOPEE', 'url': f'https://shopee.com.br/p-{i}',
                                                   'preco': 30 + i, 'avaliacao': 4.5, 'vendas': 100, 'comissaoPct': 8, 'score': score}, bearer=True, method='PUT')
        assert st == 200
    # ideia do produto (gerada no host olhando a foto): só o serviço lista e grava; o piloto usa a ideia do produto
    assert http('/api/v1/radar/ideias/pendentes')[0] == 401
    st, pend, _ = http('/api/v1/radar/ideias/pendentes?limite=5', bearer=True); assert st == 200 and pend['items'] == [], 'sem foto não entra na fila'
    bom = sql("select id from radar_product where nome='Produto bom'").strip()
    sql(f"update radar_product set imagem_url='https://exemplo.com/foto.jpg' where id='{bom}'")
    st, pend, _ = http('/api/v1/radar/ideias/pendentes?limite=5', bearer=True); assert [i['nome'] for i in pend['items']] == ['Produto bom'], pend
    assert http(f'/api/v1/radar/products/{bom}/ideia', {'uso': 'curto', 'ideia': 'curto'}, bearer=True, method='PUT')[0] == 400
    assert http(f'/api/v1/radar/products/{uuid.uuid4()}/ideia', {'uso': 'Serve para organizar o dia a dia', 'ideia': 'Ideia específica qualquer'}, bearer=True, method='PUT')[0] == 404
    IDEIA = 'A caneca esfria três vezes na reunião até a térmica salvar o café'
    assert http(f'/api/v1/radar/products/{bom}/ideia', {'uso': 'Mantém a bebida quente por horas', 'ideia': IDEIA}, bearer=True, method='PUT')[0] == 200
    assert http('/api/v1/radar/ideias/pendentes', bearer=True)[1]['items'] == [], 'com ideia sai da fila'
    # configuração da geração de ideias pela plataforma: só administrador mexe, o worker (serviço) lê
    admin = R.sessao('admin@exemplo.com', 'ADMIN')
    URL = '/api/v1/dashboard/admin/radar/ideias'
    st, cfg, _ = http(URL, cookie=admin); assert st == 200 and cfg['ativo'] is True and cfg['maxPorRodada'] == 8 and cfg['modelo'] == 'sonnet' and cfg['comIdeia'] == 1, (st, cfg)
    novo = {'ativo': True, 'maxPorRodada': 5, 'modelo': 'haiku', 'tom': 'sério e direto', 'orientacoes': 'Evite humor com crianças'}
    for ruim in ({**novo, 'modelo': 'gpt'}, {**novo, 'maxPorRodada': 99}, {**novo, 'tom': ''}, {**novo, 'orientacoes': 'x' * 1001}):
        assert http(URL, ruim, cookie=admin, method='PUT')[0] == 400, ruim
    assert http(URL, novo, cookie=admin, method='PUT')[1]['modelo'] == 'haiku'
    assert http('/api/v1/radar/ideias/config', bearer=True)[1] == {'ativo': True, 'maxPorRodada': 5, 'modelo': 'haiku', 'tom': 'sério e direto', 'orientacoes': 'Evite humor com crianças'}
    assert http('/api/v1/radar/ideias/config', cookie=admin)[0] == 403, 'a leitura do worker é só do serviço'
    assert http('/api/v1/radar/credenciais/shopee')[0] == 401 and http('/api/v1/radar/credenciais/shopee', cookie=admin)[0] == 403, 'só o serviço lê a credencial da Shopee'
    assert http('/api/v1/radar/credenciais/shopee?presenca=true', bearer=True)[0] == 404, 'sem credencial cadastrada'
    comum = R.sessao('comum@exemplo.com', 'USER')
    assert http(URL, cookie=comum)[0] == 403 and http(URL, novo, cookie=comum, method='PUT')[0] == 403
    st, r, _ = http(URL + '/refazer', {}, cookie=admin); assert st == 200 and r['apagadas'] == 1 and r['semIdeia'] == 1, r
    assert http(f'/api/v1/radar/products/{bom}/ideia', {'uso': 'Mantém a bebida quente por horas', 'ideia': IDEIA}, bearer=True, method='PUT')[0] == 200   # volta a ter ideia para o piloto abaixo
    cliente = R.sessao('cliente@exemplo.com', 'USER')
    sem = R.sessao('sem@exemplo.com', 'USER')
    sql("update app_user set frentes='{RADAR,VIDEO3D}' where email='cliente@exemplo.com'")
    sql("update app_user set frentes='{VIDEO3D}' where email='sem@exemplo.com'")
    assert http('/api/v1/dashboard/piloto', cookie=None)[0] == 401
    assert http('/api/v1/dashboard/piloto', cookie=sem)[0] == 403, 'sem Radar não vê o piloto'
    assert http('/api/v1/dashboard/piloto', {'ativo': True, 'videosPorDia': 1}, cookie=sem, method='PUT')[0] == 403
    st, c, _ = http('/api/v1/dashboard/piloto', cookie=cliente); assert st == 200 and c['ativo'] is False and c['videosPorDia'] == 1 and c['disponivel'] is True, (st, c)
    assert http('/api/v1/dashboard/piloto', {'ativo': True, 'videosPorDia': 9}, cookie=cliente, method='PUT')[0] == 400
    st, c, _ = http('/api/v1/dashboard/piloto', {'ativo': True, 'videosPorDia': 2}, cookie=cliente, method='PUT'); assert st == 200 and c['ativo'] is True and c['videosPorDia'] == 2, (st, c)

    for _ in range(30):
        n = sql("select count(*) from content_project p join app_user u on u.id=p.owner_id where u.email='cliente@exemplo.com'").strip()
        if n != '0': break
        time.sleep(1)
    time.sleep(3)  # um segundo ciclo não pode criar mais
    q = lambda s: sql(s).strip()
    assert q("select count(*) from content_project p join app_user u on u.id=p.owner_id where u.email='cliente@exemplo.com' and p.origin='AFILIADO'") == '2', 'dois vídeos por dia, uma vez só'
    assert q("select count(*) from content_project p join app_user u on u.id=p.owner_id where u.email='cliente@exemplo.com' and p.status='WAITING_TOPIC_APPROVAL'") == '2', 'tema espera aprovação'
    assert q("select string_agg(p.nome,',' order by p.score desc) from radar_decision d join radar_product p on p.id=d.product_id join app_user u on u.id=d.user_id where u.email='cliente@exemplo.com' and d.status='VIROU_VIDEO'") == 'Produto bom,Produto médio', 'pega os melhores'
    assert IDEIA in q("select p.topic from content_project p join app_user u on u.id=p.owner_id where u.email='cliente@exemplo.com' and p.topic like 'Produto bom%'"), 'usa a ideia gerada'
    assert 'caótico' in q("select p.topic from content_project p join app_user u on u.id=p.owner_id where u.email='cliente@exemplo.com' and p.topic like 'Produto médio%'"), 'sem ideia gerada, cai na genérica'
    assert q("select count(*) from content_project p join app_user u on u.id=p.owner_id where u.email='sem@exemplo.com'") == '0', 'quem não ligou não recebe'
    # ideia sob demanda: o projeto espera a ideia e a aprovação do tema abre assim que ela chega (ou pelo prazo, com a frase padrão)
    fraco = q("select id from radar_product where nome='Produto fraco'")
    sql("update radar_product set imagem_url='https://x.test/f.jpg' where nome='Produto fraco'")
    dono = q("select id from app_user where email='cliente@exemplo.com'")
    def espera(criado):
        pid = str(uuid.uuid4())
        sql(f"insert into content_project(id,topic,status,script_briefing,brief,origin,owner_id,created_at) values('{pid}','Produto fraco — x','DRAFT','Uso real: uso padrão. Ideia: padrão.','{{\"produto\":\"Produto fraco\",\"uso\":\"uso padrão\",\"ideia\":\"padrão\",\"aguardaIdeia\":true}}','AFILIADO','{dono}',{criado})")
        return pid
    novo = espera('now()')
    sql(f"insert into radar_decision(user_id,product_id,status,projeto_id) values('{dono}','{fraco}','VIROU_VIDEO','{novo}') on conflict (user_id,product_id) do update set projeto_id=excluded.projeto_id")
    time.sleep(2)
    assert q(f"select status from content_project where id='{novo}'") == 'DRAFT', 'espera a ideia'
    urg = http('/api/v1/radar/ideias/pendentes?urgentes=true', bearer=True)[1]['items']
    assert [i['nome'] for i in urg] == [], 'sem pedido registrado nem sugestão, a fila urgente está vazia'
    sql(f"update radar_product set ideia_pedida_em=now() where id='{fraco}'")
    assert [i['nome'] for i in http('/api/v1/radar/ideias/pendentes?urgentes=true', bearer=True)[1]['items']] == ['Produto fraco'], 'pedido entra na fila urgente'
    assert http(f'/api/v1/radar/products/{fraco}/ideia', {'uso': 'Organiza a bancada da cozinha', 'ideia': 'Ideia nova só para este produto'}, bearer=True, method='PUT')[0] == 200
    assert q(f"select status from content_project where id='{novo}'") == 'WAITING_TOPIC_APPROVAL', 'ideia chegou, tema abre'
    assert 'Ideia nova só para este produto' in q(f"select topic from content_project where id='{novo}'") and q(f"select brief ? 'aguardaIdeia' from content_project where id='{novo}'") == 'f'
    velho = espera("now() - interval '10 minutes'")
    for _ in range(15):
        if q(f"select status from content_project where id='{velho}'") != 'DRAFT': break
        time.sleep(1)
    assert q(f"select status from content_project where id='{velho}'") == 'WAITING_TOPIC_APPROVAL', 'prazo vencido abre com a frase padrão'
    assert 'caótico' in q(f"select topic from content_project where id='{velho}'")
    print('piloto OK')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
