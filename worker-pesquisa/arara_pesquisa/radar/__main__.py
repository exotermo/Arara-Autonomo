"""Radar de produtos. Exemplos (na raiz do repositório, com ARARA_API_TOKEN no ambiente):

  PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.radar semear
  PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.radar rodar --fonte google_trends
  PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.radar rodar --fonte youtube --nicho cozinha   # exige YOUTUBE_API_KEY
"""
import argparse
from pathlib import Path
import json
import os
import re
import sys
import time

from . import coletores, funil, marketplaces, feed_shopee, ml_afiliados, ml_api, pipeline, shopee_api, sugerir as sugestao
from .cliente import ApiRadar, ErroApi
from .nichos import NICHOS
from ..tendencias.fontes import SourceError


def semear(api):
    for slug, (nome, _) in NICHOS.items():
        api.nicho(slug, nome, 'SEED')
    return len(NICHOS)


def rodar(api, fonte, nicho=None, coletar=None):
    """Abre a coleta, grava os sinais e fecha com o status certo. Falha de fonte vira ERRO, nunca derruba o resto."""
    run = api.abrir_run(fonte, nicho)
    try:
        linhas = coletar() if coletar else _coletar(fonte, nicho)
        novos, _ = api.sinais(run, linhas) if linhas else (0, [])
        api.fechar_run(run, 'OK', len(linhas))
        return {'run': run, 'sinais': len(linhas), 'novos': novos}
    except (SourceError, ValueError, KeyError) as e:
        api.fechar_run(run, 'ERRO', 0, str(e))
        return {'run': run, 'erro': str(e)}


def rodar_amazon(api, nicho, obter, limite=30, classificar=None):
    """Mais vendidos da Amazon BR no departamento do nicho: sinal de origem + produto com score. Bloqueio vira BLOQUEADO."""
    run = api.abrir_run(pipeline.FONTE_AMAZON, nicho)
    try:
        brutos = marketplaces.coletar_amazon(marketplaces.CATEGORIAS_AMAZON[nicho], obter, limite)
    except marketplaces.Bloqueado as e:
        api.fechar_run(run, 'BLOQUEADO', 0, str(e)); return {'run': run, 'bloqueado': str(e)}
    except (KeyError, ValueError) as e:
        api.fechar_run(run, 'ERRO', 0, str(e)); return {'run': run, 'erro': str(e)}
    brutos = funil.sem_duplicados(brutos)
    lumi = classificar([b['nome'] for b in brutos]) if classificar else [None] * len(brutos)
    pares = [pipeline.montar_produto(b, nicho, lumi=l) for b, l in zip(brutos, lumi)]
    _, ids = api.sinais(run, [s for _, s in pares]) if pares else (0, [])
    gravados = 0
    for corpo, _ in pares:
        if corpo['score'] > 0 or 'motivo_zero' not in corpo['scoreDetalhe']:   # risco (score 0 com motivo) não entra no Radar
            api.produto(corpo); gravados += 1
    api.fechar_run(run, 'OK', gravados)
    return {'run': run, 'lidos': len(brutos), 'gravados': gravados}


