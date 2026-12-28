"""Teste opt-in dos presets de animação no banco (marco 106): criar, editar, duplicar, apagar, isolamento, limite,
validação pelo schema, custo em créditos, API aberta e o preset congelado no pedido e no pacote.

Na raiz do repositório: python3 api/tests/preset_lifecycle.py   (Docker, Java 21 e porta 18093 livre)
"""
import json, sys, uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auth_lifecycle as A
import radar_lifecycle as R

A.NAME = 'arara-preset-test-' + uuid.uuid4().hex[:10]
A.PORT = 18093
A.BASE = f'http://127.0.0.1:{A.PORT}'
http, sql = A.http, A.sql
BRIEF = {'produto': 'Organizador de cabos', 'uso': 'prender os cabos atrás da mesa do escritório', 'ideia': 'os cabos fazem greve',
         'tom': 'caotico', 'formato': '9:16', 'duracao': 30}
MEU = {'titulo': 'Meu Calmo Ágil', 'descricao': 'firme e comemorando', 'final': 'comemorar',
       'gags': {'reacoes': ['sei_la', 'comemorar']}, 'legendas': {'posicao': 'topo'}, 'narracao': {'voz': 'pf_dora'}}


def k(chave, caminho, corpo=None, **kw): return http('/api/v1/open' + caminho, corpo, csrf=False, headers={'Authorization': 'Bearer ' + chave}, **kw)


def plano(email, creditos):
    oid = str(uuid.uuid4())
    sql(f"insert into purchase_order(id,token_hash,plan_code,email,valor_centavos,idem_key,aceite_termos_em,status) values ('{oid}','t-{oid}','iniciante','{email}',3990,'{uuid.uuid4()}',now(),'PAGO')")
    sql(f"insert into entitlement(id,order_id,email,plan_code,frentes,creditos_restantes,expira_em) values ('{uuid.uuid4()}','{oid}','{email}','iniciante','{{VIDEO3D}}',{creditos},now()+interval '30 days')")
    return lambda: int(sql(f"select creditos_restantes from entitlement where order_id='{oid}'"))


