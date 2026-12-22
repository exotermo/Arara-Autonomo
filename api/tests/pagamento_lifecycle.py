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
SEGREDO_POMBO = 'segredo-ficticio-pombo'
A.EXTRA_ENV = {'ARARA_PIX_VENCIDO_POLL_MS': '1000', 'ARARA_POMBO_OUTBOUND_ENABLED': 'true', 'ARARA_POMBO_POLL_MS': '250', 'POMBO_CLIENT_ID': 'ficticio', 'POMBO_CLIENT_SECRET': 'ficticio',
               'POMBO_OPERATOR_PHONE': '5511999999999', 'POMBO_WEBHOOK_SECRET': SEGREDO_POMBO, 'POMBO_TENANT_ID': 'tenant', 'POMBO_INTEGRATION_ID': 'integration',
               'POMBO_CHANNEL_ID': 'canal-zap', 'POMBO_OPERATOR_CONTACT_ID': 'contato-operador',
               'ARARA_VENDEDOR_NOME': 'Fulano de Tal', 'ARARA_SUPORTE_EMAIL': 'suporte@exemplo.test', 'ARARA_SUPORTE_WHATSAPP': '(11) 98888-7777','ARARA_SMTP_HOST': '127.0.0.1', 'ARARA_SMTP_PORT': str(SMTP_PORT), 'ARARA_SMTP_FROM': 'Arara <nao-responda@exemplo.test>', 'ARARA_SMTP_TLS': 'false',
               'ARARA_EMAIL_POLL_MS': '1000', 'ARARA_VAGAS_DIA': '5', 'ARARA_MP_ACCESS_TOKEN': TOKEN_MP, 'ARARA_MP_BASE_URL': f'http://127.0.0.1:{MP_PORT}',
               'ARARA_MP_WEBHOOK_SECRET': SEGREDO, 'ARARA_PUBLIC_URL': 'https://exemplo.test'}
http, sql = A.http, A.sql

# ---- Pombo simulado: token, cadastro e liberação de contato, mensagens ----
pombo = {'contatos': {}, 'liberados': set(), 'msgs': [], 'sem_escopo': False}