def rodar_amazon_profundo(api, departamento, obter, classificar=None, subcategorias=8, pausa=6, dormir=time.sleep):
    """Um departamento inteiro: mais vendidos (2 páginas), novidades e em alta, mais as principais subcategorias. Cada produto junta
    um sinal por lista em que aparece. Bloqueio da Amazon interrompe tudo (Bloqueado sobe para quem chamou)."""
    nicho = marketplaces.DEPARTAMENTOS[departamento]
    run = api.abrir_run(pipeline.FONTE_AMAZON, nicho)
    achados = {}   # url -> produto bruto com sinais

    def juntar(produtos, lista, sub_nome=None):
        for p in produtos:
            a = achados.setdefault(p['url'], {**p, 'sinais': [], 'subcategoria': sub_nome, 'departamento': departamento})
            if not any(s['fonte'] == 'amazon_' + lista.replace('-', '_') for s in a['sinais']):
                a['sinais'].append({'fonte': 'amazon_' + lista.replace('-', '_'), 'posicao': p.get('posicao')})
            if sub_nome and not a.get('subcategoria'): a['subcategoria'] = sub_nome

    try:
        subs = []
        for lista, pagina in (('bestsellers', 1), ('bestsellers', 2), ('new-releases', 1), ('movers-and-shakers', 1)):
            produtos, achadas = marketplaces.coletar_lista(marketplaces.url_lista(departamento, lista, pagina=pagina), obter)
            juntar(produtos, lista)
            if lista == 'bestsellers' and pagina == 1: subs = achadas
            dormir(pausa)
        for sub in subs[:subcategorias]:
            produtos, _ = marketplaces.coletar_lista(marketplaces.url_lista(departamento, 'bestsellers', sub['id']), obter)
            juntar(produtos, 'bestsellers', sub['nome'])
            dormir(pausa)
    except marketplaces.Bloqueado as e:
        api.fechar_run(run, 'BLOQUEADO', 0, str(e)); raise
    except (KeyError, ValueError) as e:
        api.fechar_run(run, 'ERRO', 0, str(e)); return {'run': run, 'erro': str(e)}
    brutos = funil.sem_duplicados(list(achados.values()))
    lumi = classificar([b['nome'] for b in brutos]) if classificar else [None] * len(brutos)
    pares = [pipeline.montar_produto(b, nicho, lumi=l) for b, l in zip(brutos, lumi)]
    _, ids = api.sinais(run, [s for _, s in pares]) if pares else (0, [])
    gravados = 0
    for corpo, _ in pares:
        if corpo['score'] > 0 or 'motivo_zero' not in corpo['scoreDetalhe']:
            api.produto(corpo); gravados += 1
    api.fechar_run(run, 'OK', gravados)
    return {'run': run, 'lidos': len(brutos), 'gravados': gravados, 'subcategorias': min(len(subs), subcategorias)}


def rodizio_amazon(arquivo, departamentos, fazer, limite_s=0, agora=time.time):
    """Percorre os departamentos começando pelos feitos há mais tempo e para de começar novos depois de limite_s
    (0 = sem limite). O que ficar de fora entra primeiro na próxima coleta. fazer(dep) devolve False para parar tudo."""
    try: feitos = json.loads(arquivo.read_text(encoding='utf-8')) if arquivo else {}
    except (OSError, ValueError): feitos = {}
    inicio, rodados = agora(), []
    for dep in sorted(departamentos, key=lambda d: feitos.get(d, 0)):
        if limite_s and agora() - inicio >= limite_s: break
        if fazer(dep) is False: break
        rodados.append(dep); feitos[dep] = agora()
        if arquivo:
            arquivo.parent.mkdir(parents=True, exist_ok=True)
            arquivo.write_text(json.dumps(feitos), encoding='utf-8')
    return rodados


SONDAS = {'shopee_br': 'https://shopee.com.br/', 'mercado_livre_br': 'https://www.mercadolivre.com.br/mais-vendidos'}


def rodar_assistido(api, fonte, nicho_padrao, urls, obter, limite=60, classificar=None, pausa=8, dormir=time.sleep):
    """Shopee ou Mercado Livre pelo perfil assistido: uma ou mais páginas, produtos com score. Bloqueio fecha a coleta como BLOQUEADO."""
    marketplace = {'shopee_br': 'SHOPEE', 'mercado_livre_br': 'MERCADO_LIVRE'}[fonte]
    run = api.abrir_run(fonte, nicho_padrao)
    achados = {}
    try:
        for url in urls:
            for p in marketplaces.coletar_assistido(fonte, url, obter, limite):
                achados.setdefault(p['url'], p)
            dormir(pausa)
    except marketplaces.Bloqueado as e:
        api.fechar_run(run, 'BLOQUEADO', 0, str(e)); return {'run': run, 'bloqueado': str(e)}
    brutos = funil.sem_duplicados(list(achados.values()))
    lumi = classificar([b['nome'] for b in brutos]) if classificar else [None] * len(brutos)
    pares = [pipeline.montar_produto(b, nicho_padrao, marketplace=marketplace, fonte=fonte, lumi=l) for b, l in zip(brutos, lumi)]
    _, ids = api.sinais(run, [s for _, s in pares]) if pares else (0, [])
    gravados = 0
    for corpo, _ in pares:
        if corpo['score'] > 0 or 'motivo_zero' not in corpo['scoreDetalhe']:
            api.produto(corpo); gravados += 1
    api.fechar_run(run, 'OK' if gravados else 'ERRO', gravados, None if gravados else 'Página aberta, mas nenhum produto reconhecido')
    return {'run': run, 'lidos': len(brutos), 'gravados': gravados}


