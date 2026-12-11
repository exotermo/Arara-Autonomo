"""Identificação lexical de produtos citados; não confirma venda ou oferta."""
from .filtro_compras import normalizar

PRODUTOS={
    'gancho adesivo':('gancho adesivo','ganchos adesivos','gancho autoadesivo','ganchos autoadesivos'),
    'organizador':('organizador','organizadores','caixa organizadora','caixas organizadoras'),
    'suporte':('suporte de cozinha','suporte para cozinha','suporte de parede','suporte para parede'),
    'air fryer':('air fryer','airfryer','fritadeira eletrica'),
    'panela':('panela','panelas','jogo de panelas'),
    'frigideira':('frigideira','frigideiras'),
    'liquidificador':('liquidificador','liquidificadores'),
    'cafeteira':('cafeteira','cafeteiras'),
    'garrafa':('garrafa','garrafas'),
    'pote':('pote','potes'),
    'aspirador':('aspirador','aspiradores'),
    'rodo':('rodo','rodos'),
    'pano de limpeza':('pano de limpeza','panos de limpeza'),
    'furadeira':('furadeira','furadeiras'),
    'parafusadeira':('parafusadeira','parafusadeiras'),
    'fone de ouvido':('fone de ouvido','fones de ouvido','fone bluetooth'),
    'celular':('celular','celulares','smartphone','smartphones'),
}

def produtos_mencionados(title):
    text=' '+normalizar(title)+' '
    result=[]
    for product,aliases in PRODUTOS.items():
        matches=[a for a in aliases if ' '+normalizar(a)+' ' in text]
        # "passa o rodo" é uma expressão idiomática, não um produto identificado.
        if product=='rodo' and ' passa o rodo ' in text:
            matches=[]
        if matches: result.append({'produto':product,'termos':matches})
    return result


def oportunidades(items):
    """Agrupa menções por produto e vídeo, sem somar views ou inferir vendas."""
    groups={}
    for item in items:
        for hit in item.get('produtos_mencionados',[]):
            name=hit['produto']; entry=groups.setdefault(name,{'produto':name,'referencias':{},'janelas_dias':set()})
            key=item.get('video_id') or item.get('url') or item.get('source_url')
            if not key: continue
            entry['referencias'].setdefault(key,{'titulo':item.get('title',''),'url':item.get('url') or item.get('source_url'),
                 'fonte':item.get('source'),'visualizacoes_totais':item.get('views_total')})
            if item.get('window_days') in (7,30): entry['janelas_dias'].add(item['window_days'])
    return [{'produto':name,'referencias':list(value['referencias'].values()),'quantidade_referencias':len(value['referencias']),
             'janelas_dias':sorted(value['janelas_dias']),'status':'MENCAO_PARA_REVISAO',
             'limites':'Menção no título não comprova venda, disponibilidade, comissão ou recomendação.'}
            for name,value in sorted(groups.items())]