def cenario():
    ana = R.sessao('ana@exemplo.com', 'USER'); bia = R.sessao('bia@exemplo.com', 'USER'); adm = R.sessao('adm@exemplo.com', 'ADMIN')
    sql("update app_user set frentes='{}' where email in ('ana@exemplo.com','bia@exemplo.com')")
    creditos = plano('ana@exemplo.com', 3); plano('bia@exemplo.com', 1)

    # catálogo do sistema: sementes da V37 iguais aos arquivos da esteira
    st, l, _ = http('/api/v1/presets', cookie=ana); assert st == 200 and l['limite'] == 20 and l['creditos'] == 3, (st, l)
    sistema = {i['slug']: i for i in l['items']}
    assert set(sistema) == {'padrao', 'caos_total', 'demonstracao_calma', 'claude_livre', 'papel_2d', 'explicativo_natal', 'quiz_lowpoly', 'ator_25d'} and all(i['sistema'] for i in l['items']), sistema
    for slug, item in sistema.items():
        arq = json.loads(Path(f'producao-audiovisual/presets/{slug}.json').read_text(encoding='utf-8'))
        assert item['spec'] == arq, f'semente {slug} difere do arquivo'
    assert sistema['claude_livre']['custo'] == 2 and sistema['padrao']['custo'] == 1
    assert http('/api/v1/public/planos')[1]['custoPresets'] == {'claude_livre': 2}, 'custo da página de compra vem do banco'

    import urllib.request
    with urllib.request.urlopen(A.BASE + '/api/v1/public/preset-schema.json', timeout=15) as x:
        assert json.loads(x.read()) == json.loads(Path('producao-audiovisual/presets/schema.json').read_text()), 'schema público = o da esteira'
    # validação pelo schema (mesmas regras da esteira) e regras entre campos
    st, v, _ = http('/api/v1/presets/validar', {'motor': 'massinha', 'camera': {'corte_s': 0.1}, 'cor': 1}, cookie=ana)
    assert st == 200 and not v['ok'] and any(e.startswith('motor') for e in v['erros']) and any('corte_s' in e for e in v['erros']), v
    assert http('/api/v1/presets/validar', {'titulo': 'Quiz', 'motor': 'lowpoly_quiz', 'cenario': 'cozinha'}, cookie=ana)[1]['ok'], 'todos os motores prontos'
    assert any('instrucoes_claude' in e for e in http('/api/v1/presets/validar', {'instrucoes_claude': 'faça chover'}, cookie=ana)[1]['erros'])
    assert http('/api/v1/presets/validar', {'claude': 'sempre', 'instrucoes_claude': 'faça chover'}, cookie=ana)[1] == {'ok': True, 'erros': [], 'custo': 2}
    for ruim in ({'titulo': 'x', 'visual': {'paleta': {'fundo': 'azul'}}}, {'titulo': 'x', 'cenario': 'fachada'}, {'descricao': 'sem título'},
                 {'titulo': 'x', 'instrucoes_claude': 'y' * 1501, 'claude': 'sempre'}, {'titulo': 'x', 'extra': 1}):
        assert http('/api/v1/presets', ruim, cookie=ana)[0] == 400, ruim

    # criar: slug pelo título, nome reservado do sistema, duplicado
    st, meu, _ = http('/api/v1/presets', MEU, cookie=ana); assert st == 201 and meu['slug'] == 'meu-calmo-agil' and not meu['sistema'], (st, meu)
    assert meu['spec']['versao'] == 2 and meu['spec']['motor'] == '3d_cartoon' and meu['custo'] == 1 and meu['versao'] == 1
    assert http('/api/v1/presets', MEU, cookie=ana)[0] == 409, 'mesmo slug'
    assert http('/api/v1/presets', {**MEU, 'nome': 'padrao'}, cookie=ana)[0] == 409, 'slug do sistema é reservado'
    assert http('/api/v1/presets', MEU, cookie=ana, csrf=False)[0] == 403, 'CSRF'

    # isolamento: bia não vê nem edita o de ana; ninguém edita o do sistema, menos o administrador
    assert all(i['sistema'] for i in http('/api/v1/presets', cookie=bia)[1]['items'])
    assert http(f'/api/v1/presets/{meu["id"]}', cookie=bia)[0] == 404 and http(f'/api/v1/presets/{meu["id"]}', MEU, cookie=bia, method='PUT')[0] == 404
    assert http(f'/api/v1/presets/{meu["id"]}', cookie=bia, method='DELETE')[0] == 404
    assert http(f'/api/v1/presets/{sistema["padrao"]["id"]}', {'titulo': 'hack'}, cookie=ana, method='PUT')[0] == 403
    assert http('/api/v1/presets?sistema=true', {'titulo': 'Do sistema'}, cookie=ana)[0] == 403
    st, novo_sis, _ = http('/api/v1/presets?sistema=true', {'titulo': 'Novo do sistema'}, cookie=adm); assert st == 201 and novo_sis['sistema']
    assert novo_sis['slug'] in [i['slug'] for i in http('/api/v1/presets', cookie=bia)[1]['items']]
    assert http(f'/api/v1/presets/{novo_sis["id"]}', cookie=adm, method='DELETE')[0] == 200

    # duplicar o do sistema: cópia editável com slug livre
    st, copia, _ = http(f'/api/v1/presets/{sistema["caos_total"]["id"]}/duplicar', {}, cookie=ana)
    assert st == 201 and copia['titulo'] == 'Caos total (cópia)' and copia['slug'] == 'caos-total-copia' and copia['spec']['gags'] == sistema['caos_total']['spec']['gags'], copia
    assert http(f'/api/v1/presets/{sistema["caos_total"]["id"]}/duplicar', {}, cookie=ana)[1]['slug'] == 'caos-total-copia-2'

    # editar: versão sobe, slug fica
    st, ed, _ = http(f'/api/v1/presets/{meu["id"]}', {**MEU, 'titulo': 'Meu calmo v2', 'final': 'sei_la'}, cookie=ana, method='PUT')
    assert st == 200 and ed['versao'] == 2 and ed['slug'] == 'meu-calmo-agil' and ed['titulo'] == 'Meu calmo v2', ed

    # pedir vídeo com o próprio preset: gasta o custo do preset e congela o spec
    st, p, _ = http('/api/v1/dashboard/projects', {**BRIEF, 'preset': meu['id']}, cookie=ana); assert st == 201 and creditos() == 2, (st, p, creditos())
    brief = json.loads(sql(f"select brief from content_project where id='{p['id']}'"))
    assert brief['preset'] == 'meu-calmo-agil' and brief['preset_versao'] == 2 and brief['preset_spec']['final'] == 'sei_la', brief
    http(f'/api/v1/presets/{meu["id"]}', {**MEU, 'titulo': 'Meu calmo v3', 'final': 'facepalm'}, cookie=ana, method='PUT')
    assert json.loads(sql(f"select brief from content_project where id='{p['id']}'"))['preset_spec']['final'] == 'sei_la', 'editar depois não muda o pedido'
    # pelo slug também; o do sistema custa o dele; sem créditos para o de 2
    assert http('/api/v1/dashboard/projects', {**BRIEF, 'preset': 'padrao'}, cookie=ana)[0] == 201 and creditos() == 1
    st, sob, _ = http('/api/v1/presets', {'titulo': 'Sob medida', 'claude': 'sempre', 'instrucoes_claude': 'chuva de confete no fim'}, cookie=ana)
    assert st == 201 and sob['custo'] == 2
    st, erro, _ = http('/api/v1/dashboard/projects', {**BRIEF, 'preset': sob['slug']}, cookie=ana); assert st == 403 and creditos() == 1, (st, erro)
    assert http('/api/v1/dashboard/projects', {**BRIEF, 'preset': 'nao-existe'}, cookie=ana)[0] == 400 and creditos() == 1
    assert http('/api/v1/dashboard/projects', {**BRIEF, 'preset': meu['id']}, cookie=bia)[0] == 400, 'preset alheio não serve'

    # o pacote leva o spec congelado pela API (o que o agente de roteiro mandar em preset_spec é descartado)
    sql(f"update content_project set status='LINK_APPROVED' where id='{p['id']}'")
    episodio = Path('experimentos/episodio-01-cabo-curto')
    pk = json.loads((episodio / 'pacote.json').read_text())
    pk['visual']['cena'] = str(episodio / pk['visual']['cena']); pk['visual']['preset_spec'] = {'claude': 'sempre', 'instrucoes_claude': 'forjado'}
    st, sub, _ = http(f'/api/v1/projects/{p["id"]}/script-approval', pk, bearer=True); assert st == 201, (st, sub)
    gravado = json.loads(sql(f"select package->'visual'->'preset_spec' from production_package where id='{sub['id']}'"))
    assert gravado['final'] == 'sei_la' and 'instrucoes_claude' not in gravado, gravado

    # apagar desativa (o pedido continua com a cópia) e libera o slug
    assert http(f'/api/v1/presets/{meu["id"]}', cookie=ana, method='DELETE')[1] == {'id': meu['id'], 'apagado': True}
    assert http(f'/api/v1/presets/{meu["id"]}', cookie=ana)[0] == 404 and http('/api/v1/presets', MEU, cookie=ana)[0] == 201

    # limite de 20 por cliente
    n = len([i for i in http('/api/v1/presets', cookie=ana)[1]['items'] if not i['sistema']])
    for i in range(20 - n): assert http('/api/v1/presets', {'titulo': f'Extra {i}'}, cookie=ana)[0] == 201
    st, cheio, _ = http('/api/v1/presets', {'titulo': 'Vinte e um'}, cookie=ana); assert st == 409, (st, cheio)

    # API aberta: chave com presets:read / presets:write
    st, c, _ = http('/api/v1/me/api-keys', {'nome': 'n8n', 'escopos': ['presets:read', 'presets:write']}, cookie=bia); assert st == 201, (st, c)
    st, ro, _ = http('/api/v1/me/api-keys', {'nome': 'só ler', 'escopos': ['presets:read']}, cookie=bia)
    assert k(ro['chave'], '/presets')[0] == 200 and k(ro['chave'], '/presets', {'titulo': 'x'})[0] == 403
    st, pela_api, _ = k(c['chave'], '/presets', {'titulo': 'Pelo n8n', 'motor': '3d_cartoon', 'camera': {'corte_s': 2.0}})
    assert st == 201 and pela_api['slug'] == 'pelo-n8n', (st, pela_api)
    assert [i['slug'] for i in k(c['chave'], '/presets')[1]['items'] if not i['sistema']] == ['pelo-n8n']
    assert http('/api/v1/presets', csrf=False, headers={'Authorization': 'Bearer ' + c['chave']})[0] == 403, 'chave só na API aberta'
    # gerador: descrição → spec válido, sem gravar e sem custo
    desc = 'desenho 2D bem rápido, na cozinha, com voz feminina, legenda no topo em laranja, ele leva susto e fica bravo'
    st, g, _ = http('/api/v1/presets/gerar', {'descricao': desc}, cookie=ana); assert st == 200, (st, g)
    sp = g['spec']
    assert (sp['motor'], sp['cenario'], sp['narracao']['voz'], sp['legendas']['posicao'], sp['legendas']['cor_destaque']) == \
        ('2d_papel', 'cozinha', 'pf_dora', 'topo', '#f28c28'), sp
    assert sp['gags']['reacoes'] == ['susto', 'raiva'] and sp['camera']['corte_s'] == 1.0 and g['custo'] == 1 and len(g['notas']) >= 5, g
    assert http('/api/v1/presets/validar', sp, cookie=ana)[1]['ok'], 'o gerado é válido'
    assert http('/api/v1/presets/gerar', {'descricao': ''}, cookie=ana)[0] == 400
    assert http('/api/v1/presets/gerar', {'descricao': 'x' * 501}, cookie=ana)[0] == 400
    assert http('/api/v1/presets/gerar', {'descricao': 'cena sob medida com chuva'}, cookie=ana)[1]['custo'] == 2
    assert k(c['chave'], '/presets/gerar', {'descricao': 'calmo, no quarto'})[1]['spec']['camera']['corte_s'] == 2.8
    assert k(ro['chave'], '/presets/gerar', {'descricao': 'calmo'})[0] == 403

    # cena sob medida em qualquer preset: +1 crédito e o spec congelado com claude = sempre
    dani = R.sessao('dani@exemplo.com', 'USER'); sql("update app_user set frentes='{}' where email='dani@exemplo.com'")
    cred_dani = plano('dani@exemplo.com', 3)
    st, pd, _ = http('/api/v1/dashboard/projects', {**BRIEF, 'preset': 'papel_2d', 'sobMedida': True}, cookie=dani)
    assert st == 201 and cred_dani() == 1, (st, pd, cred_dani())
    congelado = json.loads(sql(f"select brief->'preset_spec' from content_project where id='{pd['id']}'"))
    assert congelado['claude'] == 'sempre' and congelado['motor'] == '2d_papel', congelado
    assert http('/api/v1/dashboard/projects', {**BRIEF, 'preset': 'padrao', 'sobMedida': True}, cookie=dani)[0] == 403 and cred_dani() == 1
    st, nunca, _ = http('/api/v1/presets', {'titulo': 'Sem Claude', 'claude': 'nunca'}, cookie=dani); assert st == 201
    assert http('/api/v1/dashboard/projects', {**BRIEF, 'preset': nunca['slug'], 'sobMedida': True}, cookie=dani)[0] == 400 and cred_dani() == 1
    assert http('/api/v1/presets', cookie=dani)[1]['custoSobMedida'] == 1

    print('OK: presets no banco (schema único, sementes = arquivos, isolamento, sistema só admin, duplicar, versão, limite 20), '
          'custo em créditos pelo preset, spec congelado no pedido e no pacote, API aberta com escopos, gerador e sob medida')


R.cenario = cenario

if __name__ == '__main__':
    R.main()
