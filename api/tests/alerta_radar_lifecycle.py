"""Teste opt-in do alerta diário do Radar (marco 114).

Na raiz do repositório: python3 api/tests/alerta_radar_lifecycle.py   (Docker, Java 21 e porta 18096 livre)
"""
import sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import radar_lifecycle as R
A = R.A
A.PORT = 18096
A.BASE = f'http://127.0.0.1:{A.PORT}'
A.EXTRA_ENV = {'ARARA_ALERTA_RADAR_ATIVO': 'true', 'ARARA_ALERTA_RADAR_ATRASO_MS': '1000', 'ARARA_ALERTA_RADAR_POLL_MS': '1500'}
http, sql = A.http, A.sql


def cenario():
    http('/api/v1/radar/niches', {'slug': 'casa', 'nome': 'Casa', 'origem': 'SEED', 'score': 60}, bearer=True, method='PUT')
    for i, (nome, score) in enumerate([('Produto bom', 90), ('Produto médio', 70), ('Produto fraco', 40), ('Produto extra', 30)], 1):
        assert http('/api/v1/radar/products', {'nicho': 'casa', 'nome': nome, 'marketplace': 'SHOPEE', 'url': f'https://shopee.com.br/p-{i}',
                                               'preco': 30 + i, 'avaliacao': 4.5, 'vendas': 100, 'comissaoPct': 8, 'score': score}, bearer=True, method='PUT')[0] == 200
    R.sessao('admin@exemplo.com', 'ADMIN')
    R.sessao('cliente@exemplo.com', 'USER'); R.sessao('sem@exemplo.com', 'USER'); R.sessao('semzap@exemplo.com', 'USER')
    sql("update app_user set frentes='{RADAR}' where email in ('cliente@exemplo.com','semzap@exemplo.com')")
    sql("update app_user set frentes='{VIDEO3D}' where email='sem@exemplo.com'")
    ped = "insert into purchase_order(id,token_hash,plan_code,email,telefone,aceite_whatsapp_em,codigo,status,valor_centavos,idem_key,aceite_termos_em) select gen_random_uuid(),repeat('{h}',64),code,'{e}','5511999998888',now(),'ARA-{c}-BBBB','PAGO',100,gen_random_uuid(),now() from plan limit 1"
    sql(ped.format(h='a', e='cliente@exemplo.com', c='AAAA'))
    sql(ped.format(h='b', e='sem@exemplo.com', c='CCCC'))
    q = lambda s: sql(s).strip()
    for _ in range(30):
        if q("select count(*) from email_outbox where canal='WHATSAPP' and assunto like '%achados do Radar%'") != '0': break
        time.sleep(1)
    time.sleep(4)  # outros ciclos não repetem
    assert q("select count(*) from email_outbox where canal='WHATSAPP' and assunto like '%achados do Radar%'") == '1', 'só o cliente com Radar e WhatsApp; uma vez por dia'
    corpo = q("select corpo from email_outbox where assunto like '%achados do Radar%'")
    assert '*🔎 Radar de hoje*' in corpo and '*1. Produto bom*' in corpo and 'comissão R$' in corpo and 'https://shopee.com.br/p-1' in corpo, corpo
    assert '*4.' not in corpo and 'Produto extra' not in corpo, 'só os 3 melhores'
    assert q("select count(*) from alerta_radar_produto") == '3' and q("select achados from alerta_radar_enviado") == '3'
    # o resumo das 20h não repete o que o alerta já mostrou
    assert q("select count(*) from alerta_radar_produto a join app_user u on u.id=a.user_id where u.email='cliente@exemplo.com'") == '3'
    print('alerta do Radar OK')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
