"""Coleta agendada do Radar (marco 112). A agenda vive na plataforma (painel → Radar → Agenda da busca); este laço só
pergunta à API se é a vez (`POST /api/v1/radar/agenda/vez`), roda as fontes ligadas e informa o fim.

- O Lumi sobe só durante a coleta (scripts/iniciar-lumi.sh) e desce no fim, liberando a CPU para os renders.
- Cada fonte roda num processo próprio: uma que falha não para as outras. Fonte sem credencial no ambiente é pulada.
- Títulos já classificados pelo Lumi ficam em cache; cada fonte classifica no máximo ARARA_LUMI_ORCAMENTO títulos novos.

Ambiente: ARARA_API_URL, ARARA_API_TOKEN (serviço) e o .env do repositório (SHOPEE_FEED_URLS, SHOPEE_APP_ID, ML_CLIENT_ID,
YOUTUBE_API_KEY, LUMI_API_TOKEN). Nenhum segredo é impresso.
  python -m arara_pesquisa.radar.agendado [--uma-vez] [--intervalo 300]
"""
import argparse
import json
import os
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
CACHE = Path.home() / '.local/share/arara/radar/lumi_cache.json'
LUMI_URL = 'http://127.0.0.1:8088'
RODIZIO = CACHE.with_name('amazon_rodizio.json')
# Fontes rápidas primeiro, a Amazon (a mais lenta) por último; "sugerir" tem tempo reservado e roda sempre.
ORDEM = ('shopee_feed', 'shopee_api', 'mercado_livre_api', 'google_trends', 'youtube', 'amazon_br')
RESERVA_SUGERIR_S = 300
AJUSTES = {
    # o feed grava só depois de classificar: o Lumi tem no máximo 20 min nele
    'shopee_feed': {'ARARA_LUMI_LIMITE_S': '1200'},
    # a Amazon não começa departamento novo depois de 75 min; o resto fica para a próxima coleta (rodízio)
    'amazon_br': {'ARARA_LUMI_LIMITE_S': '2400', 'ARARA_AMAZON_LIMITE_S': '4500', 'ARARA_AMAZON_RODIZIO': str(RODIZIO)},
}


def comandos(fontes, amb, lumi, shopee_plataforma=False):
    """[(rotulo, argv)] na ordem da coleta; fontes sem credencial no ambiente viram ('rotulo', None) = pulada."""
    L = ['--lumi'] if lumi else []
    mapa = {
        'amazon_br': ['rodar', '--fonte', 'amazon_br', '--profundo', *L],
        'shopee_feed': ['rodar', '--fonte', 'shopee_br', '--feed', *L] if amb.get('SHOPEE_FEED_URLS') else None,
        'shopee_api': ['rodar', '--fonte', 'shopee_br', '--api', *L] if (amb.get('SHOPEE_APP_ID') and amb.get('SHOPEE_APP_SECRET')) or shopee_plataforma else None,
        'mercado_livre_api': ['rodar', '--fonte', 'mercado_livre_br', '--api', *L] if amb.get('ML_CLIENT_ID') and amb.get('ML_CLIENT_SECRET') else None,
        'google_trends': ['rodar', '--fonte', 'google_trends'],
        'youtube': ['rodar', '--fonte', 'youtube'] if amb.get('YOUTUBE_API_KEY') else None,
    }
    saida = [('semear', ['semear'])]
    saida += [(f, mapa[f]) for f in ORDEM if f in fontes]
    saida.append(('ideias', ['ideias']))
    saida.append(('sugerir', ['sugerir']))
    return saida


