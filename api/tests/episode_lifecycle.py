"""Teste opt-in do episódio autônomo: roteiro aprovado → gateway de cena (Claude simulado) → worker audiovisual
(esteira simulada) → prévia → aprovação VIDEO pelo WhatsApp simulado.

Na raiz do repositório: python3 api/tests/episode_lifecycle.py   (Docker, Java 21 e porta 18087 livre)
Reaproveita o ambiente de api/tests/script_task_lifecycle.py: PostgreSQL descartável, API isolada, Pombo e Lumi
simulados. Nada vai ao WhatsApp nem ao banco arara-dev. As pastas de cena criadas em experimentos/roteiros/ são
apagadas no fim.
"""
import base64
import hashlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import script_task_lifecycle as S  # noqa: E402

RAIZ = S.RAIZ
sys.path.insert(0, str(RAIZ / 'producao-audiovisual/gateway'))
sys.path.insert(0, str(RAIZ / 'producao-audiovisual/worker'))
import gateway_cena as G  # noqa: E402
import worker as W  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix='arara-episodio-'))
CRIADAS = []          # pastas de cena criadas no repositório (apagadas no fim)
PREVIA = b'\x00\x00\x00\x18ftypmp42' + b'previa de mentira ' * 200

FAKE_CLAUDE = textwrap.dedent('''
    import json, os, re, sys
    from pathlib import Path
    prompt = sys.argv[sys.argv.index("-p") + 1]
    pasta = Path(re.search(r"(experimentos/roteiros/[A-Za-z0-9-]+)/", prompt).group(1))
    modo = os.environ.get("FAKE_CLAUDE_MODO", "ok")
    assert "--permission-mode" in sys.argv and sys.argv[sys.argv.index("--permission-mode") + 1] == "dontAsk"
    assert "--max-turns" in sys.argv
    if modo == "erro":
        print(json.dumps({"subtype": "error_during_execution", "is_error": True, "num_turns": 2, "result": "quebrou"}))
        sys.exit(1)
    if modo == "fora":
        Path(os.environ["FAKE_CLAUDE_INTRUSO"]).write_text("escrevi fora da pasta")
    cena = pasta / "cena.py"
    cena.write_text(cena.read_text() + "\\n# ajustada pelo Claude simulado\\n")
    print(json.dumps({"subtype": "success", "is_error": False, "num_turns": 4, "total_cost_usd": 0,
                      "result": "Cena ajustada."}))
''')
FAKE_ESTEIRA_TESTE = textwrap.dedent('''
    import json, sys
    from pathlib import Path
    pk = json.load(open(sys.argv[1]))
    assert sys.argv[2:] == ["--teste"] and pk["visual"]["cena"] == "cena.py"
    import os
    cena = (Path(sys.argv[1]).parent / "cena.py").read_text()
    if os.environ.get("FAKE_TESTE_EXIGE_AJUSTE") == "1" and "ajustada pelo Claude" not in cena:
        print("cena do modelo reprovada: rosto atrás da legenda"); sys.exit(1)
    s = Path(pk["saida"]["diretorio"]); s.mkdir(parents=True, exist_ok=True)
    (s / "folha_teste.png").write_bytes(b"png")
    (s / "resultado.json").write_text(json.dumps({"status": "parcial"}))
''')
FAKE_ESTEIRA_COMPLETA = textwrap.dedent('''
    import hashlib, json, os, sys
    from pathlib import Path
    pk = json.load(open(sys.argv[1]))
    s = Path(pk["saida"]["diretorio"]); s.mkdir(parents=True, exist_ok=True)
    def art(nome, dados, tipo):
        f = s / nome; f.write_bytes(dados)
        return {"caminho": str(f), "tipo": tipo, "bytes": len(dados), "sha256": hashlib.sha256(dados).hexdigest()}
    falhar = os.environ.get("FAKE_ESTEIRA_FALHA") == "1"
    if not falhar:   # progresso do render (o worker lê progresso.json a cada 1 s e repassa à API)
        import time
        (s / "progresso.json").write_text(json.dumps({"etapa": "render", "fracao": 0.5, "detalhe": "quadro 50/100"}))
        time.sleep(2.5)
    res = {"versao_contrato": "0.2", "pacote_id": pk["id"], "pacote_versao": pk["versao"],
           "status": "falhou" if falhar else "concluido", "etapas": [], "erros": [], "artefatos": {},
           "metadados": {"duracao_s": 15.7, "resolucao": [720, 1280]}}
    if falhar:
        res["erros"] = [{"etapa": "render", "codigo": "VERIFICACAO_REPROVADA", "mensagem": "rosto na legenda"}]
    else:
        res["artefatos"] = {"video": art("final.mp4", b"video final", "video/mp4"),
                            "previa": art("previa.mp4", bytes.fromhex(os.environ["FAKE_PREVIA_HEX"]), "video/mp4")}
    (s / "resultado.json").write_text(json.dumps(res))
    sys.exit(1 if falhar else 0)
''')


