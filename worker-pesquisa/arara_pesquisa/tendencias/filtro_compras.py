"""Filtro lexical conservador para hipóteses de conteúdo ligado a compras."""
import re
import unicodedata

CATEGORIAS={
    'casa_organizacao':['organizacao','organizador','organizadores','prateleira','armario','cabide','armazenamento','decoracao','varal','lixeira'],
    'cozinha':['cozinha','panela','panelas','frigideira','air fryer','fritadeira','liquidificador','cafeteira','garrafa','garrafas','copo','copos','pote','potes','utensilio','utensilios'],
    'limpeza':['limpeza','aspirador','vassoura','rodo','detergente','lava loucas','lava roupas','maquina de lavar','pano de limpeza'],
    'eletronicos':['celular','celulares','smartphone','fone de ouvido','fone bluetooth','notebook','teclado','carregador','power bank','caixa de som','tablet'],
    'ferramentas':['ferramenta','ferramentas','furadeira','parafusadeira','trena','lanterna','kit ferramentas'],
    'cuidados_pessoais':['cuidados pessoais','escova de dentes','escova eletrica','secador de cabelo','barbeador','protetor solar'],
    'pets':['racao','brinquedo para cachorro','brinquedo para gato','comedouro pet','acessorios para pets'],
    'compras':['achadinhos','oferta de produto','promocao de produto','produto barato','produtos uteis'],
}

def normalizar(text):
    text=unicodedata.normalize('NFKD',str(text or '').lower())
    return re.sub(r'[^a-z0-9]+',' ',''.join(c for c in text if not unicodedata.combining(c))).strip()

def categorizar(title,categories=None):
    text=' '+normalizar(title)+' '
    result=[]
    for category, terms in (categories if categories is not None else CATEGORIAS).items():
        matches=[term for term in terms if ' '+normalizar(term)+' ' in text and normalizar(term)]
        if matches: result.append({'categoria':category,'termos':matches})
    return result

def filter_items(items,categories=None):
    accepted=[]; rejected=[]
    for item in items:
        matched=categorizar(item.get('title',''),categories)
        if matched:
            accepted.append({**item,'possivel_relacao_compras':matched})
        else:
            rejected.append(item)
    return accepted,rejected
