"""Radar de produtos. Exemplos (na raiz do repositório, com ARARA_API_TOKEN no ambiente):

  PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.radar semear
  PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.radar rodar --fonte google_trends
  PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.radar rodar --fonte youtube --nicho cozinha   # exige YOUTUBE_API_KEY
"""
import argparse
import os
import sys

from . import coletores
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
    r = sub.add_parser('rodar'); r.add_argument('--fonte', required=True, choices=[coletores.FONTE_TRENDS, coletores.FONTE_YOUTUBE]); r.add_argument('--nicho', choices=sorted(NICHOS))
    a = p.parse_args(argv)
    try:
        api = ApiRadar()
        print(semear(api), 'nichos' if a.cmd == 'semear' else '') if a.cmd == 'semear' else print(rodar(api, a.fonte, a.nicho))
    except ErroApi as e:
        print(f'Erro: {e}', file=sys.stderr); return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