def escrever(nome, codigo):
    f = TMP / nome
    f.write_text(codigo)
    return f


def args_gateway():
    return G.argumentos(['--uma-vez', '--trabalho', str(TMP / 'gateway'), '--turnos', '5', '--tempo-claude', '60'])


def args_worker():
    return W.argumentos(['--uma-vez', '--trabalho', str(TMP / 'worker'), '--lease', '60'])


def cliente():
    return W.Api(f'http://127.0.0.1:{S.PORT}', S.TOKEN)


def roteiro_aprovado(topico, preset='claude_livre'):
    """Projeto com roteiro do agente aprovado pelo callback: pacote em NEEDS_SCENE. Os cenários que testam o Claude
    usam o preset claude_livre (o Claude escreve a cena); os de preset usam padrao (modelo sem Claude)."""
    pid = S.link_approved_project(topico, preset)
    [task] = S.tasks(pid)
    code, out = S.run_agent(f'http://127.0.0.1:{LUMI_PORT}')
    assert code == 0 and 'Proposta enviada' in out, out
    t = S.api(f"/api/v1/script-tasks/{task['id']}")[1]
    assert S.webhook('APROVAR', t['approval_id']) == 202 and S.project_status(pid) == 'SCRIPT_APPROVED'
    CRIADAS.append(RAIZ / 'experimentos/roteiros' / task['id'])
    return pid, task['id'], t['package_id']


def mensagem(trecho, timeout=10):
    fim = time.time() + timeout
    while time.time() < fim:
        achadas = [m for m in S.MESSAGES if trecho in m['text']]
        if achadas:
            return achadas
        time.sleep(.1)
    raise AssertionError(f'mensagem com {trecho!r} não chegou ao Pombo simulado; últimas: ' + ' | '.join(m['text'][:120] for m in S.MESSAGES[-3:]))


def produzir(pacote_id, previa=PREVIA, falhar=False):
    os.environ['FAKE_PREVIA_HEX'] = previa.hex()
    os.environ['FAKE_ESTEIRA_FALHA'] = '1' if falhar else '0'
    log = []
    st = W.ciclo(cliente(), args_worker(), log.append)
    assert st == ('falhou' if falhar else 'concluido'), log
    return log


