"""Sugestão de nichos específicos: agrupa os produtos já coletados por tipo de produto dentro de cada nicho e pontua o grupo.

Um grupo vira nicho SUGERIDO (desligado) quando tem pelo menos 2 produtos. Os motivos mostram os números usados; é hipótese
de potencial, não previsão de venda. O nome do tipo vem do Lumi (`produto_generico`, só do título) ou da primeira
palavra significativa do nome (ex.: comedouro, organizador).
"""
import re
import statistics
from collections import defaultdict

from ..tendencias.filtro_compras import normalizar
from .nichos import NICHOS

IGNORAR = {'kit', 'conjunto', 'jogo', 'para', 'com', 'sem', 'de', 'do', 'da', 'em', 'uma', 'um', 'pecas', 'unidades', 'original', 'premium', 'profissional'}


def tipo_do_produto(p):
    detalhe = p.get('scoreDetalhe') or {}
    nome = detalhe.get('produto_generico') or p['nome']
    palavras = [t for t in normalizar(nome).split() if t not in IGNORAR and len(t) > 2 and not t.isdigit()]
    return palavras[0] if palavras else None


def sugerir(produtos, minimo=2, limite=10):
    grupos = defaultdict(list)
    for p in produtos:
        tipo = tipo_do_produto(p)
        if tipo and p.get('nicho') in NICHOS and (p.get('score') or 0) > 0:
            grupos[(p['nicho'], tipo)].append(p)
    sugestoes = []
    for (nicho, tipo), itens in grupos.items():
        if len(itens) < minimo: continue
        melhores = sorted((i['score'] for i in itens), reverse=True)[:3]
        pontos = round(0.6 * statistics.mean(melhores) + 0.4 * min(100, len(itens) * 20), 1)
        precos = [i['preco'] for i in itens if i.get('preco')]
        notas = [i['avaliacao'] for i in itens if i.get('avaliacao')]
        motivos = [f'{len(itens)} produtos desse tipo entre os mais vendidos']
        if precos: motivos.append(f'preço mediano R$ {statistics.median(precos):.2f}'.replace('.', ','))
        if notas: motivos.append(f'avaliação média {statistics.mean(notas):.1f}'.replace('.', ','))
        slug = re.sub(r'[^a-z0-9]+', '-', f'{nicho}-{tipo}').strip('-')[:60]
        sugestoes.append({'slug': slug, 'nome': f'{NICHOS[nicho][0]}: {tipo}'[:80], 'score': pontos, 'motivos': motivos})
    return sorted(sugestoes, key=lambda s: -s['score'])[:limite]
