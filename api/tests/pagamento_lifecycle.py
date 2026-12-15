"""Teste opt-in de planos, pedido com Pix e Mercado Pago simulado (marco 083).

Na raiz do repositório: python3 api/tests/pagamento_lifecycle.py   (Docker, Java 21 e portas 18092 e 18099 livres)
"""
import email as emaillib, hashlib, hmac, json, re, socketserver, sys, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auth_lifecycle as A
import radar_lifecycle as R

A.NAME = 'arara-pagto-test-' + uuid.uuid4().hex[:10]
A.PORT = 18092
A.BASE = f'http://127.0.0.1:{A.PORT}'
MP_PORT = 18099
TOKEN_MP, SEGREDO = 'TESTE-TOKEN-MP', 'segredo-teste-webhook'
SMTP_PORT = 18098
A.EXTRA_ENV = {'ARARA_SMTP_HOST': '127.0.0.1', 'ARARA_SMTP_PORT': str(SMTP_PORT), 'ARARA_SMTP_FROM': 'Arara <nao-responda@exemplo.test>', 'ARARA_SMTP_TLS': 'false',
               'ARARA_EMAIL_POLL_MS': '1000', 'ARARA_VAGAS_DIA': '5', 'ARARA_MP_ACCESS_TOKEN': TOKEN_MP, 'ARARA_MP_BASE_URL': f'http://127.0.0.1:{MP_PORT}',
               'ARARA_MP_WEBHOOK_SECRET': SEGREDO, 'ARARA_PUBLIC_URL': 'https://exemplo.test'}
http, sql = A.http, A.sql

# ---- Mercado Pago simulado ----
estado = {'pagamentos': {}, 'chaves': {}, 'recebidos': [], 'cair': False, 'contador': 9000}


class MP(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _enviar(self, status, corpo):
        raw = json.dumps(corpo).encode()
        self.send_response(status); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)

    def _auth(self):
        if self.headers.get('Authorization') != f'Bearer {TOKEN_MP}': self._enviar(401, {'message': 'token'}); return False
        return True

    def do_POST(self):
        if not self._auth(): return
        n = int(self.headers.get('Content-Length') or 0); corpo = json.loads(self.rfile.read(n) or b'{}')
        chave = self.headers.get('X-Idempotency-Key')
        if not chave: return self._enviar(400, {'code': 4292})
        estado['recebidos'].append((self.path, corpo))
        if self.path == '/v1/payments':
            if estado['cair']: return self._enviar(500, {'message': 'erro'})
            if chave in estado['chaves']: return self._enviar(201, estado['pagamentos'][estado['chaves'][chave]])
            estado['contador'] += 1; pid = str(estado['contador'])
            estado['pagamentos'][pid] = {'id': int(pid), 'status': 'pending', 'external_reference': corpo['external_reference'],
                'transaction_amount': corpo['transaction_amount'], 'payment_method_id': 'pix',
                'point_of_interaction': {'transaction_data': {'qr_code': '00020126pix' + pid, 'qr_code_base64': 'iVBORw0KGgo=', 'ticket_url': 'https://mp.exemplo/t/' + pid}}}
            estado['chaves'][chave] = pid
            return self._enviar(201, estado['pagamentos'][pid])
        if self.path.endswith('/refunds'):
            pid = self.path.split('/')[3]
            if pid not in estado['pagamentos']: return self._enviar(404, {})
            estado['pagamentos'][pid]['status'] = 'refunded'
            return self._enviar(201, {'id': 1, 'payment_id': int(pid), 'status': 'approved'})
        self._enviar(404, {})

    def do_GET(self):
        if not self._auth(): return
        pid = self.path.rsplit('/', 1)[-1]
        if pid in estado['pagamentos']: return self._enviar(200, estado['pagamentos'][pid])
        self._enviar(404, {'code': 2000})


BRIEF = {'produto': 'Organizador de cabos', 'uso': 'prender os cabos atrás da mesa do escritório', 'ideia': 'os cabos fazem greve', 'tom': 'caotico',
         'formato': '9:16', 'duracao': 30, 'preset': 'padrao'}
emails = []


class SMTP(socketserver.StreamRequestHandler):
    def handle(self):
        w = lambda t: self.wfile.write((t + '\r\n').encode())
        w('220 fake'); para = None
        while True:
            linha = self.rfile.readline().decode(errors='replace').rstrip('\r\n')
            if not linha: break
            u = linha.upper()
            if u.startswith('RCPT'): para = linha.split('<')[1].split('>')[0]; w('250 ok')
            elif u == 'DATA':
                w('354 go'); buf = []
                while True:
                    ln = self.rfile.readline().decode(errors='replace')
                    if ln == '.\r\n': break
                    buf.append(ln)
                m = emaillib.message_from_string(''.join(buf))
                emails.append({'to': para, 'assunto': str(emaillib.header.make_header(emaillib.header.decode_header(m['Subject']))), 'texto': m.get_payload(decode=True).decode('utf-8')}); w('250 ok')
            elif u.startswith('QUIT'): w('221 bye'); break
            else: w('250 ok')


