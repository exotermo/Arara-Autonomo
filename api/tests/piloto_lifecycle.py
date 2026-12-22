"""Teste opt-in do Piloto de afiliado assistido (marco 113).

Na raiz do repositório: python3 api/tests/piloto_lifecycle.py   (Docker, Java 21 e porta 18095 livre)
"""
import sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import radar_lifecycle as R
A = R.A
A.PORT = 18095
A.BASE = f'http://127.0.0.1:{A.PORT}'
A.EXTRA_ENV = {'ARARA_PILOTO_ATIVO': 'true', 'ARARA_PILOTO_HORA_MIN': '0', 'ARARA_PILOTO_ATRASO_MS': '1000', 'ARARA_PILOTO_POLL_MS': '1500'}
http, sql = A.http, A.sql


def cenario():
    http('/api/v1/radar/niches', {'slug': 'casa', 'nome': 'Casa', 'origem': 'SEED', 'score': 60}, bearer=True, method='PUT')
    for i, (nome, score) in enumerate([('Produto bom', 90), ('Produto médio', 70), ('Produto fraco', 40)], 1):
        st, _, _ = http('/api/v1/radar/products', {'nicho': 'casa', 'nome': nome, 'marketplace': 'SHOPEE', 'url': f'https://shopee.com.br/p-{i}',
                                                   'preco': 30 + i, 'avaliacao': 4.5, 'vendas': 100, 'comissaoPct': 8, 'score': score}, bearer=True, method='PUT')
        assert st == 200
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
    assert q("select count(*) from content_project p join app_user u on u.id=p.owner_id where u.email='sem@exemplo.com'") == '0', 'quem não ligou não recebe'
    print('piloto OK')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