def rodar_shopee_api(api, nicho, termos, buscar, classificar=None, paginas=2, pausa=2, dormir=time.sleep):
    """Shopee pela API oficial de afiliados: mais vendidos por termo do nicho, com vendas e comissão reais no score."""
    run = api.abrir_run('shopee_br', nicho)
    achados, falhas, ultimo = {}, 0, None
    for termo in termos:
        for pg in range(1, paginas + 1):
            try:
                for p in buscar(termo, pg):
                    achados.setdefault(p['url'], p)
            except shopee_api.ErroShopee as e:   # uma página que falhou não derruba o nicho: segue com o que veio
                falhas += 1; ultimo = str(e)
            dormir(pausa)
    if not achados and falhas:
        api.fechar_run(run, 'ERRO', 0, ultimo); return {'run': run, 'erro': ultimo}
    brutos = funil.sem_duplicados(list(achados.values()))
    lumi = classificar([b['nome'] for b in brutos]) if classificar else [None] * len(brutos)
    pares = [pipeline.montar_produto(b, nicho, marketplace='SHOPEE', fonte='shopee_br', lumi=l) for b, l in zip(brutos, lumi)]
    _, ids = api.sinais(run, [s for _, s in pares]) if pares else (0, [])
    gravados = 0
    for corpo, _ in pares:
        if corpo['score'] > 0 or 'motivo_zero' not in corpo['scoreDetalhe']:
            api.produto(corpo); gravados += 1
    api.fechar_run(run, 'OK', gravados)
    return {'run': run, 'lidos': len(brutos), 'gravados': gravados}


def rodar_ml_api(api, categorias, mais_vendidos, classificar=None, pausa=1, dormir=time.sleep):
    """Mercado Livre pela API oficial: mais vendidos de cada categoria. O nicho vem do título (regra, depois Lumi)."""
    run = api.abrir_run('mercado_livre_br')
    achados = {}
    try:
        for cat in categorias:
            for p in mais_vendidos(cat['id']):
                achados.setdefault(p['url'], {**p, 'categoria': cat['nome']})
            dormir(pausa)
    except ml_api.ErroML as e:
        api.fechar_run(run, 'ERRO', 0, str(e)); return {'run': run, 'erro': str(e)}
    brutos = funil.sem_duplicados(list(achados.values()))
    lumi = classificar([b['nome'] for b in brutos]) if classificar else [None] * len(brutos)
    pares = [pipeline.montar_produto(b, b['categoria'][:60], marketplace='MERCADO_LIVRE', fonte='mercado_livre_br', lumi=l) for b, l in zip(brutos, lumi)]
    _, ids = api.sinais(run, [s for _, s in pares]) if pares else (0, [])
    gravados = 0
    for corpo, _ in pares:
        if corpo['score'] > 0 or 'motivo_zero' not in corpo['scoreDetalhe']:
            api.produto(corpo); gravados += 1
    api.fechar_run(run, 'OK' if gravados else 'ERRO', gravados, None if gravados else 'A API respondeu, mas sem produtos')
    return {'run': run, 'lidos': len(brutos), 'gravados': gravados}


