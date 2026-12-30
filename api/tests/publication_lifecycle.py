"""Teste opt-in da publicação (marcos 046/047): vídeo aprovado → kit (Lumi, Codex e quadros simulados) →
pedidos por destino no WhatsApp simulado → publicador com adaptador simulado → confirmação.

Na raiz do repositório: publicacao/.venv/bin/python api/tests/publication_lifecycle.py
Reaproveita o ambiente de episode_lifecycle.py (PostgreSQL descartável, API isolada, Pombo simulado).
Nenhuma plataforma real é chamada.
"""
import base64
import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import episode_lifecycle as E  # noqa: E402

S = E.S
sys.path.insert(0, str(E.RAIZ))
from publicacao.comum import Api  # noqa: E402
from publicacao.kit import kit as K  # noqa: E402
from publicacao.publicador import publicador as P  # noqa: E402
from publicacao.publicador.base import Desconhecido, Resultado  # noqa: E402

CODEX_FALSO = """import sys, os
from PIL import Image
a = sys.argv[1:]; pasta = a[a.index('-C') + 1]
Image.new('RGB', (1080, 1920), (250, 200, 0)).save(os.path.join(pasta, 'thumb_vertical.png'))
Image.new('RGB', (1280, 720), (250, 200, 0)).save(os.path.join(pasta, 'thumb_horizontal.png'))
"""


def api():
    return Api(f'http://127.0.0.1:{S.PORT}', S.TOKEN, tentativas=1)


def destino(code, enabled=True, mode='LIVE', visibility='PRIVATE'):
    return S.api(f'/api/v1/publication-destinations/{code}', {'enabled': enabled, 'mode': mode, 'visibility': visibility}, method='PUT')


def pubs(kid):
    return {p['destination']: p for p in S.api(f'/api/v1/publications?packageId={kid}')[1]['items']}


def esperar(cond, desc, timeout=10):
    fim = time.time() + timeout
    while time.time() < fim:
        r = cond()
        if r:
            return r
        time.sleep(.2)
    raise AssertionError('não aconteceu: ' + desc)


def args_publicador():
    return SimpleNamespace(trabalho=str(E.TMP / 'publicador'), worker_id='teste', lease=600, headless=True)