def scenario_painel():
    """Assistente "Novo vídeo": cria rascunho com brief e briefing; dados inválidos dão 400."""
    brief = {'produto': 'Fita de velcro', 'uso': 'prender os cabos atrás da TV da sala',
             'ideia': 'os cabos fazem greve contra a bagunça', 'apelido': 'Zé dos Fios', 'tom': 'caotico',
             'formato': '9:16', 'duracao': 30, 'preset': 'padrao'}
    st, criado = S.api('/api/v1/dashboard/projects', brief)
    assert st == 201 and criado['status'] == 'DRAFT' and criado['origin'] == 'AFILIADO', (st, criado)
    st, view = S.api(f"/api/v1/dashboard/projects/{criado['id']}"); assert st == 200, (st, view)
    assert view['topic'] == 'Fita de velcro — os cabos fazem greve contra a bagunça'
    assert view['brief']['apelido'] == 'Zé dos Fios' and view['brief']['duracao'] == 30
    assert view['scriptBriefing'].endswith('Apelido sugerido: Zé dos Fios.') and view['packageId'] is None
    assert S.api('/api/v1/dashboard/projects', dict(brief, tom='triste'))[0] == 400
    assert S.api('/api/v1/dashboard/projects', dict(brief, duracao=180))[0] == 400
    assert S.api(f"/api/v1/projects/{criado['id']}/topic-approval", {})[0] == 201
    assert S.api(f"/api/v1/dashboard/projects/{criado['id']}")[1]['pendingApproval'] == 'TOPIC'
    # arquivar esconde da lista (sem mexer no estado) e desarquivar traz de volta
    ids = lambda q='': {x['id'] for x in S.api('/api/v1/dashboard/projects?limit=200' + q)[1]['items']}
    assert criado['id'] in ids()
    assert S.api(f"/api/v1/dashboard/projects/{criado['id']}/archive", {})[0] == 200
    assert criado['id'] not in ids() and criado['id'] in ids('&arquivados=true')
    assert S.api(f"/api/v1/dashboard/projects/{criado['id']}")[1]['pendingApproval'] == 'TOPIC'
    assert S.api(f"/api/v1/dashboard/projects/{criado['id']}/archive?arquivar=false", {})[0] == 200
    assert criado['id'] in ids()
    assert S.api('/api/v1/dashboard/projects/00000000-0000-0000-0000-000000000000/archive', {})[0] == 404
    print('ok painel')


def scenario_preset():
    """Preset de animação: o modelo de cena passa no teste sem Claude; se o teste reprova, o Claude ajusta."""
    # 1) padrao: o teste aprova o modelo como está -> o Claude nunca é chamado (custo zero).
    pid, tid, kid = roteiro_aprovado('Cabos no corredor', preset='padrao')
    pacote = S.api(f'/api/v1/production-packages/{kid}')[1]['package']
    assert pacote['visual']['preset'] == 'padrao', pacote['visual']
    os.environ['FAKE_CLAUDE_MODO'] = 'erro'          # se o gateway chamasse o Claude, a cena falharia
    log = []
    assert G.ciclo(cliente(), args_gateway(), log.append) == 'pronta', log
    pasta = RAIZ / f'experimentos/roteiros/{tid}'
    assert (pasta / 'cena.py').read_text() == G.MODELO.read_text()
    assert json.loads((pasta / 'preset.json').read_text())['nome'] == 'padrao'
    trab = TMP / 'gateway/cenas' / kid
    assert not list(trab.glob('claude-*.json')), list(trab.glob('*'))
    reg = json.loads((trab / 'cena_registrada.json').read_text())
    assert reg['preset'] == 'padrao' and reg['claude'] is False, reg
    assert S.api(f'/api/v1/production-packages/{kid}')[1]['sceneStatus'] == 'READY'
    assert any('sem chamar o Claude' in l for l in log), log
    produzir(kid)                                    # o worker pega o mais antigo: não deixa pacote pronto para o próximo cenário
    # 2) o teste reprova o modelo -> o Claude é chamado uma vez com o motivo e o ajuste passa.
    os.environ['FAKE_CLAUDE_MODO'] = 'ok'
    os.environ['FAKE_TESTE_EXIGE_AJUSTE'] = '1'
    try:
        pid, tid, kid = roteiro_aprovado('Cabos no hall', preset='padrao')
        log = []
        assert G.ciclo(cliente(), args_gateway(), log.append) == 'pronta', log
    finally:
        os.environ.pop('FAKE_TESTE_EXIGE_AJUSTE')
    pasta = RAIZ / f'experimentos/roteiros/{tid}'
    assert '# ajustada pelo Claude simulado' in (pasta / 'cena.py').read_text()
    assert 'rosto atrás da legenda' in (pasta / 'falha_anterior.md').read_text()
    trab = TMP / 'gateway/cenas' / kid
    assert len(list(trab.glob('claude-*.json'))) == 1
    reg = json.loads((trab / 'cena_registrada.json').read_text())
    assert reg['claude'] is True and reg['preset'] == 'padrao', reg
    assert any('reprovou no teste' in l for l in log), log
    produzir(kid)
    print('ok preset')


