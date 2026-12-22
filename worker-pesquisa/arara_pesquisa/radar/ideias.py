"""Ideia de vídeo de cada produto do Radar, gerada por um modelo que olha a foto (marco 116).

Roda no fim da coleta: pede à API os melhores produtos ainda sem ideia, baixa a foto, pede ao Claude (CLI, com a ferramenta de leitura
só para a pasta temporária da foto) um "uso" e uma "ideia" específicos do produto e grava de volta. Falha em um produto não para os outros.
O piloto e o comando VIDEO usam essa ideia no lugar da frase genérica. RADAR_IDEIAS=false desliga; RADAR_IDEIAS_MAX limita por rodada.
"""
import ipaddress
import json
import os
import re
import shlex
import socket
import subprocess
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

MAX_FOTO = 3_000_000
EXT = {'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp', 'image/gif': '.gif'}
PROIBIDO = re.compile(r'(?iu)r\$|\breais\b|\bcura\b|\bcurar\b|\bgarant|\b100\s*%')

PROMPT = """Você cria ideias de vídeo curto vertical (30 segundos, tom leve e bem-humorado) para vender produtos de afiliado.
Olhe a foto do produto em {foto} e leia o nome: "{nome}".

Responda SOMENTE com um JSON, sem texto antes ou depois:
{{"uso": "...", "ideia": "..."}}

- "uso": uma frase dizendo para que o produto serve e qual problema real ele resolve, usando só o que a foto e o nome sustentam. Não invente medidas, materiais, marcas nem funções.
- "ideia": uma ou duas frases com a ideia do vídeo. Escolha o melhor ângulo para ESTE produto: uma situação concreta e específica do dia a dia em que ele resolve um empecilho ou ajuda em algo, ou outro formato criativo (antes e depois, "você não sabia que dava para...", comparação, desafio). Nada de frase genérica que serviria para qualquer produto.
- Proibido: promessa de resultado, saúde ou cura, preço, número de desconto, comparação com marca concorrente.
- Português do Brasil, até 220 caracteres em cada campo."""


def foto_valida(url):
    p = urllib.parse.urlparse(url)
    if p.scheme != 'https' or not p.hostname: return False
    try:
        for info in socket.getaddrinfo(p.hostname, 443, proto=socket.IPPROTO_TCP):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast: return False
    except (OSError, ValueError):
        return False
    return True


def baixar_foto(url, pasta, abrir=urllib.request.urlopen):
    """Baixa a foto (https, até 3 MB, content-type de imagem). Devolve o caminho ou None."""
    if not foto_valida(url): return None
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Arara Radar)'})
    try:
        with abrir(req, timeout=20) as r:
            tipo = (r.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            if tipo not in EXT: return None
            dados = r.read(MAX_FOTO + 1)
    except (OSError, ValueError):
        return None
    if not dados or len(dados) > MAX_FOTO: return None
    arq = Path(pasta) / ('produto' + EXT[tipo])
    arq.write_bytes(dados)
    return arq


def ler_resposta(texto):
    """Extrai {uso, ideia} válidos do texto do modelo, ou None."""
    ini, fim = (texto or '').find('{'), (texto or '').rfind('}')
    if not 0 <= ini < fim: return None
    try: d = json.loads(texto[ini:fim + 1])
    except ValueError: return None
    uso, ideia = d.get('uso'), d.get('ideia')
    if not isinstance(uso, str) or not isinstance(ideia, str): return None
    uso, ideia = ' '.join(uso.split()), ' '.join(ideia.split())
    if not (10 <= len(uso) <= 400 and 10 <= len(ideia) <= 400): return None
    if PROIBIDO.search(uso) or PROIBIDO.search(ideia): return None
    return {'uso': uso, 'ideia': ideia}


def gerar(produto, foto, executar=subprocess.run, cmd=None, modelo=None, tempo=240):
    """Pede ao Claude CLI a ideia olhando a foto. None se falhar ou vier fora das regras."""
    cmd = list(cmd or shlex.split(os.environ.get('ARARA_CLAUDE_CMD', 'claude')))
    nome = ' '.join(str(produto['nome']).split())[:150].replace('"', "'")
    cmd += ['-p', PROMPT.format(foto=foto, nome=nome), '--output-format', 'json', '--max-turns', '4', '--no-session-persistence',
            '--strict-mcp-config', '--permission-mode', 'dontAsk', '--allowedTools', 'Read', '--add-dir', str(Path(foto).parent)]
    modelo = modelo or os.environ.get('RADAR_IDEIAS_MODELO', 'sonnet')
    if modelo: cmd += ['--model', modelo]
    try:
        r = executar(cmd, capture_output=True, text=True, timeout=tempo, cwd=tempfile.gettempdir())
        saida = json.loads(r.stdout or '{}')
        if r.returncode != 0 or saida.get('is_error'): return None
        return ler_resposta(saida.get('result') or '')
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def rodar(api, limite=None, gerar_ideia=gerar, baixar=baixar_foto):
    """Gera a ideia dos produtos pendentes. Devolve (gravadas, tentadas)."""
    if os.environ.get('RADAR_IDEIAS', 'true').lower() == 'false':
        print('ideias: desligado (RADAR_IDEIAS=false)'); return 0, 0
    limite = limite or int(os.environ.get('RADAR_IDEIAS_MAX', '8'))
    pendentes = api.ideias_pendentes(limite)
    ok = 0
    for p in pendentes:
        with tempfile.TemporaryDirectory(prefix='radar-ideia-') as pasta:
            foto = baixar(p['imagemUrl'], pasta)
            if foto is None:
                print(f"ideias: sem foto utilizável para {p['id']}"); continue
            ideia = gerar_ideia(p, foto)
            if ideia is None:
                print(f"ideias: sem ideia válida para {p['id']}"); continue
            api.gravar_ideia(p['id'], ideia['uso'], ideia['ideia']); ok += 1
    print(f'ideias: {ok} de {len(pendentes)} gravadas')
    return ok, len(pendentes)