def scenario_publication():
    pid, kid = E.scenario_happy()
    # Kit sem destino ligado pode ser descartado e refeito (ex.: thumb de fallback); com publicação, não.
    quadros = E.TMP / 'quadros'
    quadros.mkdir()
    from PIL import Image
    for i in range(3):
        Image.new('RGB', (1080, 1920), (60 * i, 80, 120)).save(quadros / f'{i:04d}.png')
    K.quadros_de = lambda pasta, log: sorted(quadros.glob('*.png'))
    log = []
    K.ciclo(api(), SimpleNamespace(sem_lumi=True, sem_codex=True, trabalho=str(E.TMP / 'worker')), log.append)
    assert any('thumbs=pillow); pedidos: nenhum destino ligado' in l for l in log), log
    assert S.api(f'/api/v1/publication-kits/{kid}', method='DELETE')[0] == 200
    assert [i['id'] for i in S.api('/api/v1/production-packages?status=KIT')[1]['items']] == [kid]
    # Operador liga destinos um a um. YouTube normal exige versão horizontal.
    assert destino('YOUTUBE')[0] == 409
    assert destino('YOUTUBE_SHORTS')[0] == 200
    assert destino('TIKTOK', mode='DRY_RUN')[0] == 200
    assert [i['id'] for i in S.api('/api/v1/production-packages?status=KIT')[1]['items']] == [kid]

    # Kit: quadros, Lumi e Codex simulados (o Codex de verdade só no teste real).
    codex = E.escrever('codex_falso.py', CODEX_FALSO)
    os.environ['ARARA_CODEX_CMD'] = f'{sys.executable} {codex}'
    lumi = lambda pedido: {'choices': [{'message': {'content': json.dumps(  # noqa: E731
        {'titulo': 'O Vulto venceu os cabos?', 'gancho': 'deu certo?!', 'descricao': 'Caos total até o organizador chegar.',
         'hashtags': ['achados', 'casa']})}}]}
    K.buscar_lumi = lambda: lumi
    log = []
    K.ciclo(api(), SimpleNamespace(sem_lumi=False, sem_codex=False, trabalho=str(E.TMP / 'worker')), log.append)
    assert any('kit enviado (textos=lumi, thumbs=codex)' in l for l in log), log
    p = pubs(kid)
    assert set(p) == {'YOUTUBE_SHORTS', 'TIKTOK'}, p   # destino desligado não recebe pedido
    assert p['YOUTUBE_SHORTS']['state'] == 'WAITING_APPROVAL' and p['YOUTUBE_SHORTS']['approvalId']
    assert p['TIKTOK']['state'] == 'APPROVED' and p['TIKTOK']['approvalId'] is None and p['TIKTOK']['mode'] == 'DRY_RUN'
    [msg] = E.mensagem('APROVAR ' + p['YOUTUBE_SHORTS']['approvalId'])
    assert '📣 Publicar o vídeo v' in msg['text'] and 'YouTube Shorts' in msg['text'] and 'privado' in msg['text']
    assert 'Título: O Vulto venceu os cabos? #shorts' in msg['text'] and 'Link de afiliado' in msg['text']
    [thumb] = msg['attachments']
    assert thumb['contentType'] == 'image/png' and base64.b64decode(thumb['contentBase64'])[:4] == b'\x89PNG'
    assert not [m for m in S.MESSAGES if 'TikTok' in m['text'] and 'Publicar' in m['text']]   # ensaio não pede aprovação
    assert not S.api('/api/v1/production-packages?status=KIT')[1]['items']
    assert S.api(f'/api/v1/publication-kits/{kid}', method='DELETE')[0] == 409
    # Repetir o kit não duplica; outro kit é conflito.
    [kitdir] = list((E.TMP / 'worker').glob(f'{kid}-v*/kit'))
    meta = json.loads((kitdir / 'metadados.json').read_text())
    corpo = {'metadata': meta, 'thumbVertical': base64.b64encode((kitdir / 'thumb_vertical.png').read_bytes()).decode(),
             'thumbHorizontal': base64.b64encode((kitdir / 'thumb_horizontal.png').read_bytes()).decode()}
    r = S.api(f'/api/v1/publication-kits/{kid}', corpo, method='PUT')
    assert r[0] == 200 and r[1]['replayed'] is True and r[1]['created'] == [], r
    meta['KWAI']['texto'] += ' mudou'
    assert S.api(f'/api/v1/publication-kits/{kid}', dict(corpo, metadata=meta), method='PUT')[0] == 409
    sem_divulgacao = json.loads(json.dumps(meta)); sem_divulgacao['KWAI']['texto'] = 'compre já'
    assert S.api(f'/api/v1/publication-kits/{kid}', dict(corpo, metadata=sem_divulgacao), method='PUT')[0] == 400

    # Ensaio no TikTok: o publicador roda, o adaptador não publica, o operador recebe o aviso.
    feitos = []

    def adaptador(envio, args, log):
        feitos.append((envio.destino, envio.ensaio, envio.visibilidade, envio.titulo))
        assert envio.video.read_bytes() == b'video final' and envio.thumb_vertical.read_bytes()[:4] == b'\x89PNG'
        envio.marcar('ref-1')
        return comportamento[envio.destino](envio)
    comportamento = {'TIKTOK': lambda e: Resultado('ensaiado', nota='ok'),
                     'YOUTUBE_SHORTS': lambda e: Resultado('publicado', 'abc', 'https://youtube.com/shorts/abc')}
    P.ciclo(api(), args_publicador(), adaptador, log.append)
    assert feitos == [('TIKTOK', True, 'PRIVATE', 'O Vulto venceu os cabos?')], feitos
    assert pubs(kid)['TIKTOK']['state'] == 'REHEARSED' and pubs(kid)['TIKTOK']['attemptRef'] == 'ref-1'
    E.mensagem('🧪 Ensaio em TikTok concluído')
    assert P.ciclo(api(), args_publicador(), adaptador, log.append) == 0   # YouTube ainda espera aprovação

    # Instagram ligado depois: pedido só dele; REJEITAR vale só para ele.
    assert destino('IG_REELS', visibility='PUBLIC')[0] == 200
    created = S.api(f'/api/v1/publication-kits/{kid}/requests', {})[1]['created']
    assert [c['destination'] for c in created] == ['IG_REELS']
    assert S.webhook('REJEITAR', created[0]['approvalId']) == 202
    assert pubs(kid)['IG_REELS']['state'] == 'REJECTED' and S.project_status(pid) == 'VIDEO_APPROVED'

    # Fluxo por código do projeto + rede (WhatsApp): situação, correção de texto e de thumb, evitar.
    c8 = pid[:8]
    S.sql("INSERT INTO app_user(id,email,nome,role,password_hash,totp_secret_enc) VALUES(gen_random_uuid(),'op@exemplo.com','Operador','ADMIN','x','\\x00')")   # o WhatsApp age como o administrador mais antigo
    S.webhook('PUBLICAR', c8)
    E.mensagem(f'Publicação do projeto {c8}')
    S.webhook('PUBLICAR', f'{c8} instagram')
    E.mensagem('ainda não foi exportado no editor')                 # sem exportar, não abre o pedido
    S.webhook('PUBLICAR', f'{c8} instagram assim')
    E.mensagem('Falta conectar')                                    # Instagram ligado, mas sem conta conectada
    S.webhook('CORRIGIR', f'{c8} reels THUMB texto maior')
    E.mensagem('Anotei: nova thumb de Instagram Reels')
    assert S.sql(f"SELECT count(*) FROM publication_correcao WHERE estado='PENDENTE' AND tipo='THUMB'") == '1'
    S.webhook('CORRIGIR', f'{c8} reels THUMB outra coisa')
    E.mensagem('Já estou refazendo')                                # uma correção por vez
    S.webhook('CORRIGIR', f'{c8} tiktok DESCRICAO mais curto')
    E.mensagem('só dá para corrigir antes de aprovar')               # TikTok está em ensaio (REHEARSED): não corrige
    lumi2 = lambda pedido: {'choices': [{'message': {'content': json.dumps(  # noqa: E731
        {'titulo': 'Cabos vencidos em 10 segundos', 'gancho': 'SOCORRO', 'descricao': 'Versão curtinha e engraçada do vídeo.', 'hashtags': ['achados']})}}]}
    K.buscar_lumi = lambda: lumi2
    log = []
    K.ciclo(api(), SimpleNamespace(sem_lumi=False, sem_codex=False, trabalho=str(E.TMP / 'worker')), log.append)
    assert S.sql("SELECT estado FROM publication_correcao ORDER BY criado_em LIMIT 1") == 'FEITA', log
    ig = pubs(kid)['IG_REELS']
    assert ig['state'] == 'WAITING_APPROVAL' and ig['approvalId'] != created[0]['approvalId'], ig
    assert S.sql(f"SELECT thumb_corrigida IS NOT NULL FROM publication WHERE id='{ig['id']}'") == 't'
    [corr] = E.mensagem('Versão corrigida a seu pedido')
    assert 'EVITAR ' + c8 + ' reels' in corr['text'] and 'CORRIGIR ' + c8 + ' reels THUMB' in corr['text'] and corr['attachments']
    assert S.api(f"/api/v1/publication-kits/{kid}/thumb/vertical?publicationId={ig['id']}")[1][:4] == b'\x89PNG'
    # descrição: pedido novo reabre; o APROVAR do aviso velho não vale mais
    S.webhook('CORRIGIR', f'{c8} reels DESCRICAO mais curto e engraçado')
    E.mensagem('nova descrição de Instagram Reels')
    S.webhook('APROVAR', ig['approvalId'])
    assert pubs(kid)['IG_REELS']['state'] == 'REJECTED', 'aviso antigo não aprova depois do pedido de correção'
    K.ciclo(api(), SimpleNamespace(sem_lumi=False, sem_codex=False, trabalho=str(E.TMP / 'worker')), log.append)
    ig = pubs(kid)['IG_REELS']
    assert ig['state'] == 'WAITING_APPROVAL', ig
    assert 'Versão curtinha e engraçada do vídeo.' in S.sql(f"SELECT texto_corrigido->>'texto' FROM publication WHERE id='{ig['id']}'")
    assert 'afiliado' in S.sql(f"SELECT texto_corrigido->>'texto' FROM publication WHERE id='{ig['id']}'").lower()
    claim_texto = S.sql(f"SELECT COALESCE(texto_corrigido,'{{}}'::jsonb)->>'titulo' FROM publication WHERE id='{ig['id']}'")
    assert claim_texto == 'Cabos vencidos em 10 segundos', claim_texto
    S.webhook('EVITAR', f'{c8} reels')
    E.mensagem('Evitada: o projeto')
    assert pubs(kid)['IG_REELS']['state'] == 'REJECTED' and S.sql(f"SELECT status FROM approval_request WHERE id='{ig['approvalId']}'") == 'REJECTED'
    S.webhook('EVITAR', f'{c8} reels')
    E.mensagem('já estava recusada')
    S.webhook('EVITAR', f'{c8} kwai')
    E.mensagem('nada a evitar')                                     # Kwai ainda sem pedido neste ponto
    S.webhook('EVITAR', f'{c8} orkut')
    E.mensagem('Use: EVITAR')
    # painel: mesmas ações pelas rotas do dono
    PP = f'/api/v1/dashboard/projects/{pid}/postagem'
    assert S.api(PP + '/evitar', {'destino': 'kwai'})[0] == 200
    assert S.api(PP + '/corrigir', {'destino': 'KWAI', 'tipo': 'THUMB', 'pedido': 'x'})[0] == 400

    # APROVAR YouTube → publica → confirmação no WhatsApp.
    assert S.webhook('APROVAR', p['YOUTUBE_SHORTS']['approvalId']) == 202
    assert pubs(kid)['YOUTUBE_SHORTS']['state'] == 'APPROVED' and S.project_status(pid) == 'VIDEO_APPROVED'
    P.ciclo(api(), args_publicador(), adaptador, log.append)
    y = pubs(kid)['YOUTUBE_SHORTS']
    assert y['state'] == 'PUBLISHED' and y['remoteUrl'] == 'https://youtube.com/shorts/abc' and y['publishedAt']
    E.mensagem('📣 Publicado em YouTube Shorts (privado): https://youtube.com/shorts/abc')
    assert P.ciclo(api(), args_publicador(), adaptador, log.append) == 0

    # TikTok passa para real: pede aprovação nova; queda depois do envio → UNKNOWN, nunca repetido sozinho.
    assert destino('TIKTOK', mode='LIVE')[0] == 200
    t = S.api(f"/api/v1/publications/{pubs(kid)['TIKTOK']['id']}/request-again", {})[1]
    assert t['mode'] == 'LIVE' and t['approvalId'] and t['state'] == 'WAITING_APPROVAL'
    E.mensagem('APROVAR ' + t['approvalId'])
    assert S.webhook('APROVAR', t['approvalId']) == 202

    def cai(e):
        raise Desconhecido('caiu depois do clique')
    comportamento['TIKTOK'] = cai
    P.ciclo(api(), args_publicador(), adaptador, log.append)
    tk = pubs(kid)['TIKTOK']
    assert tk['state'] == 'UNKNOWN' and 'caiu depois do clique' in tk['lastError']
    E.mensagem('Publicação em TikTok caiu depois do envio')
    assert P.ciclo(api(), args_publicador(), adaptador, log.append) == 0
    assert S.api(f"/api/v1/publications/{tk['id']}/retry", {})[0] == 409            # retry não vale para UNKNOWN
    rec = S.api(f"/api/v1/publications/{tk['id']}/reconcile", {'status': 'publicado', 'url': 'https://www.tiktok.com/@a/video/1'})
    assert rec[1]['state'] == 'PUBLISHED', rec

    # Publicador morre no meio: o lease vence e a varredura marca UNKNOWN com aviso.
    assert destino('KWAI', mode='DRY_RUN')[0] == 200
    # Tela de postagem: o dono vê o estado de cada rede, o link é conferido e só as redes escolhidas ganham pedido.
    PO = f'/api/v1/dashboard/projects/{pid}/postagem'
    st, est, = S.api(PO)[:2]
    assert st == 200 and est['videoAprovado'] and est['kitPronto'], est
    st, lista = S.api('/api/v1/dashboard/publicacao/destinos')[:2]
    assert st == 200 and len(lista['items']) == 7, (st, lista)
    assert S.api('/api/v1/dashboard/publicacao/destinos/KWAI', {'enabled': True, 'mode': 'DRY_RUN', 'visibility': 'PRIVATE'}, method='PUT')[0] == 200
    assert est['kitEstimativaS'] == 100 and est['kitDesde'] is None
    assert all('desempenho' in d and 'erro' in d for d in est['destinos'])
    assert S.api('/api/v1/dashboard/publicacao/destinos/YOUTUBE_SHORTS', {'enabled': True, 'mode': 'LIVE', 'visibility': 'PUBLIC'}, method='PUT')[0] == 409, 'YouTube sem auditoria só privado'
    assert est['capaEstado'] == 'pronta' and est['capas']['vertical'], est
    assert S.api(PO + '/capa/vertical')[1][:4] == b'\x89PNG' and S.api(PO + '/capa/xyz')[0] == 400
    rede = {d['codigo']: d for d in est['destinos']}
    assert est['destinos'][0].get('texto'), 'o texto de cada rede vem para a conferência'
    assert 'YOUTUBE' not in rede and rede['KWAI']['pronta'] and rede['KWAI']['assistida'] and rede['KWAI']['publicacaoId'] is None, rede['KWAI']
    assert not rede['FACEBOOK_REELS']['pronta'] and 'administrador' in rede['FACEBOOK_REELS']['motivo']
    assert not rede['IG_REELS']['pronta'] and 'Instagram' in rede['IG_REELS']['motivo'], 'ligada, mas sem conta conectada'
    assert rede['TIKTOK']['publicacaoId'] is not None, 'TikTok já tinha pedido neste cenário'
    original = S.sql(f"SELECT url FROM affiliate_link WHERE project_id='{pid}'")
    S.sql(f"UPDATE affiliate_link SET url='https://www.amazon.com.br/dp/B0ABCDEF12?tag=SUATAG-20' WHERE project_id='{pid}'")
    assert not S.api(PO)[1]['link']['valido'] and 'exemplo' in S.api(PO)[1]['link']['motivo']
    assert S.api(PO, {'destinos': ['KWAI']})[0] == 409, 'link de exemplo bloqueia o pedido'
    S.sql(f"UPDATE affiliate_link SET url='{original}' WHERE project_id='{pid}'")
    nova = 'https://s.shopee.com.br/abc123'
    assert S.api(PO + '/link', {'url': nova, 'confirmo': False}, method='PUT')[0] == 400, 'sem consentimento não troca'
    assert S.api(PO + '/link', {'url': 'http://x.com/a', 'confirmo': True}, method='PUT')[0] == 400, 'só https'
    assert S.api(PO + '/link', {'url': 'https://x.com/a?tag=SUATAG-20', 'confirmo': True}, method='PUT')[0] == 400, 'tag de exemplo'
    assert S.api(PO + '/link', {'url': nova, 'confirmo': True}, method='PUT')[0] == 409, 'com pedido de publicação o link não muda'
    assert S.api(PO + '/link', method='DELETE')[0] == 409, 'nada a restaurar'
    assert S.api(PO)[1]['link']['trocado'] is False
    assert S.api(PO, {'destinos': ['FACEBOOK_REELS']})[0] == 400, 'rede desligada não entra'
    assert S.api(PO, {'destinos': ['IG_REELS']})[0] == 400, 'rede sem conta conectada não entra'
    assert S.api(PO, {'destinos': ['TIKTOK']})[0] == 400, 'rede que já tem pedido não entra de novo'
    assert S.api(PO, {'destinos': []})[0] == 400
    ok = S.api(PO, {'destinos': ['KWAI']})
    assert ok[0] == 200 and [c['destination'] for c in ok[1]['criados']] == ['KWAI'], ok
    [kw] = ok[1]['criados']
    claim = S.api(f"/api/v1/publications/{kw['publicationId']}/claim", {'workerId': 'x', 'leaseSeconds': 60})
    assert claim[0] == 200 and claim[1]['metadata']['texto'], claim
    S.sql(f"UPDATE publication SET lease_until=now()-interval '1 second' WHERE id='{kw['publicationId']}'")
    esperar(lambda: pubs(kid)['KWAI']['state'] == 'UNKNOWN', 'varredura marcar UNKNOWN')
    E.mensagem('O publicador parou de responder durante a publicação em Kwai')
    assert S.api(f"/api/v1/publications/{kw['publicationId']}/result",
                 {'leaseId': claim[1]['leaseId'], 'status': 'ensaiado'})[0] == 409            # lease vencido não confirma
    eventos = S.sql(f"SELECT string_agg(DISTINCT event_type, ',') FROM audit_event WHERE project_id='{pid}' AND event_type LIKE 'PUBLICATION%'")
    for ev in ('PUBLICATION_KIT_READY', 'PUBLICATION_APPROVED', 'PUBLICATION_REJECTED', 'PUBLICATION_PUBLISHED', 'PUBLICATION_UNKNOWN', 'PUBLICATION_RECONCILED'):
        assert ev in eventos, eventos
    print('OK: vídeo aprovado → kit (Lumi + Codex simulados) → pedidos só dos destinos ligados → ensaio sem aprovação → '
          'REJEITAR por destino → APROVAR → publicado e confirmado → UNKNOWN não se repete → reconciliação → lease vencido vira UNKNOWN')


if __name__ == '__main__':
    os.environ['ARARA_PUBLICATION_SWEEP_MS'] = '300'
    E.main([scenario_publication])