def rodar_feed_shopee(api, urls, ler_linhas, por_nicho=100, classificar=None):
    """Importa o feed oficial de produtos da Shopee: melhores candidatos por nicho (curtidas), com score."""
    run = api.abrir_run('shopee_br')
    try:
        achados = {}
        for url in urls:
            for nicho, itens in feed_shopee.melhores_por_nicho(ler_linhas(url), por_nicho).items():
                for p in itens: achados.setdefault(p['url'], (nicho, p))
    except (OSError, ValueError, KeyError) as e:   # URLError é OSError; a mensagem não leva o link (é uma chave)
        api.fechar_run(run, 'ERRO', 0, f'Falha ao ler o feed ({type(e).__name__})'); return {'run': run, 'erro': type(e).__name__}
    pares_brutos = [(n, p) for n, p in achados.values()]
    lumi = classificar([p['nome'] for _, p in pares_brutos]) if classificar else [None] * len(pares_brutos)
    pares = [pipeline.montar_produto(p, n, marketplace='SHOPEE', fonte='shopee_feed', lumi=l) for (n, p), l in zip(pares_brutos, lumi)]
    gravados = 0
    for i in range(0, len(pares), 200):
        _, _ = api.sinais(run, [s for _, s in pares[i:i + 200]])
    for corpo, _ in pares:
        if corpo['score'] > 0 or 'motivo_zero' not in corpo['scoreDetalhe']:
            api.produto(corpo); gravados += 1
    api.fechar_run(run, 'OK' if gravados else 'ERRO', gravados, None if gravados else 'Feed lido, mas nenhum produto passou nos filtros')
    return {'run': run, 'gravados': gravados}


def rodar_importar_ml(api, textos, classificar=None):
    """Produtos de páginas da Central de afiliados do Mercado Livre salvas à mão: com vendas e % de ganho reais no score."""
    run = api.abrir_run('mercado_livre_br')
    achados = {}
    for t in textos:
        for p in ml_afiliados.ler(t):
            achados.setdefault(p['url'], p)
    brutos = funil.sem_duplicados(list(achados.values()))
    lumi = classificar([b['nome'] for b in brutos]) if classificar else [None] * len(brutos)
    pares = [pipeline.montar_produto(b, 'mercado-livre', marketplace='MERCADO_LIVRE', fonte='mercado_livre_afiliados', lumi=l) for b, l in zip(brutos, lumi)]
    for i in range(0, len(pares), 200): api.sinais(run, [s for _, s in pares[i:i + 200]])
    gravados = 0
    for corpo, _ in pares:
        if corpo['score'] > 0 or 'motivo_zero' not in corpo['scoreDetalhe']:
            api.produto(corpo); gravados += 1
    api.fechar_run(run, 'OK' if gravados else 'ERRO', gravados, None if gravados else 'Nenhum produto reconhecido no arquivo (salve a página completa depois de rolar)')
    return {'run': run, 'lidos': len(brutos), 'gravados': gravados}


def sondar_fonte(api, fonte, obter):
    """Shopee e Mercado Livre bloqueiam navegador automatizado nas páginas públicas: registra o estado real no painel."""
    run = api.abrir_run(fonte)
    try:
        marketplaces.sondar(SONDAS[fonte], obter)
    except marketplaces.Bloqueado as e:
        api.fechar_run(run, 'BLOQUEADO', 0, str(e)); return {'run': run, 'bloqueado': str(e)}
    api.fechar_run(run, 'ERRO', 0, 'Página acessível, mas o coletor desta fonte ainda não foi escrito'); return {'run': run, 'erro': 'coletor não implementado'}


def _coletar(fonte, nicho):
    if fonte == coletores.FONTE_TRENDS:
        return coletores.google_trends()
    if fonte == coletores.FONTE_YOUTUBE:
        chave = os.environ.get('YOUTUBE_API_KEY', '')
        if not chave: raise ValueError('YOUTUBE_API_KEY ausente no ambiente')
        slugs = [nicho] if nicho else list(NICHOS)
        return [l for s in slugs for l in coletores.youtube(chave, coletores.consultas_do_nicho(s))]
    raise ValueError('Fonte desconhecida')