def scenario_happy():
    pid, tid, kid = roteiro_aprovado('Cabos no banheiro')
    route = f'/api/v1/production-packages/{kid}'
    os.environ['FAKE_CLAUDE_MODO'] = 'ok'
    log = []
    assert G.ciclo(cliente(), args_gateway(), log.append) == 'pronta', log
    cena = RAIZ / f'experimentos/roteiros/{tid}/cena.py'
    assert '# ajustada pelo Claude simulado' in cena.read_text() and (cena.parent / 'cenario.json').exists()
    view = S.api(route)[1]
    assert view['sceneStatus'] == 'READY' and view['sceneSha256'] == hashlib.sha256(cena.read_bytes()).hexdigest()
    assert G.ciclo(cliente(), args_gateway(), log.append) is None   # nada mais pendente
    # Barra de progresso: o gateway avisa o início da cena e o teste aprovado (uma vez cada).
    [inicio] = mensagem('Claude escrevendo a cena (tentativa 1)')
    assert inicio['text'].startswith('🎬 ░░░░░░░░░░ 0%'), inicio['text']
    mensagem('Cena aprovada no teste')
    corpo = {'etapa': 'teste', 'pct': 30, 'faixa': 0, 'texto': 'repetido'}
    assert cliente().progresso(kid, corpo) == {'enviado': False}
    produzir(kid)
    render = mensagem('Render (quadro 50/100)')[-1]     # os cenários anteriores também produziram
    assert '66%' in render['text'], render['text']
    # Fora de produção (já produzido) não gera mensagem; o limite por versão existe.
    r_fora = cliente().progresso(kid, dict(corpo, etapa='montagem')); assert r_fora['enviado'] is False, r_fora
    view = S.api(route)[1]
    assert view['state'] == 'PRODUCED' and view['projectStatus'] == 'WAITING_VIDEO_APPROVAL'
    # Painel: o último progresso fica gravado e a prévia toca pelo endpoint do painel.
    painel = S.api(f'/api/v1/dashboard/projects/{pid}')[1]
    assert painel['packageId'] == kid and painel['progressStage'] == 'render' and painel['progressPct'] == 66, painel
    assert painel['pendingApproval'] == 'VIDEO' and painel['hasPreview'] is True and painel['approvals'][0]['kind'] == 'VIDEO'
    assert any(i['id'] == pid for i in S.api('/api/v1/dashboard/projects?limit=200')[1]['items'])
    req = urllib.request.Request(f'http://127.0.0.1:{S.PORT}/api/v1/dashboard/packages/{kid}/preview',
                                 headers={'Authorization': 'Bearer ' + S.TOKEN})
    with urllib.request.urlopen(req, timeout=10) as r:
        assert r.headers['Content-Type'] == 'video/mp4' and r.read() == PREVIA
    assert view['previewSha256'] == hashlib.sha256(PREVIA).hexdigest() and view['videoApprovalStatus'] == 'PENDING'
    approval = view['videoApprovalId']
    [msg] = mensagem('APROVAR ' + approval)
    assert 'Aprovar vídeo' in msg['text'] and 'Vídeo v' in msg['text'] and 'Duração: 15.7 s' in msg['text'] and 'Final: 720×1280' in msg['text']
    [anexo] = msg['attachments']
    assert anexo['contentType'] == 'video/mp4' and base64.b64decode(anexo['contentBase64']) == PREVIA
    # Repetir a prévia não duplica o pedido; outro arquivo é conflito.
    assert cliente().enviar_previa(kid, PREVIA)['replayed'] is True
    try:
        cliente().enviar_previa(kid, PREVIA + b'x'); raise AssertionError('outra prévia deveria dar 409')
    except W.ErroApi as e:
        assert e.status == 409, e
    assert S.count(f"SELECT count(*) FROM approval_request WHERE project_id='{pid}' AND kind='VIDEO'") == 1
    assert S.count(f"SELECT count(*) FROM job WHERE dedupe_key='approval:{approval}'") == 1
    assert S.webhook('APROVAR', approval) == 202 and S.project_status(pid) == 'VIDEO_APPROVED'
    assert S.api(route)[1]['videoApprovalStatus'] == 'APPROVED'
    eventos = S.sql(f"SELECT string_agg(event_type, ',' ORDER BY id) FROM audit_event WHERE project_id='{pid}'")
    assert eventos.endswith('SCRIPT_APPROVED,SCENE_READY,VIDEO_APPROVAL_REQUESTED,VIDEO_APPROVED'), eventos
    # Entrega: o worker manda o vídeo final aprovado e o Pombo o entrega, sem pedido de decisão.
    assert [i['id'] for i in S.api('/api/v1/production-packages?status=DELIVERY')[1]['items']] == [kid]
    log = []
    assert W.ciclo(cliente(), args_worker(), log.append) is None, log
    [final] = mensagem('Vídeo final aprovado')
    assert base64.b64decode(final['attachments'][0]['contentBase64']) == b'video final'
    assert 'APROVAR' not in final['text'] and 'final.mp4' in final['text']
    for _ in range(50):
        view = S.api(route)[1]
        if view['deliveryStatus'] == 'DONE': break
        time.sleep(.1)
    assert view['deliveryStatus'] == 'DONE' and view['finalSha256'] == hashlib.sha256(b'video final').hexdigest()
    assert not S.api('/api/v1/production-packages?status=DELIVERY')[1]['items']
    try:
        cliente().enviar_final(kid, b'outro arquivo', '/tmp/x.mp4'); raise AssertionError('outro final deveria dar 409')
    except W.ErroApi as e:
        assert e.status == 409
    assert cliente().enviar_final(kid, b'video final', '/tmp/x.mp4')['replayed'] is True
    assert S.count(f"SELECT count(*) FROM job WHERE dedupe_key='final:{kid}'") == 1
    print('OK: roteiro aprovado → Claude (simulado) escreve a cena → gateway confere e registra → worker → prévia mp4 no WhatsApp → APROVAR → VIDEO_APPROVED → vídeo final entregue')
    return pid, kid


