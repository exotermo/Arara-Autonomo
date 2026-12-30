"""Teste opt-in dos comandos de WhatsApp (marco 092): RADAR, VIDEO n, DESCARTAR n, STATUS, AJUDA e resumo diário.

Na raiz do repositório: python3 api/tests/whatsapp_comandos_lifecycle.py   (Docker, Java 21 e porta 18104 livre)
"""
import hashlib, hmac, json, sys, threading, time, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auth_lifecycle as A
import radar_lifecycle as R

A.NAME = 'arara-wa-test-' + uuid.uuid4().hex[:10]
A.PORT = 18104
A.BASE = f'http://127.0.0.1:{A.PORT}'
SEGREDO = 'segredo-ficticio-testes'
MENSAGENS = []


class PomboFalso(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_POST(self):
        corpo = self.rfile.read(int(self.headers.get('Content-Length', '0')))
        if self.path == '/oauth/token': r, st = {'access_token': 'token-ficticio'}, 200
        elif self.path == '/api/v1/messages': MENSAGENS.append(corpo.decode()); r, st = {'id': str(uuid.uuid5(uuid.NAMESPACE_URL, self.headers.get('Idempotency-Key')))}, 202
        else: r, st = {}, 404
        out = json.dumps(r).encode(); self.send_response(st); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(out)


falso = ThreadingHTTPServer(('127.0.0.1', 0), PomboFalso)
threading.Thread(target=falso.serve_forever, daemon=True).start()
A.EXTRA_ENV = {'ARARA_POMBO_OUTBOUND_ENABLED': 'true', 'ARARA_POMBO_POLL_MS': '250', 'POMBO_BASE_URL': f'http://127.0.0.1:{falso.server_port}',
               'POMBO_CLIENT_ID': 'ficticio', 'POMBO_CLIENT_SECRET': 'ficticio', 'POMBO_OPERATOR_PHONE': '5511999999999', 'POMBO_WEBHOOK_SECRET': SEGREDO,
               'POMBO_TENANT_ID': 'tenant', 'POMBO_INTEGRATION_ID': 'integration', 'POMBO_CHANNEL_ID': 'channel', 'POMBO_OPERATOR_CONTACT_ID': 'contact',
               'ARARA_RADAR_RESUMO_HORA': '00:00', 'ARARA_RADAR_RESUMO_INICIO_MS': '45000'}
sql = A.sql


def dizer(texto, contato='contact'):
    ev = {'eventId': str(uuid.uuid4()), 'eventType': 'MESSAGE_RECEIVED', 'tenantId': 'tenant', 'integrationId': 'integration',
          'channel': {'id': 'channel', 'type': 'WHATSAPP'}, 'contact': {'id': contato}, 'message': {'text': texto}}
    corpo = json.dumps(ev).encode(); t = str(int(time.time()))
    sig = hmac.new(SEGREDO.encode(), t.encode() + b'.' + corpo, hashlib.sha256).hexdigest()
    req = urllib.request.Request(A.BASE + '/api/v1/pombo/webhook', data=corpo, headers={'Content-Type': 'application/json', 'X-Webhook-Id': ev['eventId'], 'X-Webhook-Timestamp': t, 'X-Signature': 'sha256=' + sig})
    try:
        with urllib.request.urlopen(req, timeout=5) as r: return r.status
    except urllib.error.HTTPError as e: return e.code


def resposta(trecho, desde, seg=20):
    for _ in range(seg * 5):
        achou = [m for m in MENSAGENS[desde:] if trecho in json.loads(m).get('text', json.dumps(json.loads(m), ensure_ascii=False)) or trecho in m or trecho.encode('unicode_escape').decode().replace('\\\\', '\\') in m]
        if achou: return json.loads(achou[0])
        time.sleep(.2)
    raise AssertionError(f'sem resposta com "{trecho}": {MENSAGENS[desde:]}')


def cenario():
    op = R.sessao('operador@exemplo.com', 'ADMIN')
    nid = sql("insert into radar_niche(slug,nome,origem) values ('cozinha','Cozinha','SEED') returning id").splitlines()[0]
    for i, (nome, score) in enumerate([('Organizador de gaveta', 90), ('Tapete antiderrapante', 80), ('Escorredor dobrável', 70), ('Porta-temperos giratório', 60), ('Abridor de potes', 50)]):
        sql(f"insert into radar_product(nicho_id,nome,marketplace,url,score,preco,avaliacao,comissao_pct) values ('{nid}','{nome}','SHOPEE','https://shopee.com.br/p{i}',{score},{19.9 + i},4.{i + 1},{8 + i})")
    # contato errado nunca comanda: responde 202 (o Pombo não repete) e fica registrado como ignorado, sem resposta nem lote
    n = len(MENSAGENS); assert dizer('RADAR', 'outra-pessoa') == 202
    time.sleep(1.5); assert len(MENSAGENS) == n and sql('select count(*) from whatsapp_sugestao') == '0', MENSAGENS[n:]
    assert sql("select result from pombo_inbox order by received_at desc limit 1") == 'IGNORED'
    n = len(MENSAGENS); assert dizer('AJUDA') == 202; resposta('VIDEO 2', n)
    # RADAR: 3 melhores, numeradas, com o lote gravado
    n = len(MENSAGENS); assert dizer('radar') == 202
    r = resposta('Organizador de gaveta', n); txt = json.dumps(r, ensure_ascii=False)
    assert 'Tapete antiderrapante' in txt and 'Escorredor' in txt and 'Porta-temperos' not in txt, txt
    # marco 112: comissão em R$ e o link normal do produto em cada item
    assert '💰 comissão R$ 1,59 (8%)' in txt and 'https://shopee.com.br/p0' in txt and 'AFILIADO <número>' in txt, txt
    assert sql('select count(*) from whatsapp_sugestao') == '3'
    # filtro por nicho que não existe
    n = len(MENSAGENS); dizer('RADAR eletronicos'); resposta('Não achei produtos novos', n)
    # VIDEO 2 cria o projeto do Tapete, do operador, pede aprovação do tema e marca no Radar
    n = len(MENSAGENS); assert dizer('VIDEO 2') == 202; resposta('Projeto criado', n)
    pj = sql("select id||'|'||status||'|'||origin||'|'||(owner_id is not null) from content_project where topic like 'Tapete%'")
    assert pj.endswith('|WAITING_TOPIC_APPROVAL|AFILIADO|true'), pj
    assert sql("select count(*) from approval_request a join content_project p on p.id=a.project_id where p.topic like 'Tapete%' and a.kind='TOPIC' and a.status='PENDING'") == '1'
    assert sql("select d.status from radar_decision d join radar_product p on p.id=d.product_id where p.nome like 'Tapete%'") == 'VIROU_VIDEO'
    # o pedido de aprovação do tema chega no WhatsApp, e repetir o comando não duplica
    resposta('Tapete', n)
    n = len(MENSAGENS); dizer('VIDEO 2'); resposta('já virou vídeo', n)
    assert sql("select count(*) from content_project where topic like 'Tapete%'") == '1'
    # DESCARTAR 3 e número fora da lista
    n = len(MENSAGENS); dizer('DESCARTAR 3'); resposta('Descartado', n)
    assert sql("select d.status from radar_decision d join radar_product p on p.id=d.product_id where p.nome like 'Escorredor%'") == 'DESCARTADO'
    n = len(MENSAGENS); dizer('VIDEO 9'); resposta('Não achei esse número', n)
    n = len(MENSAGENS); dizer('VIDEO abc'); resposta('Use: VIDEO produto', n)
    # lista velha (mais de 48 h) não vale
    sql("update whatsapp_sugestao set criado_em=now()-interval '49 hours'")
    n = len(MENSAGENS); dizer('VIDEO 1'); resposta('passou de 48 h', n)
    # novo RADAR não repete o que já foi sugerido na semana nem o que já foi decidido
    n = len(MENSAGENS); dizer('RADAR'); r = json.dumps(resposta('Radar:', n), ensure_ascii=False)
    assert 'Porta-temperos' in r and 'Abridor' in r and 'Tapete' not in r and 'Escorredor' not in r and 'Organizador' not in r, r
    # STATUS
    n = len(MENSAGENS); dizer('STATUS'); resposta('· ', n); resposta('tema para aprovar', n)
    # METRICAS: texto + PDF como anexo (mensagem nova), argumento inválido explica o uso
    n = len(MENSAGENS); dizer('METRICAS'); m = resposta('Desempenho dos', n)
    anexo = m.get('attachment') or m.get('attachments') or m
    assert 'application/pdf' in json.dumps(m) and 'relatorio-arara-' in json.dumps(m), json.dumps(m)[:300]
    n = len(MENSAGENS); dizer('METRICAS abc'); resposta('Use METRICAS', n)
    n = len(MENSAGENS); dizer('METRICAS 400'); resposta('Use METRICAS', n)
    # texto livre não vira comando; aprovar continua funcionando como antes
    inbox = len(MENSAGENS); assert dizer('oi tudo bem') == 202; time.sleep(1.5); assert len(MENSAGENS) == inbox
    ap = sql("select id from approval_request where kind='TOPIC' and status='PENDING'")
    assert dizer('APROVAR ' + ap) == 202
    for _ in range(25):
        if sql(f"select status from approval_request where id='{ap}'") == 'APPROVED': break
        time.sleep(.2)
    assert sql(f"select status from approval_request where id='{ap}'") == 'APPROVED'
    # tema aprovado de projeto do Radar: o candidato nasce sozinho e o pedido de aprovação do produto sai
    assert sql("select status from content_project where topic like 'Tapete%'") == 'WAITING_PRODUCT_APPROVAL'
    assert sql("select availability_text||'|'||product_url from product_candidate c join content_project p on p.id=c.project_id where p.topic like 'Tapete%'") == 'Não verificado: dados do Radar|https://shopee.com.br/p1'
    n = len(MENSAGENS); resposta('Tapete', n - 2 if n > 2 else 0)
    n = len(MENSAGENS); dizer('LINK https://s.shopee.com.br/abc'); resposta('Nenhum projeto está esperando o link', n)
    ap = sql("select id from approval_request where kind='PRODUCT' and status='PENDING'")
    assert dizer('APROVAR ' + ap) == 202
    for _ in range(25):
        if sql("select status from content_project where topic like 'Tapete%'") == 'PRODUCT_APPROVED': break
        time.sleep(.2)
    resposta('falta o link de afiliado', 0)       # produto aprovado: o WhatsApp pede o link, em vez de deixar o projeto parado
    n = len(MENSAGENS); dizer('LINK http://inseguro.exemplo/x'); resposta('Link recusado', n)
    n = len(MENSAGENS); dizer('LINK https://s.shopee.com.br/abc'); resposta('Link registrado', n)
    assert sql("select status from content_project where topic like 'Tapete%'") == 'WAITING_LINK_APPROVAL'
    # BUSCAR ESTILOS e ESTILO <código> <estilo>
    n = len(MENSAGENS); dizer('BUSCAR ESTILOS'); resposta('Estilos de animação', n)
    cod = sql("select left(id::text,8) from content_project where topic like 'Tapete%'")
    n = len(MENSAGENS); dizer('ESTILO'); resposta('Use: ESTILO', n)
    n = len(MENSAGENS); dizer('ESTILO 00000000 Papel recortado'); resposta('Não achei projeto', n)
    n = len(MENSAGENS); dizer(f'ESTILO {cod} Inventado'); resposta('Não conheço o estilo', n)
    n = len(MENSAGENS); dizer(f'ESTILO {cod} Ator 2.5D'); resposta('precisa de ator 2.5D', n)
    titulo = sql("select titulo from animation_preset where motor='2d_papel' and dono_id is null and spec->>'claude' is distinct from 'sempre' limit 1")
    n = len(MENSAGENS); dizer(f'ESTILO {cod} {titulo}'); resposta('Estilo do projeto', n)
    assert sql("select brief->>'preset' from content_project where topic like 'Tapete%'") == sql(f"select slug from animation_preset where titulo='{titulo}' and dono_id is null")
    assert sql("select url from affiliate_link l join content_project p on p.id=l.project_id where p.topic like 'Tapete%'") == 'https://s.shopee.com.br/abc'
    assert sql("select count(*) from approval_request where kind='LINK' and status='PENDING'") == '1'
    # AFILIADO n (marco 112): produto da Amazon com comissão estimada; sem a tag, explica; com a tag, devolve o link do operador
    sql(f"insert into radar_product(nicho_id,nome,marketplace,url,score,preco,comissao_pct,comissao_origem) values ('{nid}','Pote hermético','AMAZON','https://www.amazon.com.br/dp/B0ABCDEF12?ref=x',99,50,8,'TABELA')")
    n = len(MENSAGENS); dizer('RADAR'); r = json.dumps(resposta('Pote hermético', n), ensure_ascii=False)
    assert '≈ R$ 4,00 (8%, estimada)' in r and 'https://www.amazon.com.br/dp/B0ABCDEF12?ref=x' in r, r
    n = len(MENSAGENS); dizer('AFILIADO 1'); r = json.dumps(resposta('Sem link de afiliado', n), ensure_ascii=False)
    assert 'Integrações' in r and 'Amazon' in r, r
    assert A.http('/api/v1/me/integracoes/amazon/credenciais', {'campos': {'tag': 'operador-20'}}, cookie=op, method='PUT')[0] == 200
    n = len(MENSAGENS); dizer('AFILIADO 1'); r = json.dumps(resposta('Seu link de afiliado', n), ensure_ascii=False)
    assert 'https://www.amazon.com.br/dp/B0ABCDEF12?tag=operador-20' in r, r
    assert sql("select d.status from radar_decision d join radar_product p on p.id=d.product_id where p.nome='Pote hermético'") == 'APROVADO'
    # fim da busca do Radar: o operador recebe o aviso com os melhores; coleta que falhou não avisa
    sql(f"insert into radar_product(nicho_id,nome,marketplace,url,score,preco) values ('{nid}','Suporte de esponja','SHOPEE','https://shopee.com.br/p9',98,15)")
    for status, avisa in (('FALHOU', False), ('PARCIAL', True)):
        sql("update radar_agenda set pedir_agora=true")
        assert A.http('/api/v1/radar/agenda/vez', {'dono': 'h:1'}, bearer=True)[1]['rodar'] is True
        n = len(MENSAGENS); assert A.http('/api/v1/radar/agenda/fim', {'status': status, 'dono': 'h:1'}, bearer=True)[0] == 200
        if avisa: assert 'Suporte de esponja' in json.dumps(resposta('Busca do Radar terminada', n), ensure_ascii=False)
        else: time.sleep(2); assert not any('Busca do Radar' in m for m in MENSAGENS[n:])
    # resumo diário: 1 por dia, mesmo se pedir de novo
    n = len(MENSAGENS)
    for _ in range(120):
        if sql('select count(*) from whatsapp_resumo where dia=current_date') == '1': break
        time.sleep(1)
    resposta('Bom dia!', n - 3 if n > 3 else 0, 30)
    time.sleep(65); assert sql('select count(*) from whatsapp_resumo') == '1' and sum('Bom dia!' in m for m in MENSAGENS) == 1, 'um resumo por dia'
    # vídeo do zero, sem Radar: "produto | ideia" (ou só a ideia), uma vez só, e abre a aprovação do tema
    n = len(MENSAGENS); assert dizer('VIDEO alicate de cutícula | fofoca no bar') == 202; resposta('Projeto criado', n)
    assert sql("select status||'|'||origin from content_project where topic='alicate de cutícula — fofoca no bar'") == 'WAITING_TOPIC_APPROVAL|AFILIADO'
    n = len(MENSAGENS); dizer('VIDEO alicate de cutícula | fofoca no bar'); resposta('acabou de ser criado', n)
    n = len(MENSAGENS); dizer('VIDEO um vídeo sobre organizar a mesa do escritório'); resposta('Projeto criado', n)
    assert sql("select count(*) from content_project where topic='um vídeo sobre organizar a mesa do escritório' and brief->>'produto' is not null") == '1'
    assert sql("select count(*) from radar_decision where projeto_id in (select id from content_project where topic like 'alicate%')") == '0', 'não mexe no Radar'
    # roteiro em modelo, catálogos e CRIAR ATOR (marco 120)
    n = len(MENSAGENS); dizer('ROTEIRO'); r = resposta('Cena 1', n); assert 'Atores:' in r['text'] and 'BUSCAR ATORES' in r['text']
    ROT = 'video sobre equipamentos de mecânica\n\nAtores: Claudinho Buchecha (borracheiro)\nVoz: Alex\nCenário: mecânica própria na frente de casa\nProblema: não alcança o parafuso da roda, o kit que muda de ângulo resolve\n\nCena 1\nCenário da oficina visto de fora e câmera se aproxima'
    antes = sql("select count(*) from content_project")
    n = len(MENSAGENS); dizer('ROTEIRO\n' + ROT); r = resposta('não existe', n)
    assert 'CRIAR ATOR Claudinho Buchecha' in r['text'] and sql("select count(*) from content_project") == antes, 'ator inexistente bloqueia, sem projeto'
    # menu: nome já vem no comando; voz por nome; tipo 2D
    n = len(MENSAGENS); dizer('CRIAR ATOR Claudinho Buchecha'); resposta('em uma frase', n)
    n = len(MENSAGENS); dizer('Borracheiro de bairro, gente boa e estourado'); resposta('por fora', n)
    n = len(MENSAGENS); dizer('PULAR'); resposta('por dentro', n)
    n = len(MENSAGENS); dizer('Reclama de tudo, mas ajuda todo mundo'); resposta('Qual *voz*', n)
    n = len(MENSAGENS); dizer('voz esquisita'); resposta('Não achei essa voz', n)
    n = len(MENSAGENS); dizer('Alex'); resposta('Como ele será feito', n)
    n = len(MENSAGENS); dizer('9'); resposta('Responda 1, 2, 3 ou 4', n)
    n = len(MENSAGENS); dizer('3'); r = resposta('cadastrado', n); assert '2D' in r['text'] and 'Arte 2D' in r['text'], r['text']
    assert sql("select tipo||'|'||voz||'|'||status||'|'||array_to_string(etapas_feitas,',')||'|'||origem from ator where chave='claudinho buchecha'") == '2D|pm_alex|EM_CRIACAO|FICHA,VOZ|WHATSAPP'
    assert sql("select count(*) from conversa_whatsapp") == '0', 'menu fechado'
    # o mesmo roteiro agora cria o projeto, avisando que o ator ainda está em criação e o cenário é parecido com o do catálogo
    n = len(MENSAGENS); dizer('ROTEIRO\n' + ROT); r = resposta('Projeto criado', n)
    assert 'em criação' in r['text'] and 'Garagem' in r['text'], r['text']
    assert sql("select status from content_project where topic='video sobre equipamentos de mecânica'") == 'WAITING_TOPIC_APPROVAL'
    got = sql("select status||'|'||(projeto_id is not null) from roteiro_modelo where status='PROJETO'"); assert got.startswith('PROJETO|t'), got
    # VIDEO com várias linhas também lê como roteiro (o jeito de escrever do operador)
    n = len(MENSAGENS); dizer('VIDEO sobre organizar cabos\nAtores: Protagonista\nVoz: Santa\nCenário: escritório\nCena 1: ele tropeça nos cabos'); resposta('Projeto criado', n)
    # catálogos
    n = len(MENSAGENS); dizer('BUSCAR ATORES'); r = resposta('Atores', n); assert 'Protagonista' in r['text'] and 'Claudinho Buchecha' in r['text'] and 'Arte 2D' in r['text'], r['text']
    n = len(MENSAGENS); dizer('BUSCAR DUBLADORES'); r = resposta('Dubladores', n); assert 'Santa' in r['text'] and 'Dora' in r['text']
    n = len(MENSAGENS); dizer('BUSCAR CENARIOS'); r = resposta('Cenários', n); assert 'Garagem' in r['text']
    # cancelar o menu; texto solto sem menu aberto continua sendo ignorado
    n = len(MENSAGENS); dizer('CRIAR ATOR'); resposta('*nome*', n)
    n = len(MENSAGENS); dizer('CANCELAR'); resposta('cancelei', n)
    inbox = len(MENSAGENS); assert dizer('oi tudo bem') == 202; time.sleep(1.5); assert len(MENSAGENS) == inbox
    n = len(MENSAGENS); dizer('AJUDA'); r = resposta('ROTEIRO', n); assert len(r['text']) < 1500, len(r['text'])
    print('OK: comandos de WhatsApp (RADAR, VIDEO, DESCARTAR, STATUS, AJUDA), contato único, lote de 48 h, sem repetir sugestão e resumo diário')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
