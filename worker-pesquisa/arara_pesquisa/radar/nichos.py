"""Nichos semente do Radar. Cada nicho tem termos para classificar títulos por regra (o Lumi refina depois)."""
from ..tendencias.filtro_compras import normalizar

NICHOS = {
    'organizacao-casa': ('Organização da casa', ['organizador', 'organizadores', 'gancho adesivo', 'prateleira', 'cabide', 'armazenamento', 'varal', 'lixeira', 'cabos', 'caixa organizadora']),
    'cozinha': ('Cozinha e utensílios', ['cozinha', 'panela', 'frigideira', 'air fryer', 'liquidificador', 'cafeteira', 'garrafa', 'pote', 'utensilio', 'faca', 'tabua']),
    'limpeza': ('Limpeza prática', ['limpeza', 'aspirador', 'vassoura', 'rodo', 'esponja', 'pano de limpeza', 'mop', 'removedor']),
    'pets': ('Pets', ['pet', 'cachorro', 'gato', 'comedouro', 'coleira', 'racao', 'brinquedo para cachorro', 'caixa de areia']),
    'carro': ('Carro e moto', ['carro', 'automotivo', 'volante', 'suporte veicular', 'aspirador automotivo', 'moto', 'capacete']),
    'ferramentas': ('Ferramentas e reparos', ['ferramenta', 'furadeira', 'parafusadeira', 'trena', 'lanterna', 'fita isolante', 'cola']),
    'tecnologia-acessorios': ('Acessórios de tecnologia', ['carregador', 'cabo usb', 'power bank', 'suporte de celular', 'fone', 'mouse', 'teclado', 'hub usb', 'webcam']),
    'escritorio-home-office': ('Escritório e home office', ['mesa', 'cadeira', 'suporte notebook', 'apoio', 'luminaria', 'organizador de mesa', 'mousepad']),
    'beleza-cuidados': ('Beleza e cuidados pessoais', ['maquiagem', 'secador', 'escova', 'barbeador', 'skincare', 'esponja de banho', 'chapinha']),
    'bebe-infantil': ('Bebê e infantil', ['bebe', 'mamadeira', 'fralda', 'infantil', 'brinquedo educativo', 'carrinho']),
    'fitness-bem-estar': ('Fitness e bem-estar', ['academia', 'treino', 'elastico', 'tapete de yoga', 'garrafa termica', 'halter', 'corda de pular']),
    'jardim-varanda': ('Jardim e varanda', ['jardim', 'planta', 'vaso', 'regador', 'horta', 'mangueira']),
    'viagem-mochila': ('Viagem e mochilas', ['mala', 'mochila', 'viagem', 'necessaire', 'organizador de mala', 'travesseiro de pescoco']),
    'decoracao-iluminacao': ('Decoração e iluminação', ['decoracao', 'luminaria', 'led', 'fita led', 'quadro', 'tapete', 'cortina']),
    'banheiro': ('Banheiro e lavanderia', ['banheiro', 'chuveiro', 'toalha', 'porta shampoo', 'cesto de roupa', 'lavanderia']),
}


def classificar_nicho(titulo):
    """Devolve o slug do nicho com mais termos no título, ou None. Regra simples e auditável."""
    texto = ' ' + normalizar(titulo) + ' '
    melhor, pontos = None, 0
    for slug, (_, termos) in NICHOS.items():
        n = sum(1 for t in termos if ' ' + normalizar(t) + ' ' in texto)
        if n > pontos: melhor, pontos = slug, n
    return melhor


# Categorias que o Radar não propõe: exigem cuidado legal, de saúde ou de marca, ou não combinam com humor 3D.
RISCO = {
    'saude': ['remedio', 'medicamento', 'emagrecedor', 'emagrecer', 'suplemento', 'cura', 'anvisa', 'tratamento', 'creatina', 'anabolizante'],
    'adulto': ['sexual', 'erotico', 'sex shop', 'vibrador', 'preservativo'],
    'armas': ['arma', 'municao', 'faca tatica', 'soco ingles', 'spray de pimenta'],
    'apostas': ['bet', 'aposta', 'cassino', 'tigrinho'],
    'financeiro': ['emprestimo', 'investimento', 'criptomoeda', 'renda extra'],
    'falsificado': ['replica', 'imitacao', 'paralelo', 'falsificado'],
    'tabaco': ['cigarro', 'vape', 'narguile', 'tabaco'],
}


def riscos(titulo):
    texto = ' ' + normalizar(titulo) + ' '
    return sorted(cat for cat, termos in RISCO.items() if any(' ' + normalizar(t) + ' ' in texto for t in termos))