class Pombo(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _r(self, st, corpo):
        raw = json.dumps(corpo).encode(); self.send_response(st); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(raw)

    def do_POST(self):
        corpo = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        if self.path == '/oauth/token': return self._r(200, {'access_token': 'tk'})
        if self.headers.get('Authorization') != 'Bearer tk': return self._r(401, {})
        if self.path == '/api/v1/contacts':
            if pombo['sem_escopo']: return self._r(403, {})
            c = json.loads(corpo); chave = (c['channelType'], c['externalId']); novo = chave not in pombo['contatos']
            pombo['contatos'].setdefault(chave, str(uuid.uuid4()))
            return self._r(201 if novo else 200, {'id': pombo['contatos'][chave]})
        if self.path.startswith('/api/v1/contacts/') and self.path.endswith('/allow'):
            pombo['liberados'].add(self.path.split('/')[4]); return self._r(200, {})
        if self.path == '/api/v1/messages':
            m = json.loads(corpo)
            liberado = any(pombo['contatos'].get((t, m['to'])) in pombo['liberados'] for t in ('WHATSAPP', 'EMAIL'))
            if m['to'] != '5511999999999' and not liberado: return self._r(422, {'code': 'contact_not_allowed'})
            pombo['msgs'].append(m); return self._r(202, {'id': str(uuid.uuid4())})
        self._r(404, {})


pb = ThreadingHTTPServer(('127.0.0.1', 0), Pombo); threading.Thread(target=pb.serve_forever, daemon=True).start()
A.EXTRA_ENV['POMBO_BASE_URL'] = f'http://127.0.0.1:{pb.server_port}'


def webhook_pombo(contato):
    ev = {'eventId': str(uuid.uuid4()), 'eventType': 'MESSAGE_RECEIVED', 'tenantId': 'tenant', 'integrationId': 'integration',
          'channel': {'id': 'canal-zap', 'type': 'WHATSAPP'}, 'contact': {'id': contato}, 'message': {'text': 'STATUS'}}
    raw = json.dumps(ev).encode(); t = str(int(time.time()))
    sig = 'sha256=' + hmac.new(SEGREDO_POMBO.encode(), t.encode() + b'.' + raw, hashlib.sha256).hexdigest()
    import urllib.request, urllib.error
    req = urllib.request.Request(A.BASE + '/api/v1/pombo/webhook', data=raw, headers={'Content-Type': 'application/json', 'X-Webhook-Id': ev['eventId'], 'X-Webhook-Timestamp': t, 'X-Signature': sig})
    try:
        with urllib.request.urlopen(req, timeout=5) as r: return r.status
    except urllib.error.HTTPError as e: return e.code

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
            if corpo['payer']['email'].endswith('@recusado.test'): return self._enviar(403, {'message': 'Payer email forbidden'})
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

    def do_PUT(self):
        if not self._auth(): return
        n = int(self.headers.get('Content-Length') or 0); corpo = json.loads(self.rfile.read(n) or b'{}')
        pid = self.path.rsplit('/', 1)[-1]; estado['recebidos'].append((self.path, corpo))
        if pid not in estado['pagamentos']: return self._enviar(404, {})
        pg = estado['pagamentos'][pid]
        if corpo.get('status') == 'cancelled':
            if pg['status'] != 'pending': return self._enviar(400, {'message': 'Payment can not be cancelled'})
            pg['status'] = 'cancelled'
        self._enviar(200, pg)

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
    assert list(p) == ['iniciante', 'radar-afiliado', 'criador', 'avulso'], 'planos antigos fora da vitrine e o de teste escondido: %s' % list(p)
    ra = p['radar-afiliado']   # marco 112: Radar + link de afiliado, sem vídeo
    assert ra['precoCentavos'] == 1990 and sorted(ra['frentes'] if isinstance(ra['frentes'], list) else ra['frentes'].split(',')) == ['LINK', 'RADAR'] and ra['creditos'] == 0, ra
    assert (p['iniciante']['precoCentavos'], p['criador']['precoCentavos'], p['avulso']['precoCentavos']) == (3990, 7990, 2490), p
    assert (p['iniciante']['creditos'], p['criador']['creditos'], p['avulso']['creditos']) == (10, 25, 1) and p['avulso']['validadeDias'] == 90, p
    assert p['criador']['frentes'] == 'VIDEO3D,LINK,RADAR' and p['criador']['unidade'] == 'MES' and p['criador']['destaque'] is True and len(p['criador']['inclui']) >= 3, p
    assert pl['custoPresets'] == {'claude_livre': 2} and pl['custoPresetPadrao'] == 1, pl
    assert http('/api/v1/public/pedidos', {'email': 'a@b.co', 'plano': 'video-3d', 'aceiteTermos': True, 'telefone': '(11) 91234-5678'})[0] == 404, 'plano antigo não se vende mais'
    assert http('/api/v1/public/pedidos', {'email': 'a@b.co', 'plano': 'teste-1', 'aceiteTermos': True, 'telefone': '(11) 91234-5678'})[0] == 404, 'plano de teste só com a variável'
    assert pl['vendedor'] == 'Fulano de Tal' and pl['suporteWhatsapp'] == '11988887777' and pl['processador'] == 'Mercado Pago' and pl['whatsappAtivo'] is True, pl
    pedido = {'email': 'Cliente@Exemplo.com', 'plano': 'criador', 'aceiteTermos': True, 'telefone': '(11) 91234-5678'}
    assert http('/api/v1/public/pedidos', {**pedido, 'telefone': ''})[0] == 400, 'WhatsApp obrigatório'
    st, e, _ = http('/api/v1/public/pedidos', {**pedido, 'telefone': '(11) 3333-4444'}); assert st == 400 and 'celular' in json.dumps(e, ensure_ascii=False), (st, e)
    # Mercado Pago recusa o e-mail: 422 com mensagem clara, nunca 502 (a Cloudflare trocaria pela página de erro dela)
    st, e, _ = http('/api/v1/public/pedidos', {**pedido, 'email': 'x@recusado.test'}); assert st == 422 and 'e-mail' in json.dumps(e, ensure_ascii=False), (st, e)
    assert http('/api/v1/public/pedidos', {**pedido, 'aceiteTermos': False})[0] == 400, 'sem aceite dos termos'
    assert http('/api/v1/public/pedidos', pedido, csrf=False)[0] == 403
    assert http('/api/v1/public/pedidos', {**pedido, 'plano': 'nao-existe'})[0] == 404
    assert http('/api/v1/public/pedidos', {**pedido, 'email': 'nao-eh-email'})[0] == 400
    # extras do checkout: somados ao Pix, só os que existem, sem repetir
    st, pl, _ = http('/api/v1/public/planos'); assert [e['code'] for e in pl['extras']] == ['roteiros-ab', 'miniaturas', 'legenda-idioma', 'versao-anuncio'], pl.get('extras')
    assert http('/api/v1/public/pedidos', {**pedido, 'extras': ['nao-existe']})[0] == 400, 'extra desconhecido'
    st, pe, _ = http('/api/v1/public/pedidos', {**pedido, 'email': 'extras@exemplo.com', 'extras': ['roteiros-ab', 'miniaturas', 'miniaturas']}); assert st == 201, (st, pe)
    assert pe['valorCentavos'] == 7990 + 745 + 495, pe['valorCentavos']
    assert estado['recebidos'][-1][1]['transaction_amount'] == 92.3, estado['recebidos'][-1][1]
    assert sql("select array_to_string(extras,',') from purchase_order where codigo='%s'" % pe['codigo']) == 'roteiros-ab,miniaturas'
    sql("update purchase_order set status='CANCELADO' where email='extras@exemplo.com'")
    # pedido: Pix criado com o valor, o e-mail e a referência certos
    st, ped, _ = http('/api/v1/public/pedidos', pedido); assert st == 201, (st, ped)
    assert re.fullmatch(r'ARA-[0-9A-Z]{4}-[0-9A-Z]{4}', ped['codigo']) and ped['telefoneMascarado'] == '(11) 9••••-5678' and ped['emailMascarado'] == 'cl•••@exemplo.com', ped
    assert ped['vendedor'] == 'Fulano de Tal' and ped['comprovanteWhatsapp'] is True and 'verificacao' not in ped, ped
    assert sql("select telefone from purchase_order where codigo='%s'" % ped['codigo']) == '5511912345678'
    assert http(f"/api/v1/public/recibos/{ped['codigo']}")[0] == 404, 'pedido não pago não tem recibo'
    assert ped['status'] == 'PENDENTE' and ped['copiaECola'].startswith('00020126pix') and ped['valorCentavos'] == 7990 and len(ped['token']) >= 40, ped
    caminho, enviado = estado['recebidos'][-1]
    oid = sql("select id from purchase_order where lower(email)='cliente@exemplo.com'")
    assert caminho == '/v1/payments' and enviado['transaction_amount'] == 79.9 and enviado['payer']['email'] == 'cliente@exemplo.com', enviado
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
    estado['pagamentos'][pid].update(transaction_amount=79.9, external_reference=str(uuid.uuid4())); reset()
    assert http(f'/api/v1/public/pedidos/{token}')[1]['status'] == 'PENDENTE', 'pagamento de outro pedido não libera'
    estado['pagamentos'][pid].update(external_reference=oid)
    # conferência limitada: dentro de 5 s não consulta de novo
    n = len([r for r in estado['recebidos']]); http(f'/api/v1/public/pedidos/{token}'); http(f'/api/v1/public/pedidos/{token}')
    reset()
    assert http(f'/api/v1/public/pedidos/{token}')[1]['status'] == 'PAGO', 'aprovado, valor e referência certos'
    pago_em = sql(f"select pago_em from purchase_order where id='{oid}'")
    reset(); http(f'/api/v1/public/pedidos/{token}')
    assert sql(f"select pago_em from purchase_order where id='{oid}'") == pago_em, 'PAGO acontece uma vez'
    vp = http(f'/api/v1/public/pedidos/{token}')[1]
    assert 'copiaECola' not in vp, 'depois de pago não mostra mais o Pix'
    assert vp['operacaoMercadoPago'] == pid and re.fullmatch(r'[0-9A-F]{4}(-[0-9A-F]{4}){3}', vp['verificacao']), vp
    # recibo público: prova o pagamento sem expor e-mail nem telefone; o código de verificação confere
    st, rc, _ = http(f"/api/v1/public/recibos/{ped['codigo']}"); assert st == 200 and rc['status'] == 'PAGO' and rc['valorCentavos'] == 7990 and rc['operacaoFinal'] == pid[-4:], (st, rc)
    assert 'exemplo.com' not in json.dumps(rc) and '5678' not in json.dumps(rc) and 'verificacaoConfere' not in rc, rc
    assert http(f"/api/v1/public/recibos/{ped['codigo']}?v={vp['verificacao'].lower()}")[1]['verificacaoConfere'] is True
    assert http(f"/api/v1/public/recibos/{ped['codigo']}?v=0000-0000-0000-0000")[1]['verificacaoConfere'] is False
    assert http('/api/v1/public/recibos/ARA-0000-0000')[0] == 404 and http('/api/v1/public/recibos/nada')[0] == 404
    # comprovante no WhatsApp: o número é cadastrado e liberado no Pombo antes do envio
    assert esperar(lambda: any(m['to'] == '5511912345678' for m in pombo['msgs'])), (pombo, sql("select canal,status,erro from email_outbox"))
    zap = next(m for m in pombo['msgs'] if m['to'] == '5511912345678')
    assert zap['channelIdentityId'] == 'canal-zap' and 'subject' not in zap, zap
    for trecho in (ped['codigo'], vp['verificacao'], f'Operação no Mercado Pago: {pid}', 'R$ 79,90', 'https://exemplo.test/#/recibo/' + ped['codigo'], 'Fulano de Tal', 'Nunca pedimos senha'):
        assert trecho in zap['text'], (trecho, zap['text'])
    assert ('WHATSAPP', '5511912345678') in pombo['contatos']
    # cliente que responde no WhatsApp não vira comando do operador e não faz o Pombo repetir a entrega
    assert webhook_pombo('contato-de-cliente') == 202
    # pago libera o plano (30 dias, 25 créditos de vídeo) e manda o convite por e-mail; o texto sai do banco depois do envio
    assert sql(f"select creditos_restantes||'/'||array_to_string(frentes,',') from entitlement where order_id='{oid}'") == '25/VIDEO3D,LINK,RADAR'
    assert sql(f"select (expira_em-now()) between interval '29 days 23 hours' and interval '30 days' from entitlement where order_id='{oid}'") == 't'
    assert esperar(lambda: len(emails) == 1), 'convite não saiu pelo SMTP'
    msg = emails[0]; assert msg['to'] == 'cliente@exemplo.com' and msg['assunto'] == 'Crie sua conta no Arara', msg
    assert vp['verificacao'] in msg['texto'] and ped['codigo'] in msg['texto'] and 'processado pelo Mercado Pago' in msg['texto'], msg['texto']
    codigo = re.search(r'https://exemplo\.test/#/convite/([A-Za-z0-9_-]+)', msg['texto']).group(1)
    assert 'Até 7 dias' in msg['texto'], 'o e-mail também informa como desistir'
    assert esperar(lambda: sql(f"select string_agg(status||coalesce(link,'-')||corpo, ',') from email_outbox where order_id='{oid}'") == ','.join(['ENVIADO-[enviado]'] * 3)), 'texto e link apagados depois do envio'
    zaps = [m['text'] for m in pombo['msgs'] if m['to'] == '5511912345678']
    obrigado = next(i for i, x in enumerate(zaps) if 'Obrigado pela sua compra' in x)
    assert all(s in zaps[obrigado] for s in ('Operação no Mercado Pago', '*Reembolso*', 'Até 7 dias', '1 dia útil', 'suporte@exemplo.test', '98888-7777', '#/termos')), zaps[obrigado]
    assert obrigado < next(i for i, x in enumerate(zaps) if '#/convite/' in x), 'o agradecimento chega antes do link'
    assert any(m['to'] == '5511912345678' and f'#/convite/{codigo}' in m['text'] for m in pombo['msgs']), 'o convite também vai pelo WhatsApp de quem deixou o número'
    assert sql(f"select count(*) from user_invite where code_hash<>'{codigo}' and order_id='{oid}'") == '1' and sql(f"select expires_at>now()+interval '6 days' from user_invite where order_id='{oid}'") == 't'
    # o comprador cria a conta pelo convite e já entra com o que comprou (sem frentes fixas: só o plano)
    st, c, _ = http(f'/api/v1/auth/convite/{codigo}/senha', {'nome': 'Cliente', 'senha': A.SENHA}); assert st == 200, (st, c)
    st, c, h = http(f'/api/v1/auth/convite/{codigo}/ativar', {'codigo': A.codigo_totp(c['segredo'])}); assert st == 200, (st, c)
    cliente = A.cookie_de(h)[0]; assert cliente
    assert sql("select frentes from app_user where email='cliente@exemplo.com'") == '{}'
    eu = http('/api/v1/me', cookie=cliente)[1]; assert sorted(eu['frentes']) == ['LINK', 'RADAR', 'VIDEO3D'] and eu['creditosVideo'] == 25, eu
    st, pj, _ = http('/api/v1/dashboard/projects', BRIEF, cookie=cliente); assert st == 201 and pj['origin'] == 'AFILIADO', (st, pj)
    assert http('/api/v1/me', cookie=cliente)[1]['creditosVideo'] == 24, 'preset padrão gasta 1 crédito'
    st, pj2, _ = http('/api/v1/dashboard/projects', {**BRIEF, 'preset': 'claude_livre'}, cookie=cliente); assert st == 201, (st, pj2)
    assert http('/api/v1/me', cookie=cliente)[1]['creditosVideo'] == 22, 'cena sob medida gasta 2'
    sql(f"update entitlement set creditos_restantes=1 where order_id='{oid}'")
    st, e, _ = http('/api/v1/dashboard/projects', {**BRIEF, 'preset': 'claude_livre'}, cookie=cliente); assert st == 403 and '2 créditos' in json.dumps(e, ensure_ascii=False), (st, e)
    assert http('/api/v1/dashboard/projects', BRIEF, cookie=cliente)[0] == 201, 'o último crédito ainda serve para um preset normal'
    st, e, _ = http('/api/v1/dashboard/projects', BRIEF, cookie=cliente); assert st == 403, (st, e)
    assert sql("select count(*) from content_project where owner_id=(select id from app_user where email='cliente@exemplo.com')") == '3', 'sem crédito não cria projeto'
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
    st, lista, _ = http('/api/v1/dashboard/admin/orders', cookie=admin); assert st == 200 and lista['items'][0]['status'] == 'PAGO' and lista['items'][0]['plano'] == 'Criador', lista
    st, rf, _ = http(f'/api/v1/dashboard/admin/orders/{oid}/refund', {}, cookie=admin); assert st == 200 and rf['status'] == 'REEMBOLSADO', (st, rf)
    assert estado['recebidos'][-1][0] == f'/v1/payments/{pid}/refunds'
    assert http('/api/v1/me', cookie=cliente)[1]['frentes'] == [] and sql(f"select creditos_restantes from entitlement where order_id='{oid}'") == '0', 'reembolso fecha o acesso na hora'
    assert esperar(lambda: any('reembolso confirmado' in m['text'] and ped['codigo'] in m['text'] for m in pombo['msgs'])), 'o comprador é avisado do reembolso'
    assert http(f'/api/v1/dashboard/admin/orders/{oid}/refund', {}, cookie=admin)[0] == 409, 'reembolso só uma vez'
    assert http(f"/api/v1/public/recibos/{ped['codigo']}")[1]['status'] == 'REEMBOLSADO', 'o recibo mostra o reembolso'
    assert http(f'/api/v1/dashboard/admin/orders/{uuid.uuid4()}/refund', {}, cookie=admin)[0] == 404
    # provedor fora do ar: o pedido não fica pendente e o erro é genérico
    estado['cair'] = True
    st, e, _ = http('/api/v1/public/pedidos', {**pedido, 'email': 'outro@exemplo.com'}); assert st == 503 and 'qr' not in json.dumps(e).lower() and 'Nada foi cobrado' in json.dumps(e, ensure_ascii=False), (st, e)
    assert sql("select status from purchase_order where email='outro@exemplo.com'") == 'CANCELADO'
    estado['cair'] = False
    # Pix vencido: a tela que acompanha o pedido cancela no Mercado Pago (o QR deixa de valer) e mostra CANCELADO
    st, ve, _ = http('/api/v1/public/pedidos', {**pedido, 'email': 'vence@exemplo.com'}); assert st == 201, (st, ve)
    vid = sql("select id from purchase_order where email='vence@exemplo.com'"); vpid = sql(f"select mp_payment_id from purchase_order where id='{vid}'")
    sql(f"update purchase_order set expira_em=now()-interval '10 seconds', ultima_conferencia=null where id='{vid}'")
    assert http(f"/api/v1/public/pedidos/{ve['token']}")[1]['status'] == 'CANCELADO', 'Pix vencido vira cancelado'
    assert estado['pagamentos'][vpid]['status'] == 'cancelled' and estado['recebidos'][-1] == (f'/v1/payments/{vpid}', {'status': 'cancelled'}), estado['recebidos'][-1]
    # pago no último segundo e cancelado aqui depois: o aviso do Mercado Pago ainda libera o acesso
    estado['pagamentos'][vpid]['status'] = 'approved'; sql(f"update purchase_order set ultima_conferencia=null where id='{vid}'")
    assert A.http(f'/api/v1/public/mercadopago/webhook?data.id={vpid}', {'data': {'id': vpid}})[0] == 200
    assert sql(f"select status from purchase_order where id='{vid}'") == 'PAGO', 'pagamento atrasado reconhecido'
    sql(f"update purchase_order set pago_em=now()-interval '2 days' where id='{vid}'")   # não ocupa a vaga de hoje no cenário das vagas
    # quem fechou a página: a varredura cancela sozinha
    st, ab, _ = http('/api/v1/public/pedidos', {**pedido, 'email': 'abandonou@exemplo.com'}); assert st == 201
    sql("update purchase_order set expira_em=now()-interval '2 minutes' where email='abandonou@exemplo.com'")
    esperar(lambda: sql("select status from purchase_order where email='abandonou@exemplo.com'") == 'CANCELADO', 15)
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
    print('OK: planos públicos, Pix com valor e referência, confirmação só pela consulta na fonte, uma vez, comprovante por e-mail e WhatsApp, recibo verificável, reembolso do admin e limites')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
