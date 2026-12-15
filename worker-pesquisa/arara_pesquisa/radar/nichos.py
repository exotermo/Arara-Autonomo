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
    'informatica': ('Informática e periféricos', ['notebook', 'monitor', 'ssd', 'pen drive', 'memoria ram', 'roteador', 'gabinete', 'cooler', 'impressora']),
    'brinquedos': ('Brinquedos e jogos', ['brinquedo', 'quebra cabeca', 'boneca', 'lego', 'jogo de tabuleiro', 'massinha', 'bloco de montar', 'pelucia']),
    'eletrodomesticos': ('Eletrodomésticos', ['ventilador', 'micro-ondas', 'geladeira', 'ferro de passar', 'purificador', 'fritadeira', 'batedeira', 'sanduicheira', 'umidificador']),
    'games': ('Games e acessórios', ['controle', 'joystick', 'console', 'headset gamer', 'playstation', 'xbox', 'nintendo', 'gamer']),
    'instrumentos-musicais': ('Instrumentos musicais', ['violao', 'guitarra', 'ukulele', 'teclado musical', 'afinador', 'palheta', 'cavaquinho']),
    'moveis': ('Móveis práticos', ['movel', 'estante', 'sapateira', 'comoda', 'rack', 'escrivaninha', 'banqueta', 'armario']),
    'moda-acessorios': ('Moda e acessórios', ['bolsa', 'relogio', 'carteira', 'oculos', 'cinto', 'bone', 'meia', 'camiseta']),
    'lavanderia': ('Lavanderia e passadoria', ['lavanderia', 'tabua de passar', 'varal', 'cesto', 'tira pelos', 'sacola de lavar', 'amaciante']),
    'churrasco-bebidas': ('Churrasco e bebidas', ['churrasco', 'espeto', 'grelha', 'abridor', 'saca rolhas', 'coqueteleira', 'cooler termico', 'taca']),
    'cafe-cha': ('Café e chá', ['cafe', 'coador', 'prensa francesa', 'moedor', 'chaleira', 'infusor', 'capsula']),
    'camping-aventura': ('Camping e aventura', ['camping', 'barraca', 'saco de dormir', 'lanterna de cabeca', 'pesca', 'canivete', 'cantil']),
    'ciclismo-mobilidade': ('Ciclismo e mobilidade', ['bicicleta', 'ciclismo', 'capacete de bike', 'patinete', 'suporte de bike', 'bomba de ar']),
    'fotografia-video': ('Fotografia e vídeo', ['tripe', 'camera', 'ring light', 'gimbal', 'microfone', 'lapela', 'cartao de memoria', 'action cam']),
    'papelaria-estudos': ('Papelaria e estudos', ['caderno', 'caneta', 'agenda', 'marca texto', 'estojo', 'planner', 'lapis', 'mochila escolar']),
    'festa-presentes': ('Festa e presentes', ['festa', 'balao', 'presente', 'decoracao de festa', 'aniversario', 'caixa de presente']),
    'seguranca-casa': ('Segurança e casa inteligente', ['camera de seguranca', 'fechadura', 'sensor', 'alarme', 'tomada inteligente', 'lampada inteligente', 'wifi']),
    'energia-solar-iluminacao': ('Iluminação solar e emergência', ['solar', 'luminaria solar', 'lanterna recarregavel', 'luz de emergencia', 'refletor']),
    'audio-som': ('Áudio e som', ['caixa de som', 'bluetooth', 'soundbar', 'fone de ouvido', 'headphone', 'microfone sem fio']),
    'cama-mesa-banho': ('Cama, mesa e banho', ['lencol', 'edredom', 'travesseiro', 'cobertor', 'toalha de mesa', 'jogo de cama', 'protetor de colchao']),
    'ferramentas-eletricas': ('Ferramentas elétricas e medição', ['furadeira', 'serra', 'parafusadeira', 'multimetro', 'nivel laser', 'esmerilhadeira', 'soprador']),
    'pets-cuidados': ('Pets: higiene e conforto', ['caminha pet', 'tapete higienico', 'escova pet', 'shampoo pet', 'arranhador', 'bebedouro pet']),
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
