"""Teste opt-in do editor de vídeo (marco 093): EDL validada, rascunho, exportar idempotente, fila do worker e isolamento.

Na raiz do repositório: python3 api/tests/editor_lifecycle.py   (Docker, Java 21 e porta 18105 livre)
"""
import hashlib, hmac, json, os, sys, threading, time, urllib.error, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auth_lifecycle as A
import radar_lifecycle as R

A.NAME = 'arara-edit-test-' + uuid.uuid4().hex[:10]
A.PORT = 18105
A.BASE = f'http://127.0.0.1:{A.PORT}'
SEGREDO = 'segredo-ficticio-editor'
MENSAGENS = []


class PomboFalso(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_POST(self):
        corpo = self.rfile.read(int(self.headers.get('Content-Length', '0')))
        if self.path == '/oauth/token': r, st = {'access_token': 'token-ficticio'}, 200
        elif self.path == '/api/v1/messages': MENSAGENS.append(json.loads(corpo)); r, st = {'id': str(uuid.uuid5(uuid.NAMESPACE_URL, self.headers.get('Idempotency-Key')))}, 202
        else: r, st = {}, 404
        out = json.dumps(r).encode(); self.send_response(st); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(out)


falso = ThreadingHTTPServer(('127.0.0.1', 0), PomboFalso)
threading.Thread(target=falso.serve_forever, daemon=True).start()
import tempfile
# amostras e arquivos numa pasta só deste teste (em ./arquivos sobravam de uma execução anterior)
A.EXTRA_ENV = {'ARARA_FILES_DIR': tempfile.mkdtemp(prefix='arara-editor-'), 'ARARA_IA_TETO_DIA_USD': '10', 'ARARA_IA_TETO_VIDEO_USD': '6',
               'ARARA_POMBO_OUTBOUND_ENABLED': 'true', 'ARARA_POMBO_POLL_MS': '250', 'POMBO_BASE_URL': f'http://127.0.0.1:{falso.server_port}',
               'POMBO_CLIENT_ID': 'ficticio', 'POMBO_CLIENT_SECRET': 'ficticio', 'POMBO_OPERATOR_PHONE': '5511999999999', 'POMBO_WEBHOOK_SECRET': SEGREDO,
               'POMBO_TENANT_ID': 'tenant', 'POMBO_INTEGRATION_ID': 'integration', 'POMBO_CHANNEL_ID': 'channel', 'POMBO_OPERATOR_CONTACT_ID': 'contact'}
http, sql = A.http, A.sql


def dizer(texto):
    ev = {'eventId': str(uuid.uuid4()), 'eventType': 'MESSAGE_RECEIVED', 'tenantId': 'tenant', 'integrationId': 'integration',
          'channel': {'id': 'channel', 'type': 'WHATSAPP'}, 'contact': {'id': 'contact'}, 'message': {'text': texto}}
    corpo = json.dumps(ev).encode(); t = str(int(time.time()))
    sig = hmac.new(SEGREDO.encode(), t.encode() + b'.' + corpo, hashlib.sha256).hexdigest()
    req = urllib.request.Request(A.BASE + '/api/v1/pombo/webhook', data=corpo, headers={'Content-Type': 'application/json', 'X-Webhook-Id': ev['eventId'], 'X-Webhook-Timestamp': t, 'X-Signature': 'sha256=' + sig})
    with urllib.request.urlopen(req, timeout=5) as r: return r.status


def mensagem(trecho, seg=20):
    for _ in range(seg * 5):
        achou = [m['text'] for m in MENSAGENS if trecho in m.get('text', '')]
        if achou: return achou[-1]
        time.sleep(.2)
    raise AssertionError(f'sem mensagem com "{trecho}": {MENSAGENS}')


def bruto(caminho, metodo, corpo, cookie=None, bearer=False, tipo='application/json'):
    h = {'Content-Type': tipo, 'X-Arara': '1'}
    if bearer: h['Authorization'] = 'Bearer ' + A.TOKEN
    if cookie: h['Cookie'] = 'arara_sessao=' + cookie
    req = urllib.request.Request(A.BASE + caminho, data=corpo, headers=h, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=15) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, e.read()


def projeto(cookie, produzido=True, placa=True):
    brief = {'produto': 'Fone', 'uso': 'uso do produto no teste do editor', 'ideia': 'a ideia do vídeo de teste', 'tom': 'fofo', 'formato': '9:16', 'duracao': 30, 'preset': 'padrao'}
    st, proj, _ = http('/api/v1/dashboard/projects', brief, cookie=cookie); assert st == 201, (st, proj)
    pid, aid, pkg = proj['id'], str(uuid.uuid4()), str(uuid.uuid4())
    sql(f"insert into approval_request(id,project_id,project_version,status,expires_at) values('{aid}','{pid}',1,'APPROVED',now()+interval '1 day')")
    resultado = json.dumps({'metadados': {'duracao_s': 28.0}, 'etapas': [{'nome': 'montagem', 'detalhe': {'placa': {'arquivo': 'placa.mov'}} if placa else {}}]})
    sql(f"insert into production_package(id,project_id,version,approval_id,package,state,result) values('{pkg}','{pid}',1,'{aid}','{{}}','{'PRODUCED' if produzido else 'AVAILABLE'}','{resultado}'::jsonb)")
    return pid, pkg


EDL = {'versao': 1, 'itens': [{'id': 'z1', 'tipo': 'zoom', 'de': 2, 'ate': 3.5, 'intensidade': 1.3},
                              {'id': 'f1', 'tipo': 'flash', 'em': 5}, {'id': 'x1', 'tipo': 'sfx', 'efeito': 'impacto', 'em': 5, 'ganho_db': -6},
                              {'id': 't1', 'tipo': 'texto', 'texto': 'ESPERA...', 'de': 0, 'ate': 2.5, 'pos': 'topo'}]}


def cenario():
    dono = R.sessao('dono@exemplo.com', 'USER'); outro = R.sessao('outro@exemplo.com', 'USER')
    pid, pkg = projeto(dono)
    base = f'/api/v1/dashboard/projects/{pid}/edicao'
    # leitura inicial: EDL vazia, com placa e duração
    st, ed, _ = http(base, cookie=dono); assert st == 200 and ed['edl']['itens'] == [] and ed['temPlaca'] is True and ed['duracao'] == 28.0, (st, ed)
    # isolamento: outro usuário não vê nem grava nem exporta (404, não 403)
    assert http(base, cookie=outro)[0] == 404
    assert http(base, EDL, cookie=outro, method='PUT')[0] == 404
    assert http(base + '/exportar', {}, cookie=outro)[0] == 404
    # sem sessão: recusado
    assert http(base)[0] in (401, 403)
    # EDL inválida: tipo desconhecido, texto com quebra de linha, número fora do limite, tudo recusado com 400
    for ruim in ({'versao': 1, 'itens': [{'id': 'a', 'tipo': 'shell', 'cmd': 'rm -rf /'}]},
                 {'versao': 1, 'itens': [{'id': 'a', 'tipo': 'texto', 'texto': 'a\nb', 'de': 0, 'ate': 2}]},
                 {'versao': 1, 'itens': [{'id': 'a', 'tipo': 'zoom', 'de': 1, 'ate': 2, 'intensidade': 9}]},
                 {'versao': 1, 'itens': [{'id': 'a', 'tipo': 'corte', 'de': 0, 'ate': 20}]},
                 {'versao': 1, 'itens': [{'id': 'a b', 'tipo': 'flash', 'em': 1}]},
                 {'versao': 1, 'itens': [{'id': 'a', 'tipo': 'musica', 'faixa': '../../etc/passwd'}]},
                 {'versao': 2, 'itens': []}):
        st, _ = bruto(base, 'PUT', json.dumps(ruim).encode(), cookie=dono); assert st == 400, (st, ruim)
    assert bruto(base, 'PUT', b'nao e json', cookie=dono)[0] == 400
    assert bruto(base, 'PUT', b'x' * 70000, cookie=dono)[0] == 413
    # exportar sem salvar: conflito; salvar; ler de volta
    assert http(base + '/exportar', {}, cookie=dono)[0] == 409
    st, g, _ = http(base, EDL, cookie=dono, method='PUT'); assert st == 200 and len(g['hash']) == 64, (st, g)
    st, ed, _ = http(base, cookie=dono); assert ed['hash'] == g['hash'] and len(ed['edl']['itens']) == 4
    # mesmo conteúdo com a ordem das chaves trocada dá o mesmo hash
    trocado = {'itens': [dict(reversed(list(i.items()))) for i in EDL['itens']], 'versao': 1}
    st, g2, _ = http(base, trocado, cookie=dono, method='PUT'); assert g2['hash'] == g['hash']
    # rajada de 10 exportações = 1 job
    jobs = set()
    for _ in range(10):
        st, e, _ = http(base + '/exportar', {}, cookie=dono); assert st == 200, (st, e); jobs.add(e['jobId'])
    assert len(jobs) == 1 and sql('select count(*) from edit_job') == '1'
    # rotas do worker: só o token de serviço
    assert bruto('/api/v1/editor/jobs/next', 'POST', b'{}', cookie=dono)[0] in (401, 403)
    st, corpo = bruto('/api/v1/editor/jobs/next?worker=w1', 'POST', b'{}', bearer=True); assert st == 200, (st, corpo)
    job = json.loads(corpo); assert job['jobId'] in jobs and job['duracao'] == 28.0 and len(job['edl']['itens']) == 4 and job['packageId'] == pkg
    # com o job reservado, ninguém mais o recebe
    assert bruto('/api/v1/editor/jobs/next?worker=w2', 'POST', b'{}', bearer=True)[0] == 204
    # resultado ok sem vídeo é recusado; vídeo grande demais também
    assert bruto(f"/api/v1/editor/jobs/{job['jobId']}/result", 'POST', json.dumps({'ok': True, 'bytes': 10}).encode(), bearer=True)[0] == 409
    assert bruto(f"/api/v1/editor/jobs/{job['jobId']}/video", 'PUT', b'', bearer=True, tipo='video/mp4')[0] == 400
    video = os.urandom(5000)
    assert bruto(f"/api/v1/editor/jobs/{job['jobId']}/video", 'PUT', video, bearer=True, tipo='video/mp4')[0] == 200
    import hashlib
    final = os.urandom(20000); sha = hashlib.sha256(final).hexdigest()
    ff = f"/api/v1/editor/jobs/{job['jobId']}/final-file?sha256="
    assert bruto(ff + sha, 'PUT', final, cookie=dono, tipo='video/mp4')[0] in (401, 403), 'só o serviço envia'
    assert bruto(ff + 'a' * 64, 'PUT', final, bearer=True, tipo='video/mp4')[0] == 422, 'sha errado'
    assert bruto(ff + sha, 'PUT', final, bearer=True, tipo='video/mp4')[0] == 200
    assert sql("select tipo||'|'||bytes from user_file where excluido_em is null") == f'VIDEO_EDITADO|{len(final)}'
    assert bruto(f"/api/v1/editor/jobs/{job['jobId']}/result", 'POST', json.dumps({'ok': True, 'bytes': 1234}).encode(), bearer=True)[0] == 200
    st, ed, _ = http(base, cookie=dono); aid = ed['jobs'][0]['arquivoId']; assert aid, ed['jobs']
    st, corpo = bruto(f'/api/v1/dashboard/files/{aid}/download', 'GET', None, cookie=dono); assert st == 200 and corpo == final
    assert bruto(f'/api/v1/dashboard/files/{aid}/download', 'GET', None, cookie=outro)[0] == 404
    # cota: arquivo maior que o espaço do dono é recusado (413) e nada fica gravado
    sql("update app_user set quota_bytes=10000 where email='dono@exemplo.com'")
    assert bruto(f"/api/v1/editor/jobs/{job['jobId']}/final-file?sha256=" + sha, 'PUT', final, bearer=True, tipo='video/mp4')[0] == 409, 'job já concluído não recebe arquivo'
    sql("update app_user set quota_bytes=5368709120 where email='dono@exemplo.com'")
    assert sql("select state from edit_job") == 'DONE'
    # o painel baixa o vídeo editado; outro usuário não
    st, corpo = bruto(base + '/video', 'GET', None, cookie=dono); assert st == 200 and corpo == video
    assert bruto(base + '/video', 'GET', None, cookie=outro)[0] == 404
    # exportar de novo a mesma EDL reaproveita
    st, e, _ = http(base + '/exportar', {}, cookie=dono); assert e['reaproveitado'] is True and e['state'] == 'DONE'
    # edição nova -> job novo; falha volta à fila até 3 tentativas
    nova = {'versao': 1, 'itens': [{'id': 'f2', 'tipo': 'flash', 'em': 9}]}
    http(base, nova, cookie=dono, method='PUT'); st, e2, _ = http(base + '/exportar', {}, cookie=dono); assert e2['jobId'] not in jobs
    for tentativa in range(3):
        st, corpo = bruto('/api/v1/editor/jobs/next?worker=w1', 'POST', b'{}', bearer=True); assert st == 200, (tentativa, st)
        if tentativa == 0:
            sql("update app_user set quota_bytes=10000 where email='dono@exemplo.com'")
            assert bruto(f"/api/v1/editor/jobs/{e2['jobId']}/final-file?sha256=" + sha, 'PUT', final, bearer=True, tipo='video/mp4')[0] == 413, 'sem cota'
            sql("update app_user set quota_bytes=5368709120 where email='dono@exemplo.com'")
            assert bruto(f"/api/v1/editor/jobs/{e2['jobId']}/final-file?sha256=" + sha, 'PUT', final, bearer=True, tipo='video/mp4')[0] == 200
            assert sql("select count(*) from user_file where tipo='VIDEO_EDITADO' and excluido_em is null") == '1', 'exportação nova substitui a antiga'
        assert bruto(f"/api/v1/editor/jobs/{e2['jobId']}/result", 'POST', json.dumps({'ok': False, 'erro': 'SEM_PLACA: teste'}).encode(), bearer=True)[0] == 200
        st, r, _ = http(base + '/exportar', {}, cookie=dono)
        assert st == 200 and r['state'] == ('PENDING' if tentativa < 2 else 'FAILED'), (tentativa, r)
    assert bruto('/api/v1/editor/jobs/next?worker=w1', 'POST', b'{}', bearer=True)[0] == 204
    # reserva vencida volta à fila
    sql("update edit_job set state='RUNNING', lease_until=now()-interval '1 minute', attempts=1 where state='FAILED'")
    assert bruto('/api/v1/editor/jobs/next?worker=w3', 'POST', b'{}', bearer=True)[0] == 200
    # catálogo: só o serviço publica; qualquer usuário lê
    cat = {'musicas': [{'id': 'lofi-01', 'nome': 'Lofi', 'bpm': 90, 'licenca': 'CC0'}], 'efeitos': [{'id': 'impacto'}]}
    assert bruto('/api/v1/editor/catalogo', 'PUT', json.dumps(cat).encode(), cookie=dono)[0] in (401, 403)
    assert bruto('/api/v1/editor/catalogo', 'PUT', json.dumps(cat).encode(), bearer=True)[0] == 200
    st, c, _ = http('/api/v1/dashboard/musicas', cookie=outro); assert st == 200 and c['catalogo']['musicas'][0]['id'] == 'lofi-01'
    # mídia (marco 100): só o serviço publica; o dono lê junto da edição; outro usuário não vê; entradas inválidas são recusadas
    midia = {'legendas': [{'ini': 0.4, 'fim': 0.7, 'texto': 'Ufa,'}], 'fala': [[0.4, 3.0]], 'picos': {'por_s': 50, 'dados': [0, 10, 100]}, 'atraso': 0.35}
    mp = f'/api/v1/editor/midia/{pkg}'
    assert bruto(mp, 'PUT', json.dumps(midia).encode(), cookie=dono)[0] in (401, 403)
    assert bruto(mp, 'PUT', json.dumps(midia).encode(), bearer=True)[0] == 200
    assert bruto(mp, 'PUT', json.dumps(midia).encode(), bearer=True)[0] == 200, 'idempotente'
    for ruim in ({**midia, 'picos': {'por_s': 50, 'dados': [0, 101]}}, {**midia, 'legendas': [{'ini': 2, 'fim': 1, 'texto': 'x'}]},
                 {**midia, 'fala': [[1]]}, {**midia, 'legendas': [{'ini': 0, 'fim': 1, 'texto': 'x' * 201}]}):
        assert bruto(mp, 'PUT', json.dumps(ruim).encode(), bearer=True)[0] == 400, ruim
    assert bruto('/api/v1/editor/midia/00000000-0000-0000-0000-000000000000', 'PUT', json.dumps(midia).encode(), bearer=True)[0] == 404
    st, ed, _ = http(base, cookie=dono); assert ed['midia']['legendas'][0]['texto'] == 'Ufa,' and ed['midia']['picos']['dados'] == [0, 10, 100], ed.get('midia')
    # texto de legenda trocado (legenda_texto): válido passa; chaves de ASS e bloco repetido são recusados
    ok = {'versao': 1, 'itens': [{'id': 'l1', 'tipo': 'legenda_texto', 'bloco': 0, 'texto': 'Olá, pessoal'}]}
    assert http(base, ok, cookie=dono, method='PUT')[0] == 200
    for ruim in ({'id': 'l1', 'tipo': 'legenda_texto', 'bloco': 0, 'texto': '{\\an8}oi'}, {'id': 'l1', 'tipo': 'legenda_texto', 'bloco': 400, 'texto': 'x'}):
        assert bruto(base, 'PUT', json.dumps({'versao': 1, 'itens': [ruim]}).encode(), cookie=dono)[0] == 400, ruim
    assert bruto(base, 'PUT', json.dumps({'versao': 1, 'itens': [{'id': 'a', 'tipo': 'legenda_texto', 'bloco': 1, 'texto': 'x'}, {'id': 'b', 'tipo': 'legenda_texto', 'bloco': 1, 'texto': 'y'}]}).encode(), cookie=dono)[0] == 400
    http(base, {'versao': 1, 'itens': []}, cookie=dono, method='PUT')
    st, ed2, _ = http(f'/api/v1/dashboard/projects/{pid}/edicao', cookie=outro); assert st == 404
    # amostras de áudio (marco 101): só o serviço envia; qualquer usuário logado toca; ids e SHA conferidos
    import hashlib
    mp3 = os.urandom(5000); sh = hashlib.sha256(mp3).hexdigest()
    am = f'/api/v1/editor/amostras/musica/lofi-01?sha256={sh}'
    assert bruto(am, 'PUT', mp3, cookie=dono, tipo='audio/mpeg')[0] in (401, 403)
    assert bruto(f'/api/v1/editor/amostras/musica/lofi-01?sha256={"a" * 64}', 'PUT', mp3, bearer=True, tipo='audio/mpeg')[0] == 422
    assert bruto(f'/api/v1/editor/amostras/musica/..%2Fetc?sha256={sh}', 'PUT', mp3, bearer=True, tipo='audio/mpeg')[0] in (400, 404)
    assert bruto(f'/api/v1/editor/amostras/video/lofi-01?sha256={sh}', 'PUT', mp3, bearer=True, tipo='audio/mpeg')[0] == 400
    assert bruto('/api/v1/dashboard/musicas/lofi-01/amostra', 'GET', None, cookie=dono)[0] == 404
    assert bruto(am, 'PUT', mp3, bearer=True, tipo='audio/mpeg')[0] == 200
    st, corpo = bruto('/api/v1/dashboard/musicas/lofi-01/amostra', 'GET', None, cookie=outro); assert st == 200 and corpo == mp3
    assert bruto('/api/v1/dashboard/musicas/lofi-01/amostra', 'GET', None)[0] in (401, 403)
    assert bruto('/api/v1/dashboard/efeitos/impacto/amostra', 'GET', None, cookie=dono)[0] == 404
    # projeto sem placa ou ainda não produzido
    p2, _ = projeto(dono, placa=False); st, ed, _ = http(f'/api/v1/dashboard/projects/{p2}/edicao', cookie=dono); assert ed['temPlaca'] is False
    http(f'/api/v1/dashboard/projects/{p2}/edicao', EDL, cookie=dono, method='PUT')
    st, r, _ = http(f'/api/v1/dashboard/projects/{p2}/edicao/exportar', {}, cookie=dono); assert st == 409
    p3, _ = projeto(dono, produzido=False); assert http(f'/api/v1/dashboard/projects/{p3}/edicao', cookie=dono)[0] == 409
    # marcadores: camada 1 e 3; camada 2 recusada; fora do vídeo e texto vazio recusados; isolamento
    mk = base + '/marcadores'
    assert http(mk, {'tMs': 3000, 'texto': 'cortar aqui', 'camada': 1}, cookie=outro)[0] == 404
    assert http(mk, {'tMs': 3000, 'texto': 'x', 'camada': 2}, cookie=dono)[0] == 400
    assert http(mk, {'tMs': 99999, 'texto': 'x', 'camada': 3}, cookie=dono)[0] == 400
    assert http(mk, {'tMs': 1000, 'texto': '  ', 'camada': 3}, cookie=dono)[0] == 400
    assert http(mk, {'tMs': 1000, 'texto': 'x', 'camada': 9}, cookie=dono)[0] == 400
    st, m1, _ = http(mk, {'tMs': 3200, 'texto': 'o personagem devia reagir mais', 'camada': 3}, cookie=dono); assert st == 200, (st, m1)
    st, m2, _ = http(mk, {'tMs': 9000, 'texto': 'cortar essa pausa', 'camada': 1}, cookie=dono); assert st == 200
    st, ed, _ = http(base, cookie=dono); assert [x['tMs'] for x in ed['marcadores']] == [3200, 9000] and ed['rodadasUsadas'] == 0 and ed['rodadasMax'] == 2
    assert http(f"{mk}/{m2['id']}", {'estado': 'APLICADO'}, cookie=outro, method='PUT')[0] == 404
    assert http(f"{mk}/{m2['id']}", {'estado': 'APLICADO'}, cookie=dono, method='PUT')[0] == 200
    assert http(f"{mk}/{m2['id']}", {'estado': 'ENVIADO'}, cookie=dono, method='PUT')[0] == 400
    # sem marcador de 3D aberto não há rodada; com, a rodada junta tudo e vira um pedido de aprovação com custo (marco 103)
    cor = base + '/correcoes'
    assert http(cor, {}, cookie=outro)[0] == 404
    sql(f"insert into usage_event(project_id,package_id,kind,fonte,chave,quantidade,unidade,custo_usd) values('{pid}','{pkg}','CLAUDE','claude-cena','cena-1',20,'turnos',0.60),('{pid}','{pkg}','GPU','render','render-1',805.4,'segundos',0)")
    st, r, _ = http(cor, {}, cookie=dono); assert st == 200 and r['rodada'] == 1 and r['pedidos'] == 1 and r['restantes'] == 1 and r['estado'] == 'AGUARDANDO_APROVACAO', (st, r)
    ap1 = r['approvalId']
    assert sql(f"select kind||':'||status from approval_request where id='{ap1}'") == 'CORRECAO_3D:PENDING'
    assert float(r['custo']['iaMinUsd']) == 0.6 and float(r['custo']['iaMaxUsd']) == 1.8 and int(r['custo']['renderMin']) == 14, r['custo']
    txt = mensagem('aprovar correção no 3D')
    for trecho in ('reagir mais', '0:03', 'US$ 0,60 a US$ 1,80', 'a cena atual custou US$ 0,60', '14 min de GPU', 'Teto de IA deste vídeo: US$ 6,00', f'APROVAR {ap1}', f'REJEITAR {ap1}', 'nasce a versão 2', 'nada é gasto'):
        assert trecho in txt, (trecho, txt)
    assert http(cor, {}, cookie=dono)[0] == 409, 'uma correção aguardando por vez'
    # entrega no WhatsApp aparece no painel; mensagem que esgotou as tentativas pode ser reenviada pelo dono
    zap = lambda: next(a['whatsapp'] for a in http(f'/api/v1/dashboard/projects/{pid}', cookie=dono)[1]['approvals'] if a['id'] == ap1)
    assert zap() == 'ENVIADO', zap()
    reenv = f'/api/v1/dashboard/projects/{pid}/approvals/{ap1}/reenviar'
    assert http(reenv, {}, cookie=dono)[0] == 409, 'só reenvia mensagem que falhou'
    sql(f"update job set status='FAILED',attempts=12 where dedupe_key='approval:{ap1}'")
    assert zap() == 'FALHOU'
    assert http(reenv, {}, cookie=outro)[0] == 404
    antes = len(MENSAGENS)
    assert http(reenv, {}, cookie=dono)[0] == 200
    for _ in range(100):
        if len(MENSAGENS) > antes: break
        time.sleep(.2)
    assert len(MENSAGENS) > antes and f'APROVAR {ap1}' in MENSAGENS[-1]['text'] and zap() == 'ENVIADO'
    assert http(f"{mk}/{m1['id']}", cookie=dono, method='DELETE')[0] == 404
    # REJEITAR: nada muda no pacote, a rodada volta e o marcador reabre
    assert dizer(f'REJEITAR {ap1}') == 202
    st, ed, _ = http(base, cookie=dono); assert ed['rodadasUsadas'] == 0 and [m['estado'] for m in ed['marcadores'] if m['camada'] == 3] == ['ABERTO'], ed
    assert ed['correcoes'][0]['estado'] == 'REJEITADA'
    assert sql(f"select count(*) from production_package where project_id='{pid}'") == '1'
    # vencida também volta sozinha
    st, r, _ = http(cor, {}, cookie=dono); assert st == 200 and r['rodada'] == 1, r
    sql(f"update approval_request set expires_at=now()-interval '1 second' where id='{r['approvalId']}'")
    st, ed, _ = http(base, cookie=dono); assert ed['rodadasUsadas'] == 0 and ed['correcoes'][-1]['estado'] == 'REJEITADA', ed['correcoes']
    # APROVAR: nasce a versão 2 com os pedidos, a cena volta ao gateway e a edição da timeline é copiada
    sql(f"update content_project set status='WAITING_VIDEO_APPROVAL' where id='{pid}'")
    vid = str(uuid.uuid4()); sql(f"insert into approval_request(id,project_id,project_version,status,expires_at,kind) values('{vid}','{pid}',1,'PENDING',now()+interval '1 hour','VIDEO')")
    st, r, _ = http(cor, {}, cookie=dono); assert st == 200, r
    ap2 = r['approvalId']; mensagem(f'APROVAR {ap2}')
    assert dizer(f'APROVAR {ap2}') == 202
    assert sql(f"select status||':'||version from content_project where id='{pid}'") == 'SCRIPT_APPROVED:2'
    assert sql(f"select status from approval_request where id='{vid}'") == 'REJECTED', 'a prévia anterior deixa de valer'
    novo = sql(f"select id from production_package where project_id='{pid}' and version=2")
    assert sql(f"select scene_status||':'||(package->'correcao'->>'rodada')||':'||(package->>'versao')||':'||(package->>'id') from production_package where id='{novo}'") == f'NEEDS_SCENE:1:2:{novo}'
    assert 'reagir mais' in sql(f"select scene_last_error from production_package where id='{novo}'")
    assert sql(f"select edl_hash from edit_decision where package_id='{novo}'") == sql(f"select edl_hash from edit_decision where package_id='{pkg}'") != ''
    st, det, _ = http(f'/api/v1/production-packages/{novo}', bearer=True); assert det['approvalStatus'] == 'APPROVED' and det['current'] and det['sceneStatus'] == 'NEEDS_SCENE', det
    st, lst, _ = http('/api/v1/production-packages?status=NEEDS_SCENE&limit=10', bearer=True); assert novo in [x['id'] for x in lst['items']], lst
    assert dizer(f'APROVAR {ap2}') == 202 and sql(f"select count(*) from production_package where project_id='{pid}'") == '2', 'decisão repetida não cria outra versão'
    # durante o render o editor da versão nova não abre, mas as rodadas continuam visíveis
    assert http(base, cookie=dono)[0] == 409
    st, cs, _ = http(cor, cookie=dono); assert st == 200 and cs['rodadasUsadas'] == 1 and cs['correcoes'][-1]['estado'] == 'APROVADA' and cs['correcoes'][-1]['novaVersao'] == 2, cs
    # versão 2 produzida: a 2ª rodada vale, a 3ª não (contadas no projeto)
    sql(f"update production_package set state='PRODUCED', result='{{\"metadados\": {{\"duracao_s\": 28.0}}}}'::jsonb where id='{novo}'")
    # quem paga por plano gasta 1 crédito da 2ª rodada em diante (frente concedida pelo administrador não gasta)
    sql("update app_user set frentes='{}' where email='dono@exemplo.com'")
    oid = str(uuid.uuid4())
    sql(f"insert into purchase_order(id,token_hash,plan_code,email,valor_centavos,idem_key,aceite_termos_em,status) values ('{oid}','t-{oid}','iniciante','dono@exemplo.com',3990,'{uuid.uuid4()}',now(),'PAGO')")
    sql(f"insert into entitlement(id,order_id,email,plan_code,frentes,creditos_restantes,expira_em) values ('{uuid.uuid4()}','{oid}','dono@exemplo.com','iniciante','{{VIDEO3D}}',1,now()+interval '30 days')")
    creditos = lambda: sql(f"select creditos_restantes from entitlement where order_id='{oid}'")
    http(mk, {'tMs': 5000, 'texto': 'trocar o produto de lado', 'camada': 3}, cookie=dono)
    st, r, _ = http(cor, {}, cookie=dono); assert st == 200 and r['rodada'] == 2 and r['restantes'] == 0 and r['custo']['creditos'] == 1, r
    assert creditos() == '0', '2ª rodada gasta 1 crédito'
    assert dizer(f"REJEITAR {r['approvalId']}") == 202
    st, r, _ = http(cor, {}, cookie=dono); assert st == 200 and r['rodada'] == 2, 'rejeitada não gasta a rodada'
    assert creditos() == '0', 'o crédito da rejeitada voltou e foi gasto de novo'
    assert dizer(f"REJEITAR {r['approvalId']}") == 202; http(base, cookie=dono)
    assert creditos() == '1', 'recusada devolve o crédito'
    st, r, _ = http(cor, {}, cookie=dono); assert st == 200 and creditos() == '0'
    dizer(f"APROVAR {r['approvalId']}")
    sql(f"update production_package set state='PRODUCED', result='{{\"metadados\": {{\"duracao_s\": 28.0}}}}'::jsonb where project_id='{pid}' and version=3")
    http(mk, {'tMs': 6000, 'texto': 'mais uma', 'camada': 3}, cookie=dono)
    assert http(cor, {}, cookie=dono)[0] == 409, 'só 2 rodadas por vídeo'
    sql(f"delete from usage_event where chave in ('cena-1','render-1')")
    # teto de gasto com IA (marco 096): só serviço; dia e vídeo; aviso uma vez por dia
    assert http('/api/v1/ia/gasto', cookie=dono)[0] in (401, 403)
    st, g, _ = http(f'/api/v1/ia/gasto?pacote={pkg}', bearer=True); assert st == 200 and g['liberado'] is True and float(g['hojeUsd']) == 0, g
    def gastar(chave, usd): return http(f'/api/v1/production-packages/{pkg}/usage', {'fonte': 'claude-cena', 'chave': chave, 'kind': 'CLAUDE', 'quantidade': 10, 'unidade': 'turnos', 'custoUsd': usd}, bearer=True)[0]
    assert gastar('t1', 3.6) == 200 and gastar('t2', 3.6) == 200
    st, g, _ = http(f'/api/v1/ia/gasto?pacote={pkg}', bearer=True); assert g['liberado'] is False and g['motivo'] == 'VIDEO' and abs(float(g['videoUsd']) - 7.2) < .01, g
    st, g, _ = http('/api/v1/ia/gasto', bearer=True); assert g['liberado'] is True, 'sem pacote só vale o teto do dia'
    gastar('t3', 3.6)
    st, g, _ = http('/api/v1/ia/gasto', bearer=True); assert g['liberado'] is False and g['motivo'] == 'DIA', g
    assert http('/api/v1/ia/teto-atingido?motivo=DIA', {}, bearer=True)[1]['avisado'] is True
    assert http('/api/v1/ia/teto-atingido?motivo=DIA', {}, bearer=True)[1]['avisado'] is False
    assert http('/api/v1/ia/teto-atingido?motivo=OUTRO', {}, bearer=True)[0] == 400
    print('OK: editor (EDL validada, rascunho, exportar idempotente, fila do worker, reserva vencida, catálogo, marcadores, rodadas de correção no 3D aprovadas no WhatsApp e teto de IA)')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