def esperar(cond, seg=20):
    for _ in range(seg * 5):
        if cond(): return True
        time.sleep(.2)
    return False


def assinar(data_id, req_id='req-1', ts='1704908010', segredo=SEGREDO):
    manifesto = f'id:{data_id.lower()};request-id:{req_id};ts:{ts};'
    return f'ts={ts},v1=' + hmac.new(segredo.encode(), manifesto.encode(), hashlib.sha256).hexdigest(), req_id


def cenario():
    srv = ThreadingHTTPServer(('127.0.0.1', MP_PORT), MP); threading.Thread(target=srv.serve_forever, daemon=True).start()
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    smtp = socketserver.ThreadingTCPServer(('127.0.0.1', SMTP_PORT), SMTP); threading.Thread(target=smtp.serve_forever, daemon=True).start()
    try: corpo()
    finally: srv.shutdown(); smtp.shutdown()


def corpo():
    admin = R.sessao('admin@exemplo.com', 'ADMIN'); comum = R.sessao('comum@exemplo.com', 'USER')
    # catálogo público
    st, pl, _ = http('/api/v1/public/planos'); assert st == 200 and pl['pagamentoDisponivel'], pl
    p = {x['code']: x for x in pl['items']}
    assert p['video-3d']['precoCentavos'] == 8000 and p['video-link']['precoCentavos'] == 12000 and p['radar-mensal']['precoCentavos'] == 10000, p
    assert p['video-link']['frentes'] == 'VIDEO3D,LINK,RADAR' and p['radar-mensal']['unidade'] == 'MES'
    pedido = {'email': 'Cliente@Exemplo.com', 'plano': 'video-link', 'aceiteTermos': True}
    assert http('/api/v1/public/pedidos', {**pedido, 'aceiteTermos': False})[0] == 400, 'sem aceite dos termos'
    assert http('/api/v1/public/pedidos', pedido, csrf=False)[0] == 403
    assert http('/api/v1/public/pedidos', {**pedido, 'plano': 'nao-existe'})[0] == 404
    assert http('/api/v1/public/pedidos', {**pedido, 'email': 'nao-eh-email'})[0] == 400
    # pedido: Pix criado com o valor, o e-mail e a referência certos
    st, ped, _ = http('/api/v1/public/pedidos', pedido); assert st == 201, (st, ped)
    assert ped['status'] == 'PENDENTE' and ped['copiaECola'].startswith('00020126pix') and ped['valorCentavos'] == 12000 and len(ped['token']) >= 40, ped
    caminho, enviado = estado['recebidos'][-1]
    oid = sql("select id from purchase_order where lower(email)='cliente@exemplo.com'")
    assert caminho == '/v1/payments' and enviado['transaction_amount'] == 120.0 and enviado['payer']['email'] == 'cliente@exemplo.com', enviado
    assert enviado['external_reference'] == oid and enviado['payment_method_id'] == 'pix'
    assert enviado['notification_url'] == 'https://exemplo.test/api/v1/public/mercadopago/webhook', enviado
    assert sql(f"select token_hash<>'{ped['token']}' from purchase_order where id='{oid}'") == 't', 'o token não fica em claro'
    pid = sql(f"select mp_payment_id from purchase_order where id='{oid}'")
    token = ped['token']
    st, v, _ = http(f'/api/v1/public/pedidos/{token}'); assert st == 200 and v['status'] == 'PENDENTE' and 'token' not in v and 'email' not in v, v
    assert http('/api/v1/public/pedidos/' + 'x' * 43)[0] == 404
    reset = lambda: sql(f"update purchase_order set ultima_conferencia=null where id='{oid}'")
    # webhook: id desconhecido é ignorado; corpo dizendo "pago" nunca vale; só a consulta na fonte
    assert http('/api/v1/public/mercadopago/webhook', {'type': 'payment', 'data': {'id': '1'}})[0] == 200
    sig, rid = assinar(pid)
    reset()
    st, _, _ = A.http(f'/api/v1/public/mercadopago/webhook?data.id={pid}', {'data': {'id': pid}, 'status': 'approved'}); assert st == 200
    assert sql(f"select status from purchase_order where id='{oid}'") == 'PENDENTE', 'corpo do webhook não confirma pagamento'
    # valor divergente ou pedido alheio nunca libera
    estado['pagamentos'][pid].update(status='approved', transaction_amount=1.0); reset()
    assert http(f'/api/v1/public/pedidos/{token}')[1]['status'] == 'PENDENTE', 'valor diferente não libera'
    estado['pagamentos'][pid].update(transaction_amount=120.0, external_reference=str(uuid.uuid4())); reset()
    assert http(f'/api/v1/public/pedidos/{token}')[1]['status'] == 'PENDENTE', 'pagamento de outro pedido não libera'
    estado['pagamentos'][pid].update(external_reference=oid)
    # conferência limitada: dentro de 5 s não consulta de novo
    n = len([r for r in estado['recebidos']]); http(f'/api/v1/public/pedidos/{token}'); http(f'/api/v1/public/pedidos/{token}')
    reset()
    assert http(f'/api/v1/public/pedidos/{token}')[1]['status'] == 'PAGO', 'aprovado, valor e referência certos'
    pago_em = sql(f"select pago_em from purchase_order where id='{oid}'")
    reset(); http(f'/api/v1/public/pedidos/{token}')
    assert sql(f"select pago_em from purchase_order where id='{oid}'") == pago_em, 'PAGO acontece uma vez'
    assert 'copiaECola' not in http(f'/api/v1/public/pedidos/{token}')[1], 'depois de pago não mostra mais o Pix'
    # pago libera o plano (30 dias, 1 crédito de vídeo) e manda o convite por e-mail; o texto sai do banco depois do envio
    assert sql(f"select creditos_restantes||'/'||array_to_string(frentes,',') from entitlement where order_id='{oid}'") == '1/VIDEO3D,LINK,RADAR'
    assert esperar(lambda: len(emails) == 1), 'convite não saiu pelo SMTP'
    msg = emails[0]; assert msg['to'] == 'cliente@exemplo.com' and msg['assunto'] == 'Crie sua conta no Arara', msg
    codigo = re.search(r'https://exemplo\.test/#/convite/([A-Za-z0-9_-]+)', msg['texto']).group(1)
    assert esperar(lambda: sql(f"select status||coalesce(link,'-')||corpo from email_outbox where order_id='{oid}'") == 'ENVIADO-[enviado]'), 'texto e link apagados depois do envio'
    assert sql(f"select count(*) from user_invite where code_hash<>'{codigo}' and order_id='{oid}'") == '1' and sql(f"select expires_at>now()+interval '6 days' from user_invite where order_id='{oid}'") == 't'
    # o comprador cria a conta pelo convite e já entra com o que comprou (sem frentes fixas: só o plano)
    st, c, _ = http(f'/api/v1/auth/convite/{codigo}/senha', {'nome': 'Cliente', 'senha': A.SENHA}); assert st == 200, (st, c)
    st, c, h = http(f'/api/v1/auth/convite/{codigo}/ativar', {'codigo': A.codigo_totp(c['segredo'])}); assert st == 200, (st, c)
    cliente = A.cookie_de(h)[0]; assert cliente
    assert sql("select frentes from app_user where email='cliente@exemplo.com'") == '{}'
    eu = http('/api/v1/me', cookie=cliente)[1]; assert sorted(eu['frentes']) == ['LINK', 'RADAR', 'VIDEO3D'] and eu['creditosVideo'] == 1, eu
    st, pj, _ = http('/api/v1/dashboard/projects', BRIEF, cookie=cliente); assert st == 201 and pj['origin'] == 'AFILIADO', (st, pj)
    assert http('/api/v1/me', cookie=cliente)[1]['creditosVideo'] == 0
    st, e, _ = http('/api/v1/dashboard/projects', BRIEF, cookie=cliente); assert st == 403, (st, e)
    assert sql("select count(*) from content_project where owner_id=(select id from app_user where email='cliente@exemplo.com')") == '1', 'sem crédito não cria projeto'
    assert http('/api/v1/dashboard/radar/products', cookie=cliente)[0] == 200, 'o plano de vídeo + produto inclui a busca'
    sql(f"update entitlement set expira_em=now()-interval '1 minute' where order_id='{oid}'")
    assert http('/api/v1/me', cookie=cliente)[1]['frentes'] == [] and http('/api/v1/dashboard/radar/products', cookie=cliente)[0] == 403, 'plano vencido fecha o acesso'
    sql(f"update entitlement set expira_em=now()+interval '30 days' where order_id='{oid}'")
    # administração: convite novo para pedido pago (conta já existe: só aviso)
    assert http(f'/api/v1/dashboard/admin/orders/{oid}/invite', {}, cookie=comum)[0] == 403
    st, inv, _ = http(f'/api/v1/dashboard/admin/orders/{oid}/invite', {}, cookie=admin); assert st == 200 and inv['contaExistente'] is True, (st, inv)
    assert esperar(lambda: len(emails) == 2) and emails[1]['assunto'] == 'Seu plano do Arara está ativo'
    st, lista, _ = http('/api/v1/dashboard/admin/orders', cookie=admin); assert lista['vagasDia'] == 5 and lista['vagasOcupadas'] == 1 and lista['emailAtivo'] is True, lista

    # assinatura: registrada como sinal, válida ou não; nunca confirma sozinha
    sig, rid = assinar(pid)
    assert http(f'/api/v1/public/mercadopago/webhook?data.id={pid}', {}, headers={'x-signature': sig, 'x-request-id': rid})[0] == 200
    assert sql("select assinatura_ok from payment_event order by id desc limit 1") == 't', 'assinatura válida registrada'
    assert http(f'/api/v1/public/mercadopago/webhook?data.id={pid}', {}, headers={'x-signature': 'ts=1,v1=' + '0' * 64, 'x-request-id': rid})[0] == 200
    assert sql("select assinatura_ok from payment_event order by id desc limit 1") == 'f', 'assinatura inválida registrada'
    # reembolso: só admin, com CSRF, uma vez
    assert http(f'/api/v1/dashboard/admin/orders/{oid}/refund', {}, cookie=comum)[0] == 403
    assert http(f'/api/v1/dashboard/admin/orders/{oid}/refund', {}, cookie=admin, csrf=False)[0] == 403
    assert http('/api/v1/dashboard/admin/orders', cookie=comum)[0] == 403
    st, lista, _ = http('/api/v1/dashboard/admin/orders', cookie=admin); assert st == 200 and lista['items'][0]['status'] == 'PAGO' and lista['items'][0]['plano'] == 'Vídeo 3D + produto + postagem', lista
    st, rf, _ = http(f'/api/v1/dashboard/admin/orders/{oid}/refund', {}, cookie=admin); assert st == 200 and rf['status'] == 'REEMBOLSADO', (st, rf)
    assert estado['recebidos'][-1][0] == f'/v1/payments/{pid}/refunds'
    assert http('/api/v1/me', cookie=cliente)[1]['frentes'] == [] and sql(f"select creditos_restantes from entitlement where order_id='{oid}'") == '0', 'reembolso fecha o acesso na hora'
    assert http(f'/api/v1/dashboard/admin/orders/{oid}/refund', {}, cookie=admin)[0] == 409, 'reembolso só uma vez'
    assert http(f'/api/v1/dashboard/admin/orders/{uuid.uuid4()}/refund', {}, cookie=admin)[0] == 404
    # provedor fora do ar: o pedido não fica pendente e o erro é genérico
    estado['cair'] = True
    st, e, _ = http('/api/v1/public/pedidos', {**pedido, 'email': 'outro@exemplo.com'}); assert st == 502 and 'qr' not in json.dumps(e).lower(), (st, e)
    assert sql("select status from purchase_order where email='outro@exemplo.com'") == 'CANCELADO'
    estado['cair'] = False
    # limite de pedidos em aberto por e-mail
    for i in range(3): assert http('/api/v1/public/pedidos', {**pedido, 'email': 'abusa@exemplo.com'})[0] == 201
    assert http('/api/v1/public/pedidos', {**pedido, 'email': 'abusa@exemplo.com'})[0] == 429
    # vagas do dia: 5 pedidos (pagos ou Pix em aberto); o resto vai para a lista de espera
    sql("update purchase_order set status='CANCELADO' where status='PENDENTE'"); sql("update purchase_order set ip='203.0.113.1'")
    assert http('/api/v1/public/planos')[1]['vagasRestantes'] == 5
    status = []
    def comprar(i):
        status.append(http('/api/v1/public/pedidos', {**pedido, 'email': f'fila{i}@exemplo.com'})[1]['status'])
    ts = [threading.Thread(target=comprar, args=(i,)) for i in range(8)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert sorted(status) == ['ESGOTADO'] * 3 + ['PENDENTE'] * 5, status
    assert http('/api/v1/public/planos')[1]['vagasRestantes'] == 0
    st, e, _ = http('/api/v1/public/pedidos', {**pedido, 'email': 'tarde@exemplo.com'}); assert st == 201 and e['status'] == 'ESGOTADO' and 'copiaECola' not in e, e
    assert sql("select count(*) from purchase_order where status='ESGOTADO'") == '4', 'lista de espera guardada'
    sql("update purchase_order set status='CANCELADO' where email='fila0@exemplo.com' or email='fila1@exemplo.com'")
    assert http('/api/v1/public/planos')[1]['vagasRestantes'] >= 1, 'Pix cancelado libera a vaga'
    # pedidos têm rota pública, mas o resto da API continua fechado sem sessão
    assert http('/api/v1/admin/invites', {'email': 'a@b.co'}, cookie=None)[0] == 401
    print('OK: planos públicos, Pix com valor e referência, confirmação só pela consulta na fonte, uma vez, reembolso do admin e limites')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
