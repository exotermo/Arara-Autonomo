"""De produto bruto de marketplace a registro do Radar: risco, nicho, score e gravação (com o sinal de origem)."""
from . import comissao as comissoes
from . import score as pontuacao
from .nichos import NICHOS, classificar_nicho, riscos

FONTE_AMAZON = 'amazon_br'


# Desempenho real por nicho (GET /api/v1/radar/desempenho), carregado uma vez por execução em __main__; vazio = neutro.
DESEMPENHO = {}


def montar_produto(bruto, nicho_padrao, marketplace='AMAZON', fonte=FONTE_AMAZON, nota_video=None, saturacao=0.0, lumi=None):
    """Devolve (corpo_para_API, sinal). O nicho do título vence o do departamento quando bate com outro nicho."""
    r = riscos(bruto['nome'])
    # Nicho: palavra-chave no título > nicho do Lumi > departamento. Medido em 15/12/2026 (60 títulos): as regras acertam mais
    # o nicho que o Lumi 4B sozinho; o Lumi entra onde a regra não decide e dá a nota de vídeo. A regra de risco segue valendo.
    nicho = classificar_nicho(bruto['nome']) or (lumi or {}).get('nicho') or nicho_padrao
    if lumi: nota_video = lumi.get('nota_video')
    sinais = bruto.get('sinais') or [{'fonte': fonte, 'posicao': bruto.get('posicao')}]   # uma entrada por lista em que o produto aparece
    sinal = sinais[0]
    pct, origem = comissoes.resolver(bruto, marketplace, fonte)
    pts, detalhe = pontuacao.pontuar(
        {'preco': bruto.get('preco'), 'avaliacao': bruto.get('avaliacao'), 'vendas': bruto.get('vendas') or bruto.get('avaliacoes_qtd') or bruto.get('curtidas'), 'comissao_pct': pct, 'comissao_origem': origem},
        sinais=sinais, nota_video=nota_video, riscos=r, saturacao=saturacao, desempenho=DESEMPENHO.get(nicho))
    if lumi: detalhe['produto_generico'] = lumi.get('produto')
    detalhe.update({'avaliacoes_qtd': bruto.get('avaliacoes_qtd'), 'vendas': bruto.get('vendas'), 'curtidas': bruto.get('curtidas'), 'comissao_pct': pct, 'posicao_lista': bruto.get('posicao'), 'fonte': fonte,
                    'listas': [x['fonte'] for x in sinais], 'subcategoria': bruto.get('subcategoria'), 'departamento': bruto.get('departamento'),
                    'nota': ('comissão estimada pela tabela pública da Amazon (Comissão Padrão Fixa por categoria); avaliações são proxy de popularidade, não vendas' if origem == 'TABELA'
                             else 'vendas e comissão informadas pela API oficial de afiliados' if bruto.get('comissao_pct') is not None else 'curtidas do feed da Shopee são proxy de popularidade, não vendas' if bruto.get('curtidas') is not None else 'avaliações do marketplace são proxy de popularidade, não vendas')})
    corpo = {'nicho': nicho if nicho in NICHOS else None, 'nome': bruto['nome'], 'marketplace': marketplace, 'url': bruto['url'],
             'preco': bruto.get('preco'), 'avaliacao': bruto.get('avaliacao'), 'vendas': bruto.get('vendas'), 'comissaoPct': pct, 'comissaoOrigem': origem, 'imagemUrl': bruto.get('imagem'),
             'score': pts, 'scoreDetalhe': detalhe}
    corpo = {k: v for k, v in corpo.items() if v is not None}
    sinal_api = {'termo': nicho_padrao, 'titulo': bruto['nome'][:400], 'url': bruto['url'],
                 'metricas': {'posicao': bruto.get('posicao'), 'preco': bruto.get('preco'), 'avaliacoes_qtd': bruto.get('avaliacoes_qtd')}}
    return corpo, sinal_api
