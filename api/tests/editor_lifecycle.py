"""Teste opt-in do editor de vídeo (marco 093): EDL validada, rascunho, exportar idempotente, fila do worker e isolamento.

Na raiz do repositório: python3 api/tests/editor_lifecycle.py   (Docker, Java 21 e porta 18105 livre)
"""
import json, os, sys, time, urllib.error, urllib.request, uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auth_lifecycle as A
import radar_lifecycle as R

A.NAME = 'arara-edit-test-' + uuid.uuid4().hex[:10]
A.PORT = 18105
A.BASE = f'http://127.0.0.1:{A.PORT}'
A.EXTRA_ENV = {'ARARA_IA_TETO_DIA_USD': '10', 'ARARA_IA_TETO_VIDEO_USD': '6'}
http, sql = A.http, A.sql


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
    # sem marcador de 3D aberto não há rodada; com, a rodada junta tudo, avisa o operador e trava os marcadores
    cor = base + '/correcoes'
    assert http(cor, {}, cookie=outro)[0] == 404
    n_alertas = int(sql("select count(*) from job where kind='NOTIFY_ALERT'"))
    st, r, _ = http(cor, {}, cookie=dono); assert st == 200 and r['rodada'] == 1 and r['pedidos'] == 1 and r['restantes'] == 1, (st, r)
    assert int(sql("select count(*) from job where kind='NOTIFY_ALERT'")) == n_alertas + 1
    assert 'reagir mais' in sql("select payload->>'text' from job where dedupe_key like 'correcao3d:%'")
    assert http(cor, {}, cookie=dono)[0] == 409
    assert http(f"{mk}/{m1['id']}", cookie=dono, method='DELETE')[0] == 404
    http(mk, {'tMs': 5000, 'texto': 'trocar o produto de lado', 'camada': 3}, cookie=dono)
    assert http(cor, {}, cookie=dono)[0] == 200
    http(mk, {'tMs': 6000, 'texto': 'mais uma', 'camada': 3}, cookie=dono)
    assert http(cor, {}, cookie=dono)[0] == 409, 'só 2 rodadas por vídeo'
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
    print('OK: editor (EDL validada, rascunho, exportar idempotente, fila do worker, reserva vencida, catálogo, marcadores, rodadas de correção no 3D e teto de IA)')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