def main(argv=None):
    p = argparse.ArgumentParser(prog='arara_pesquisa.radar')
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('semear', help='cria os nichos semente')
    sub.add_parser('ideias', help='gera a ideia de vídeo dos melhores produtos olhando a foto (Claude)')
    sub.add_parser('sugerir', help='sugere nichos específicos a partir dos produtos coletados')
    r = sub.add_parser('rodar'); r.add_argument('--fonte', required=True, choices=[coletores.FONTE_TRENDS, coletores.FONTE_YOUTUBE, pipeline.FONTE_AMAZON, *SONDAS]); r.add_argument('--nicho', choices=sorted(NICHOS)); r.add_argument('--lumi', action='store_true', help='usa o Lumi local (LUMI_API_TOKEN) para nicho e nota de vídeo'); r.add_argument('--profundo', action='store_true', help='Amazon: todos os departamentos, 2 páginas, novidades, em alta e subcategorias'); r.add_argument('--departamento', choices=sorted(marketplaces.DEPARTAMENTOS)); r.add_argument('--feed', action='store_true', help='Shopee: importa o Feed de produto do portal de afiliados (SHOPEE_FEED_URLS no ambiente)'); r.add_argument('--api', action='store_true', help='Shopee: API oficial de afiliados (SHOPEE_APP_ID e SHOPEE_APP_SECRET no ambiente)'); r.add_argument('--assistido', action='store_true', help='Shopee/Mercado Livre: usa o perfil em que você já entrou (janela visível)')
    im = sub.add_parser('importar-ml', help='importa páginas salvas da Central de afiliados do Mercado Livre'); im.add_argument('arquivos', nargs='*'); im.add_argument('--pasta', help='importa os arara-ml-*.json novos desta pasta e marca como .importado'); im.add_argument('--observar', action='store_true', help='com --pasta: fica vigiando a pasta (Ctrl+C para parar)'); im.add_argument('--lumi', action='store_true')
    ab = sub.add_parser('abrir', help='abre a janela da fonte para você entrar na conta e resolver verificações'); ab.add_argument('--fonte', required=True, choices=sorted(marketplaces.ENTRADA))
    a = p.parse_args(argv)
    try:
        if a.cmd == 'abrir':   # só abre a janela para você; não fala com a API nem precisa do token
            marketplaces.abrir_para_humano(a.fonte); return 0
        api = ApiRadar()
        pipeline.DESEMPENHO.update(api.desempenho())   # marco 110: vídeos já publicados no nicho entram na nota
        if a.cmd == 'semear': print(semear(api), 'nichos')
        elif a.cmd == 'importar-ml':
            lumi = funil.classificar if a.lumi else None
            if a.pasta:
                pasta = Path(a.pasta).expanduser()
                while True:
                    novos = sorted(pasta.glob('arara-ml-*.json'))
                    if novos:
                        print('mercado_livre_br', len(novos), 'arquivo(s)', rodar_importar_ml(api, [f.read_text(encoding='utf-8', errors='replace') for f in novos], classificar=lumi), flush=True)
                        for f in novos: f.rename(f.with_name(f.name + '.importado'))
                    if not a.observar: break
                    time.sleep(10)
            else:
                if not a.arquivos: p.error('informe arquivos ou --pasta')
                textos = [Path(f).expanduser().read_text(encoding='utf-8', errors='replace') for f in a.arquivos]
                print('mercado_livre_br', rodar_importar_ml(api, textos, classificar=lumi))
        elif a.cmd == 'ideias':
            from . import ideias
            ideias.rodar(api)
        elif a.cmd == 'sugerir':
            lista = sugestao.sugerir(api.produtos())
            for n in lista: api.nicho(n['slug'], n['nome'], 'SUGERIDO', ativo=False, score=n['score'], motivos=n['motivos'], produtos_ids=n.get('ids'))
            print(len(lista), 'nichos sugeridos')
        elif a.fonte == pipeline.FONTE_AMAZON and a.profundo:
            obter, fechar = marketplaces.abrir_navegador()
            try:
                def fazer(dep):
                    try: print(dep, rodar_amazon_profundo(api, dep, obter, classificar=funil.classificar if a.lumi else None), flush=True)
                    except marketplaces.Bloqueado as e: print(dep, 'BLOQUEADO, parando a Amazon:', e); return False
                if a.departamento: fazer(a.departamento)
                else:
                    arq = os.environ.get('ARARA_AMAZON_RODIZIO')
                    feitos = rodizio_amazon(Path(arq) if arq else None, list(marketplaces.DEPARTAMENTOS), fazer,
                                            int(os.environ.get('ARARA_AMAZON_LIMITE_S', '0') or 0))
                    print('amazon:', len(feitos), 'de', len(marketplaces.DEPARTAMENTOS), 'departamentos nesta coleta', flush=True)
            finally: fechar()
        elif a.fonte == pipeline.FONTE_AMAZON:
            obter, fechar = marketplaces.abrir_navegador()
            try:
                for slug in ([a.nicho] if a.nicho else list(marketplaces.CATEGORIAS_AMAZON)):
                    print(slug, rodar_amazon(api, slug, obter, classificar=funil.classificar if a.lumi else None)); time.sleep(6)   # ritmo lento: uma categoria a cada poucos segundos
            finally: fechar()
        elif a.fonte == 'mercado_livre_br' and a.api:
            cid, segredo = os.environ.get('ML_CLIENT_ID', ''), os.environ.get('ML_CLIENT_SECRET', '')
            if not cid or not segredo:
                print('Faltam ML_CLIENT_ID e ML_CLIENT_SECRET no .env (app em developers.mercadolivre.com.br).', file=sys.stderr); return 1
            cli = ml_api.ClienteML(cid, segredo)
            try: cats = cli.categorias()
            except ml_api.ErroML as e:
                run = api.abrir_run('mercado_livre_br'); api.fechar_run(run, 'ERRO', 0, str(e)); print(str(e), file=sys.stderr); return 1
            print('mercado_livre_br', rodar_ml_api(api, cats, cli.mais_vendidos, classificar=funil.classificar if a.lumi else None), flush=True)
        elif a.fonte == 'shopee_br' and a.feed:
            urls = [u.strip() for u in os.environ.get('SHOPEE_FEED_URLS', '').split(',') if u.strip().startswith('https://affiliate.shopee.com.br/')]
            if not urls:
                print('Falta SHOPEE_FEED_URLS no .env (links de Feed de produto do portal de afiliados).', file=sys.stderr); return 1
            print('shopee_br', rodar_feed_shopee(api, urls, feed_shopee.ler_linhas, classificar=funil.classificar if a.lumi else None), flush=True)
        elif a.fonte == 'shopee_br' and a.api:
            app, segredo = os.environ.get('SHOPEE_APP_ID', ''), os.environ.get('SHOPEE_APP_SECRET', '')
            if not app or not segredo:
                cred = api.credencial_shopee() or {}   # Integrações → Afiliados da plataforma
                app, segredo = cred.get('appId', ''), cred.get('secret', '')
            if not app or not segredo:
                print('Falta a credencial da Shopee: cadastre em Integrações → Afiliados (ou SHOPEE_APP_ID e SHOPEE_APP_SECRET no .env).', file=sys.stderr); return 1
            seguidas = 0
            for slug in ([a.nicho] if a.nicho else list(NICHOS)):
                r = rodar_shopee_api(api, slug, NICHOS[slug][1][:3], lambda t, pg: shopee_api.buscar(app, segredo, t, pg), classificar=funil.classificar if a.lumi else None)
                print(slug, r, flush=True)
                seguidas = seguidas + 1 if 'erro' in r else 0
                if seguidas >= 3: break   # três nichos seguidos sem nada: a API está fora, não insiste
        elif a.fonte in SONDAS and a.assistido:
            obter, fechar = marketplaces.abrir_navegador(perfil=a.fonte, js_cards=marketplaces.JS_ANCHORS)
            try:
                lumi = funil.classificar if a.lumi else None
                if a.fonte == 'mercado_livre_br':
                    _, _, _, cats = obter(marketplaces.ENTRADA[a.fonte])   # só para ler os links das categorias abaixo
                    urls = [marketplaces.ENTRADA[a.fonte]] + [c['href'] for c in cats if c.get('cat') and re.fullmatch(r'https://www\.mercadolivre\.com\.br/mais-vendidos/MLB\d{2,8}', c['href'])][:15]
                    print(a.fonte, rodar_assistido(api, a.fonte, 'organizacao-casa', urls, obter, classificar=lumi), flush=True)
                else:
                    for slug in ([a.nicho] if a.nicho else list(NICHOS)):
                        r = rodar_assistido(api, a.fonte, slug, marketplaces.urls_shopee(coletores.consultas_do_nicho(slug, 2)), obter, classificar=lumi)
                        print(slug, r, flush=True)
                        if 'bloqueado' in r: break
            finally: fechar()
        elif a.fonte in SONDAS:
            obter, fechar = marketplaces.abrir_navegador()
            try: print(a.fonte, sondar_fonte(api, a.fonte, obter))
            finally: fechar()
        else: print(rodar(api, a.fonte, a.nicho))
    except ErroApi as e:
        print(f'Erro: {e}', file=sys.stderr); return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