def scenario_scene_failures_and_reject():
    pid, tid, kid = roteiro_aprovado('Cabos na garagem')
    route = f'/api/v1/production-packages/{kid}'
    intruso = RAIZ / f'experimentos/roteiros/_intruso-{tid}.txt'
    os.environ['FAKE_CLAUDE_INTRUSO'] = str(intruso)
    os.environ['FAKE_CLAUDE_MODO'] = 'fora'
    log = []
    try:
        assert G.ciclo(cliente(), args_gateway(), log.append) == 'falhou'
    finally:
        intruso.unlink(missing_ok=True)
    view = S.api(route)[1]
    assert view['sceneStatus'] == 'NEEDS_SCENE' and view['sceneAttempts'] == 1
    assert view['sceneLastError'].startswith('ARQUIVO_FORA_DA_PASTA'), view
    os.environ['FAKE_CLAUDE_MODO'] = 'erro'
    assert G.ciclo(cliente(), args_gateway(), log.append) == 'falhou'
    view = S.api(route)[1]
    assert view['sceneAttempts'] == 2 and view['sceneLastError'].startswith('CLAUDE_FALHOU')
    [alerta] = mensagem('falhou 2 vezes')
    assert kid[:8] in alerta['text'] and 'attachments' not in alerta
    assert not S.api('/api/v1/production-packages?status=NEEDS_SCENE')[1]['items']   # parou de tentar
    assert G.ciclo(cliente(), args_gateway(), log.append) is None
    assert S.api(route + '/scene-failure', {'code': 'OUTRA_FALHA', 'message': 'x'})[0] == 409
    assert S.api(route + '/scene-retry', {})[1]['sceneAttempts'] == 0
    os.environ['FAKE_CLAUDE_MODO'] = 'ok'
    assert G.ciclo(cliente(), args_gateway(), log.append) == 'pronta', log
    assert S.api(route + '/scene-retry', {})[0] == 409            # cena já registrada
    produzir(kid)
    approval = S.api(route)[1]['videoApprovalId']
    mensagem('APROVAR ' + approval)
    assert S.webhook('REJEITAR', approval) == 202 and S.project_status(pid) == 'VIDEO_REJECTED'
    view = S.api(route)[1]
    assert view['videoApprovalStatus'] == 'REJECTED' and view['state'] == 'PRODUCED'
    assert kid not in [i['id'] for i in S.api('/api/v1/production-packages?status=DELIVERY')[1]['items']]
    try:
        cliente().enviar_final(kid, b'video final', '/tmp/x.mp4'); raise AssertionError('vídeo rejeitado não é entregue')
    except W.ErroApi as e:
        assert e.status == 409
    print('OK: Claude escreve fora da pasta → recusado; Claude falha → 2ª falha avisa no WhatsApp e para; reabertura; REJEITAR → VIDEO_REJECTED consultável')


