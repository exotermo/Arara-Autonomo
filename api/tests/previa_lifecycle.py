"""Teste opt-in da prévia gratuita do visitante (marco 087): e-mail, vaga do dia, projeto na esteira, vídeo com marca d'água.

Na raiz do repositório: python3 api/tests/previa_lifecycle.py   (Docker, Java 21 e portas 18094, 18098 e 18099 livres)
"""
import re, socketserver, sys, threading, urllib.error, urllib.request, uuid
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auth_lifecycle as A
import radar_lifecycle as R
import pagamento_lifecycle as P

A.NAME = 'arara-previa-test-' + uuid.uuid4().hex[:10]
A.PORT = 18094
A.BASE = f'http://127.0.0.1:{A.PORT}'
http, sql, esperar, emails = A.http, A.sql, P.esperar, P.emails
PEDIDO = {'produto': 'Organizador de cabos', 'uso': 'prender os cabos atrás da mesa do escritório', 'aceiteTermos': True}
MP4 = b'\x00\x00\x00\x18ftypmp42' + b'0123456789' * 50


def token_de(para):
    assert esperar(lambda: any(e['to'] == para for e in emails)), 'e-mail não saiu: ' + para
    texto = next(e for e in emails if e['to'] == para)['texto']
    return re.search(r'#/previa/([A-Za-z0-9_-]{20,100})', texto).group(1)


def pedir(email, **extra): return http('/api/v1/public/previas', {**PEDIDO, 'email': email, **extra})


def cenario():
    srv = ThreadingHTTPServer(('127.0.0.1', P.MP_PORT), P.MP); threading.Thread(target=srv.serve_forever, daemon=True).start()
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    smtp = socketserver.ThreadingTCPServer(('127.0.0.1', P.SMTP_PORT), P.SMTP); threading.Thread(target=smtp.serve_forever, daemon=True).start()
    try: corpo()
    finally: srv.shutdown(); smtp.shutdown()