class Api:
    def __init__(self, base, token):
        if len(token) < 32: raise SystemExit('ARARA_API_TOKEN ausente ou curto')
        self.base, self.token = base.rstrip('/'), token

    def get(self, caminho):
        req = urllib.request.Request(self.base + caminho, headers={'Authorization': 'Bearer ' + self.token})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b'{}')

    def post(self, caminho, corpo):
        req = urllib.request.Request(self.base + caminho, data=json.dumps(corpo).encode(), method='POST',
                                     headers={'Authorization': 'Bearer ' + self.token, 'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b'{}')


def garantir_token_lumi(env_arq=RAIZ / '.env'):
    """LUMI_API_TOKEN é local (só protege o servidor do Lumi em 127.0.0.1): se faltar, gera um e grava no .env, sem imprimir."""
    if len(os.environ.get('LUMI_API_TOKEN', '')) >= 32: return os.environ['LUMI_API_TOKEN']
    tok = secrets.token_urlsafe(32)
    try:
        linhas = env_arq.read_text(encoding='utf-8').splitlines() if env_arq.exists() else []
        linhas = [l for l in linhas if not l.startswith('LUMI_API_TOKEN=')] + [f'LUMI_API_TOKEN={tok}']
        env_arq.write_text('\n'.join(linhas) + '\n', encoding='utf-8')
    except OSError:
        pass
    os.environ['LUMI_API_TOKEN'] = tok
    return tok


def subir_lumi(espera=180):
    """Sobe o llama-server do Lumi e espera ficar pronto. Devolve o processo, ou None se não subiu (a coleta segue sem Lumi)."""
    garantir_token_lumi()
    try:
        p = subprocess.Popen([str(RAIZ / 'scripts/iniciar-lumi.sh')], cwd=RAIZ, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return None
    fim = time.time() + espera
    while time.time() < fim:
        if p.poll() is not None: return None
        try:
            with urllib.request.urlopen(LUMI_URL + '/health', timeout=3) as r:
                if r.status == 200: return p
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(2)
    descer_lumi(p)
    return None


def descer_lumi(p):
    if p is None or p.poll() is not None: return
    try: os.killpg(p.pid, signal.SIGTERM)
    except ProcessLookupError: return
    try: p.wait(timeout=20)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL); p.wait()


def executar(ordem, python, rodar=subprocess.run, limite_s=2 * 3600, extra=None, avisar=None):
    """Roda cada passo; devolve {rotulo: {status, s}}. Respeita o tempo total (o lease da API é de 3 h)."""
    resumo, t0 = {}, time.time()
    def aviso(etapa, i):
        if avisar is None: return
        try: avisar({'etapa': etapa, 'indice': i, 'total': len(ordem), 'passos': dict(resumo)})
        except Exception: pass   # progresso é só informativo: nunca derruba a coleta
    for i, (rotulo, argv) in enumerate(ordem, 1):
        aviso(rotulo, i)
        if argv is None:
            resumo[rotulo] = {'status': 'PULADA', 'motivo': 'sem credencial no .env'}; continue
        resta = limite_s - (time.time() - t0)
        if rotulo == 'sugerir': resta = max(resta, RESERVA_SUGERIR_S)
        else: resta -= RESERVA_SUGERIR_S
        if resta < 60:
            resumo[rotulo] = {'status': 'SEM_TEMPO'}; continue
        ini = time.time()
        try:
            r = rodar([python, '-m', 'arara_pesquisa.radar', *argv], cwd=RAIZ, timeout=resta,
                      env={'ARARA_LUMI_CACHE': str(CACHE), 'ARARA_LUMI_ORCAMENTO': '800', **os.environ, **AJUSTES.get(rotulo, {}), **(extra or {}),
                           'PYTHONPATH': str(RAIZ / 'worker-pesquisa')})
            resumo[rotulo] = {'status': 'OK' if r.returncode == 0 else 'ERRO', 's': round(time.time() - ini)}
        except subprocess.TimeoutExpired:
            resumo[rotulo] = {'status': 'TEMPO', 's': round(time.time() - ini)}
        print(f'radar agendado: {rotulo} {resumo[rotulo]["status"]}', flush=True)
    aviso(None, len(ordem))
    return resumo


def status_geral(resumo):
    fontes = {k: v for k, v in resumo.items() if k not in ('semear', 'sugerir', 'lumi', 'ideias') and v['status'] != 'PULADA'}
    if not fontes: return 'FALHOU'
    ok = sum(v['status'] == 'OK' for v in fontes.values())
    return 'OK' if ok == len(fontes) else 'FALHOU' if ok == 0 else 'PARCIAL'


def shopee_na_plataforma(api):
    """A credencial da Shopee cadastrada em Integrações → Afiliados vale para a coleta (só a presença; o segredo fica na API)."""
    try:
        return bool(api.get('/api/v1/radar/credenciais/shopee?presenca=true').get('existe'))
    except (urllib.error.URLError, OSError, ValueError):
        return False


def rodada(api, python, dono, subir=subir_lumi, descer=descer_lumi, rodar=subprocess.run):
    v = api.post('/api/v1/radar/agenda/vez', {'dono': dono})
    if not v.get('rodar'): return None
    lumi = subir() if v.get('lumi') else None
    try:
        avisar = lambda pr: api.post('/api/v1/radar/agenda/progresso', {'dono': dono, 'progresso': {**pr, 'lumi': lumi is not None}})
        resumo = executar(comandos(v.get('fontes', []), os.environ, lumi is not None, shopee_na_plataforma(api)), python, rodar=rodar, avisar=avisar)
    finally:
        descer(lumi)
    resumo['lumi'] = {'status': 'OK' if lumi is not None else ('DESLIGADO' if not v.get('lumi') else 'NAO_SUBIU')}
    st = status_geral(resumo)
    api.post('/api/v1/radar/agenda/fim', {'status': st, 'dono': dono, 'resumo': resumo})
    print('radar agendado: fim', st, flush=True)
    return st


def fila_urgente(cliente, parar, intervalo=20, rodar_ideias=None):
    """Ideias pedidas na hora (VIDEO n sem ideia pronta) e dos produtos sugeridos nas últimas 48 h: roda em paralelo à
    coleta, que pode durar horas. Falha nunca derruba o laço."""
    if rodar_ideias is None:
        from . import ideias
        rodar_ideias = ideias.rodar
    while not parar.is_set():
        try:
            rodar_ideias(cliente, limite=3, urgentes=True)
        except Exception as e:
            print('ideias urgentes:', type(e).__name__, flush=True)
        parar.wait(intervalo)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--api', default=os.environ.get('ARARA_API_URL', 'http://127.0.0.1:8085'))
    ap.add_argument('--intervalo', type=int, default=300)
    ap.add_argument('--uma-vez', action='store_true')
    ap.add_argument('--python', default=str(RAIZ / 'worker-pesquisa/.venv/bin/python'))
    a = ap.parse_args()
    api = Api(a.api, os.environ.get('ARARA_API_TOKEN', ''))
    dono = f'{socket.gethostname()}:{os.getpid()}'
    if not a.uma_vez:
        from .cliente import ApiRadar
        try:
            threading.Thread(target=fila_urgente, args=(ApiRadar(token=os.environ.get('ARARA_API_TOKEN', ''), base=a.api), threading.Event()), daemon=True).start()
        except Exception as e:
            print('ideias urgentes desligadas:', type(e).__name__, flush=True)
    while True:
        try:
            rodada(api, a.python, dono)
        except (urllib.error.URLError, OSError, ValueError) as e:
            print('radar agendado: API indisponível:', type(e).__name__, flush=True)
        if a.uma_vez: return 0
        time.sleep(a.intervalo)


if __name__ == '__main__':
    sys.exit(main())
