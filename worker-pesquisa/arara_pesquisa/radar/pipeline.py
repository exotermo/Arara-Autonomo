"""De produto bruto de marketplace a registro do Radar: risco, nicho, score e gravação (com o sinal de origem)."""
from . import score as pontuacao
from .nichos import NICHOS, classificar_nicho, riscos

FONTE_AMAZON = 'amazon_br'


def montar_produto(bruto, nicho_padrao, marketplace='AMAZON', fonte=FONTE_AMAZON, nota_video=None, saturacao=0.0):
    """Devolve (corpo_para_API, sinal). O nicho do título vence o do departamento quando bate com outro nicho."""
    r = riscos(bruto['nome'])
    nicho = classificar_nicho(bruto['nome']) or nicho_padrao
    sinal = {'fonte': fonte, 'posicao': bruto.get('posicao')}
    pts, detalhe = pontuacao.pontuar(
        {'preco': bruto.get('preco'), 'avaliacao': bruto.get('avaliacao'), 'vendas': bruto.get('avaliacoes_qtd'), 'comissao_pct': None},
        sinais=[sinal], nota_video=nota_video, riscos=r, saturacao=saturacao)
    detalhe.update({'avaliacoes_qtd': bruto.get('avaliacoes_qtd'), 'posicao_lista': bruto.get('posicao'), 'fonte': fonte,
                    'nota': 'avaliações do marketplace são proxy de popularidade, não vendas'})
    corpo = {'nicho': nicho if nicho in NICHOS else None, 'nome': bruto['nome'], 'marketplace': marketplace, 'url': bruto['url'],
             'preco': bruto.get('preco'), 'avaliacao': bruto.get('avaliacao'), 'imagemUrl': bruto.get('imagem'),
             'score': pts, 'scoreDetalhe': detalhe}
    corpo = {k: v for k, v in corpo.items() if v is not None}
    sinal_api = {'termo': nicho_padrao, 'titulo': bruto['nome'][:400], 'url': bruto['url'],
                 'metricas': {'posicao': bruto.get('posicao'), 'preco': bruto.get('preco'), 'avaliacoes_qtd': bruto.get('avaliacoes_qtd')}}
    return corpo, sinal_api