def scenario_expiry_and_production_failure():
    pid, tid, kid = roteiro_aprovado('Cabos na sala')
    os.environ['FAKE_CLAUDE_MODO'] = 'ok'
    assert G.ciclo(cliente(), args_gateway(), print) == 'pronta'
    produzir(kid)
    route = f'/api/v1/production-packages/{kid}'
    approval = S.api(route)[1]['videoApprovalId']
    S.sql(f"UPDATE approval_request SET expires_at=now()-interval '1 second' WHERE id='{approval}'")
    assert S.api(route)[1]['videoApprovalStatus'] == 'EXPIRED'
    assert S.webhook('APROVAR', approval) == 202 and S.project_status(pid) == 'WAITING_VIDEO_APPROVAL'   # atrasado: ignorado
    status, renewed = S.api(f'/api/v1/projects/{pid}/approvals/{approval}/renew', {})
    assert status == 201, renewed
    mensagem('APROVAR ' + renewed['approvalId'])
    assert S.webhook('APROVAR', renewed['approvalId']) == 202 and S.project_status(pid) == 'VIDEO_APPROVED'

    pid2, tid2, kid2 = roteiro_aprovado('Cabos no quarto')
    assert G.ciclo(cliente(), args_gateway(), print) == 'pronta'
    produzir(kid2, falhar=True)
    view = S.api(f'/api/v1/production-packages/{kid2}')[1]
    assert view['state'] == 'PRODUCTION_FAILED' and view['videoApprovalId'] is None and view['projectStatus'] == 'SCRIPT_APPROVED'
    [alerta] = mensagem(f'produção do pacote {kid2[:8]}')
    assert 'PRODUCTION_FAILED' in alerta['text'] and 'VERIFICACAO_REPROVADA' in alerta['text']
    # Reabrir a produção reprovada: a cena volta ao gateway com o motivo para o Claude corrigir.
    status, reaberto = S.api(f'/api/v1/production-packages/{kid2}/scene-retry', {})
    assert status == 200 and reaberto['sceneStatus'] == 'NEEDS_SCENE', reaberto
    view = S.api(f'/api/v1/production-packages/{kid2}')[1]
    assert view['state'] == 'AVAILABLE' and view['sceneSha256'] is None and view['sceneLastError'].startswith('PRODUCAO_REPROVADA')
    assert G.ciclo(cliente(), args_gateway(), print) == 'pronta'
    anterior = RAIZ / f'experimentos/roteiros/{tid2}/falha_anterior.md'
    assert 'VERIFICACAO_REPROVADA' in anterior.read_text()
    produzir(kid2)
    assert S.api(f'/api/v1/production-packages/{kid2}')[1]['projectStatus'] == 'WAITING_VIDEO_APPROVAL'
    assert S.api(f'/api/v1/production-packages/{kid2}/scene-retry', {})[0] == 409
    print('OK: aprovação VIDEO vence → APROVAR atrasado ignorado → renovação reenvia a prévia; produção falhou → aviso no WhatsApp → reabertura com o motivo → nova cena → prévia')


