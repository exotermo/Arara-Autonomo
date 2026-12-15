"""Radar de produtos. Exemplos (na raiz do repositório, com ARARA_API_TOKEN no ambiente):

  PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.radar semear
  PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.radar rodar --fonte google_trends
  PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.radar rodar --fonte youtube --nicho cozinha   # exige YOUTUBE_API_KEY
"""
import argparse
import os
import sys
import time

from . import coletores, funil, marketplaces, pipeline, sugerir as sugestao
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


SONDAS = {'shopee_br': 'https://shopee.com.br/', 'mercado_livre_br': 'https://www.mercadolivre.com.br/mais-vendidos'}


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
    sub.add_parser('sugerir', help='sugere nichos específicos a partir dos produtos coletados')
    r = sub.add_parser('rodar'); r.add_argument('--fonte', required=True, choices=[coletores.FONTE_TRENDS, coletores.FONTE_YOUTUBE, pipeline.FONTE_AMAZON, *SONDAS]); r.add_argument('--nicho', choices=sorted(NICHOS)); r.add_argument('--lumi', action='store_true', help='usa o Lumi local (LUMI_API_TOKEN) para nicho e nota de vídeo')
    a = p.parse_args(argv)
    try:
        api = ApiRadar()
        if a.cmd == 'semear': print(semear(api), 'nichos')
        elif a.cmd == 'sugerir':
            lista = sugestao.sugerir(api.produtos())
            for n in lista: api.nicho(n['slug'], n['nome'], 'SUGERIDO', ativo=False, score=n['score'], motivos=n['motivos'])
            print(len(lista), 'nichos sugeridos')
        elif a.fonte == pipeline.FONTE_AMAZON:
            obter, fechar = marketplaces.abrir_navegador()
            try:
                for slug in ([a.nicho] if a.nicho else list(marketplaces.CATEGORIAS_AMAZON)):
                    print(slug, rodar_amazon(api, slug, obter, classificar=funil.classificar if a.lumi else None)); time.sleep(6)   # ritmo lento: uma categoria a cada poucos segundos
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
