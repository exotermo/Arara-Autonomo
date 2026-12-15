"""Mede o funil do Lumi nos ~60 títulos rotulados à mão (tests/fixtures/avaliacao_funil.json).

  LUMI_API_TOKEN=... PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.radar.avaliar_funil [--regras|--hibrido]

--regras mede só a classificação por palavras-chave (sem Lumi) para comparar. Métricas: acerto de nicho e nota de vídeo dentro da faixa.
"""
import json
import sys
from pathlib import Path

from . import funil
from .nichos import classificar_nicho

CASOS = Path(__file__).resolve().parents[2] / 'tests' / 'fixtures' / 'avaliacao_funil.json'


def avaliar(casos, classificar):
    saidas = classificar([c['titulo'] for c in casos])
    n = nicho_ok = nota_ok = validos = 0
    erros = []
    for c, s in zip(casos, saidas):
        n += 1
        if s is None:
            erros.append((c['titulo'], 'sem resposta válida')); continue
        validos += 1
        if s['nicho'] == c['nicho']: nicho_ok += 1
        else: erros.append((c['titulo'], f"nicho {s['nicho']} (esperado {c['nicho']})"))
        nota = s.get('nota_video')
        if nota is not None and c['nota_min'] <= nota <= c['nota_max']: nota_ok += 1
        elif nota is not None: erros.append((c['titulo'], f"nota {nota} (faixa {c['nota_min']}-{c['nota_max']})"))
    return {'total': n, 'respostas_validas': validos, 'nicho_ok': nicho_ok, 'nota_ok': nota_ok,
            'acerto_nicho': round(nicho_ok / n, 3), 'acerto_nota': round(nota_ok / n, 3), 'erros': erros}


def por_regras(titulos):
    return [{'produto': t, 'nicho': classificar_nicho(t), 'nota_video': None} for t in titulos]


def hibrido(titulos):
    """Como o pipeline usa: nicho por palavra-chave, senão o do Lumi; nota do Lumi."""
    return [None if s is None else {**s, 'nicho': classificar_nicho(t) or s['nicho']} for t, s in zip(titulos, funil.classificar(titulos))]


def main(argv):
    casos = json.loads(CASOS.read_text(encoding='utf-8'))
    r = avaliar(casos, por_regras if '--regras' in argv else hibrido if '--hibrido' in argv else funil.classificar)
    erros = r.pop('erros')
    print(json.dumps(r, ensure_ascii=False))
    for t, m in erros: print(' -', t, '→', m)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