def main(cenarios=None):
    global LUMI_PORT
    sock = socket.socket(); busy = sock.connect_ex(('127.0.0.1', S.PORT)) == 0; sock.close()
    if busy: raise RuntimeError('Porta de teste já está ocupada')
    G.ESTEIRA = escrever('esteira_teste.py', FAKE_ESTEIRA_TESTE)
    W.EXECUTAR = escrever('esteira_completa.py', FAKE_ESTEIRA_COMPLETA)
    os.environ['ARARA_CLAUDE_CMD'] = f"{sys.executable} {escrever('claude_falso.py', FAKE_CLAUDE)}"
    process = None
    pombo = ThreadingHTTPServer(('127.0.0.1', 0), S.FakePombo); lumi = ThreadingHTTPServer(('127.0.0.1', 0), S.FakeLumi)
    LUMI_PORT = lumi.server_port
    for server in (pombo, lumi): threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        S.command('docker', 'run', '-d', '--rm', '--name', S.NAME, '-e', 'POSTGRES_DB=arara', '-e', 'POSTGRES_USER=arara',
                  '-e', 'POSTGRES_PASSWORD=teste-isolado', '-p', '127.0.0.1::5432', 'postgres:16.11')
        port = S.command('docker', 'port', S.NAME, '5432/tcp').rsplit(':', 1)[1]
        for _ in range(80):
            if subprocess.run(['docker', 'exec', S.NAME, 'pg_isready', '-U', 'arara', '-d', 'arara'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0: break
            time.sleep(.25)
        else: raise RuntimeError('PostgreSQL não iniciou')
        java = '/home/xande/.sdkman/candidates/java/21.0.12-tem'
        env = {**os.environ, 'JAVA_HOME': java, 'PATH': java + '/bin:' + os.environ['PATH'],
               'ARARA_DATABASE_PASSWORD': 'teste-isolado', 'ARARA_DATABASE_URL': f'jdbc:postgresql://127.0.0.1:{port}/arara',
               'ARARA_API_TOKEN': S.TOKEN, 'ARARA_PORT': str(S.PORT), 'ARARA_POMBO_OUTBOUND_ENABLED': 'true', 'ARARA_POMBO_POLL_MS': '250',
               'POMBO_BASE_URL': f'http://127.0.0.1:{pombo.server_port}', 'POMBO_CLIENT_ID': 'ficticio', 'POMBO_CLIENT_SECRET': 'ficticio',
               'POMBO_OPERATOR_PHONE': '5511999999999', 'ARARA_EXPIRY_POLL_MS': '600000', 'POMBO_WEBHOOK_SECRET': S.SECRET,
               'POMBO_TENANT_ID': 'tenant', 'POMBO_INTEGRATION_ID': 'integration', 'POMBO_CHANNEL_ID': 'channel', 'POMBO_OPERATOR_CONTACT_ID': 'contact'}
        process = subprocess.Popen(['/home/xande/.sdkman/candidates/maven/current/bin/mvn', '-o', '-q', '-f', 'api/pom.xml', 'spring-boot:run'],
                                   cwd=RAIZ, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(120):
            if process.poll() is not None: raise RuntimeError('API não iniciou')
            try:
                if S.api('/api/v1/projects/00000000-0000-0000-0000-000000000000')[0] == 404: break
            except (OSError, urllib.error.URLError): pass
            time.sleep(.5)
        else: raise RuntimeError('Tempo de inicialização excedido')
        for cenario in cenarios or (scenario_painel, scenario_preset, scenario_happy, scenario_scene_failures_and_reject, scenario_expiry_and_production_failure):
            cenario()
    finally:
        if process:
            os.killpg(process.pid, signal.SIGTERM)
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: os.killpg(process.pid, signal.SIGKILL); process.wait()
        for server in (pombo, lumi): server.shutdown(); server.server_close()
        subprocess.run(['docker', 'stop', S.NAME], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for pasta in CRIADAS:
            shutil.rmtree(pasta, ignore_errors=True)
        shutil.rmtree(TMP, ignore_errors=True)


if __name__ == '__main__':
    main()