def corpo():
    admin = R.sessao('admin@exemplo.com', 'ADMIN')
    st, e, _ = http('/api/v1/public/previas/estado'); assert st == 200 and e['disponivel'] and e['vagasRestantes'] == 5, e
    assert pedir('a@exemplo.com', aceiteTermos=False)[0] == 400 and pedir('a@exemplo.com', uso='curto')[0] == 400 and pedir('nao-eh-email')[0] == 400
    assert http('/api/v1/public/previas', {**PEDIDO, 'email': 'a@exemplo.com'}, csrf=False)[0] == 403
    # pedido: a resposta não entrega o código (só quem tem o e-mail chega nele) e repetir não revela nem duplica
    st, r, _ = pedir('A@Exemplo.com'); assert st == 202 and r == {'ok': True}, (st, r)
    assert pedir('a@exemplo.com')[1] == {'ok': True}
    tok = token_de('a@exemplo.com'); assert len([m for m in emails if m['to'] == 'a@exemplo.com']) == 1, 'um e-mail por pedido'
    assert sql("select count(*) from preview_request where lower(email)='a@exemplo.com'") == '1'
    assert sql(f"select token_hash<>'{tok}' from preview_request where lower(email)='a@exemplo.com'") == 't'
    assert esperar(lambda: sql("select count(*) from email_outbox where status='PENDENTE' or link is not null") == '0'), 'link apagado depois do envio'
    # antes de confirmar: sem projeto, sem vaga, sem vídeo
    st, v, _ = http(f'/api/v1/public/previas/{tok}'); assert st == 200 and v['status'] == 'AGUARDANDO_EMAIL' and not v['videoDisponivel'], v
    assert http('/api/v1/public/previas/' + 'x' * 43)[0] == 404 and http(f'/api/v1/public/previas/{tok}/video')[0] == 404
    assert http(f'/api/v1/public/previas/{tok}/iniciar', {}, csrf=False, method='POST')[0] == 403
    assert sql("select count(*) from content_project") == '0'
    # confirmar: projeto de cliente sem dono, na esteira normal (o operador aprova o roteiro)
    st, v, _ = http(f'/api/v1/public/previas/{tok}/iniciar', {}); assert st == 200 and v['status'] == 'NA_FILA' and v['vagasRestantes'] == 4 and v['expiraEm'], v
    assert http(f'/api/v1/public/previas/{tok}/iniciar', {})[1]['status'] == 'NA_FILA' and sql("select count(*) from content_project") == '1', 'confirmar de novo não duplica'
    proj = sql("select id from content_project"); assert sql(f"select origin||'/'||status||'/'||coalesce(owner_id::text,'-') from content_project where id='{proj}'") == 'CLIENTE/DRAFT/-'
    assert sql(f"select script_briefing like '%escritório%' from content_project where id='{proj}'") == 't'
    # a esteira entrega a prévia e a cópia com marca d'água; só essa aparece para o visitante
    sql(f"insert into approval_request(id,project_id,project_version,status,expires_at,kind) values ('{uuid.uuid4()}','{proj}',1,'APPROVED',now()+interval '1 day','SCRIPT')")
    aprov = sql(f"select id from approval_request where project_id='{proj}'"); pk = str(uuid.uuid4())
    sql(f"insert into production_package(id,project_id,version,approval_id,package) values ('{pk}','{proj}',1,'{aprov}','{{}}')")
    def put(caminho, corpo, token=True):
        req = urllib.request.Request(A.BASE + caminho, data=corpo, method='PUT', headers={'Content-Type': 'video/mp4', **({'Authorization': 'Bearer ' + A.TOKEN} if token else {})})
        try:
            with urllib.request.urlopen(req, timeout=15) as x: return x.status, x.read()
        except urllib.error.HTTPError as ex: return ex.code, ex.read()
    assert put(f'/api/v1/production-packages/{pk}/preview-marca', MP4)[0] == 400, 'sem prévia do pacote, não há marca'
    sql(f"insert into package_preview(package_id,sha256,bytes,content) values ('{pk}',repeat('a',64),10,'\\x00')")
    assert put(f'/api/v1/production-packages/{pk}/preview-marca', MP4, token=False)[0] in (401, 403), 'só o serviço envia'
    assert put(f'/api/v1/production-packages/{pk}/preview-marca', MP4)[0] == 200 and b'"replayed":true' in put(f'/api/v1/production-packages/{pk}/preview-marca', MP4)[1]
    st, v, _ = http(f'/api/v1/public/previas/{tok}'); assert v['status'] == 'PRONTO' and v['videoDisponivel'], v
    req = urllib.request.Request(A.BASE + f'/api/v1/public/previas/{tok}/video')
    with urllib.request.urlopen(req, timeout=15) as x: assert x.status == 200 and x.read() == MP4 and x.headers['Content-Type'] == 'video/mp4' and 'private' in x.headers['Cache-Control']
    sql(f"update preview_request set confirmado_em=now()-interval '8 days' where lower(email)='a@exemplo.com'")
    assert http(f'/api/v1/public/previas/{tok}/video')[0] == 404 and not http(f'/api/v1/public/previas/{tok}')[1]['videoDisponivel'], 'vence em 7 dias'
    sql(f"update preview_request set confirmado_em=now() where lower(email)='a@exemplo.com'")
    # vagas: as prévias dividem as 5 do dia com as compras
    for i in 'bcd':
        assert pedir(f'{i}@exemplo.com')[0] == 202
        assert http(f'/api/v1/public/previas/{token_de(i + "@exemplo.com")}/iniciar', {})[1]['status'] == 'NA_FILA'
    assert pedir('e@exemplo.com')[0] == 202 and pedir('f@exemplo.com')[0] == 429, 'limite por IP'
    assert http(f'/api/v1/public/previas/{token_de("e@exemplo.com")}/iniciar', {})[1]['vagasRestantes'] == 0
    sql(f"insert into preview_request(id,token_hash,email,produto,uso,aceite_termos_em) values (gen_random_uuid(),'{__import__('hashlib').sha256(('t' * 43).encode()).hexdigest()}','f@exemplo.com','Produto F','usar bastante em casa',now())")
    st, v, _ = http('/api/v1/public/previas/' + 't' * 43 + '/iniciar', {}); assert v['status'] == 'ESGOTADO' and sql("select count(*) from content_project") == '5', v
    assert http('/api/v1/public/planos')[1]['vagasRestantes'] == 0
    # quem já tem prévia vigente compra sem ocupar outra vaga; um desconhecido cai na lista de espera
    assert http('/api/v1/public/pedidos', {'email': 'a@exemplo.com', 'plano': 'video-3d', 'aceiteTermos': True, 'telefone': '(11) 91234-5678'})[1]['status'] == 'PENDENTE'
    assert http('/api/v1/public/pedidos', {'email': 'estranho@exemplo.com', 'plano': 'video-3d', 'aceiteTermos': True, 'telefone': '(11) 91234-5678'})[1]['status'] == 'ESGOTADO'
    assert http('/api/v1/public/planos')[1]['vagasRestantes'] == 0, 'o pedido do dono da prévia não ocupou vaga extra'
    # administrador vê as prévias
    st, l, _ = http('/api/v1/dashboard/admin/orders', cookie=admin); assert st == 200 and {p['email'] for p in l['previas']} >= {'a@exemplo.com', 'f@exemplo.com'}, l
    assert http('/api/v1/dashboard/admin/orders', cookie=R.sessao('comum@exemplo.com', 'USER'))[0] == 403
    print('OK: prévia gratuita (código só por e-mail, vaga do dia compartilhada, projeto na esteira, vídeo com marca d\'água por 7 dias)')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
