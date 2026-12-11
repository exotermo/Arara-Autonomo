"""Consulta pacotes aprovados que esperam cena e registra a cena pronta (passo manual do Claude).

  PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.roteiro.cena pendentes
  PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.roteiro.cena mostrar <pacote>
  PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.roteiro.cena pronta <pacote>

`pronta` confere que o arquivo indicado em visual.cena existe em experimentos/, calcula o SHA-256 e o registra na
API. Só então o pacote aparece para o worker audiovisual, que roda apenas a cena com esse hash.
"""
import argparse
import hashlib
import json
import os
import sys

from .agente import Api, ErroApi
from .proposta import RAIZ


def main(argv=None):
    ap = argparse.ArgumentParser(description='Cena dos pacotes gerados pelo agente de roteiro.')
    ap.add_argument('acao', choices=['pendentes', 'mostrar', 'pronta'])
    ap.add_argument('pacote', nargs='?')
    ap.add_argument('--api', default=os.environ.get('ARARA_API_URL', 'http://127.0.0.1:8085'))
    a = ap.parse_args(argv)
    try:
        api = Api(a.api, os.environ.get('ARARA_API_TOKEN', ''))
        if a.acao == 'pendentes':
            _, r = api.chamar('GET', '/api/v1/production-packages?status=NEEDS_SCENE&limit=100')
            print(json.dumps(r['items'], ensure_ascii=False, indent=1, default=str))
            return 0
        if not a.pacote:
            ap.error('informe o id do pacote')
        _, pk = api.chamar('GET', f'/api/v1/production-packages/{a.pacote}')
        if a.acao == 'mostrar':
            print(json.dumps(pk, ensure_ascii=False, indent=1, default=str))
            return 0
        rel = pk['package']['visual']['cena']
        exp = (RAIZ / 'experimentos').resolve()
        arquivo = (RAIZ / rel).resolve()
        if not (rel.startswith('experimentos/') and arquivo.is_relative_to(exp) and arquivo.is_file() and arquivo.suffix == '.py'):
            print(f'Cena ainda não existe em {rel}; escreva-a antes de registrar.', file=sys.stderr)
            return 2
        digest = hashlib.sha256(arquivo.read_bytes()).hexdigest()
        _, r = api.chamar('POST', f'/api/v1/production-packages/{a.pacote}/scene', {'path': rel, 'sha256': digest})
        print(f"Cena registrada ({digest[:12]}…); pacote {r['sceneStatus']}.")
        return 0
    except (RuntimeError, ErroApi) as e:
        print(e, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
