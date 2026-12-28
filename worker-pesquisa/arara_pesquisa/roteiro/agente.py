"""Agente de roteiro: reserva uma tarefa na API Arara, gera a proposta com o Lumi local e a devolve à API.

Uso (na raiz do repositório):
  PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.roteiro --uma-vez
  PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.roteiro --intervalo 60

Configuração por ambiente (nunca imprime tokens):
  ARARA_API_URL (padrão http://127.0.0.1:8085), ARARA_API_TOKEN (obrigatório, >= 32),
  LUMI_URL (padrão http://127.0.0.1:8088), LUMI_API_TOKEN (obrigatório, >= 32), LUMI_MODEL (padrão lumi-4b),
  ROTEIRO_WORKER_ID, ROTEIRO_LEASE_S (padrão 900), ROTEIRO_INTERVALO_S (padrão 60), LUMI_TIMEOUT_S (padrão 600),
  ROTEIRO_ESCRITOR e ROTEIRO_REVISOR (claude | lumi; padrão claude), ROTEIRO_ESCRITOR_MODELO e
  ROTEIRO_REVISOR_MODELO (padrão sonnet), ARARA_CLAUDE_CMD (padrão claude). O token do Lumi só é exigido se o
  escritor ou o revisor for o Lumi.

A API decide tudo o que é estado: qual tarefa, se a base ainda vale, se a proposta entra e quando tentar de novo.
O agente nunca aprova nada e não envia mensagens: o pedido SCRIPT segue pela fila do Pombo da API.
"""
import argparse
import shlex
import subprocess
import tempfile
import datetime
import json
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request

from ..tendencias.lumi import fetch_local
from . import proposta as P

CODIGOS_SAIDA = {'SEM_TAREFA': 0, 'ENVIADA': 0, 'SUBSTITUIDA': 0, 'FALHA_REGISTRADA': 2, 'LEASE_PERDIDO': 3}


class ErroApi(RuntimeError):
    def __init__(self, status, corpo=None):
        super().__init__(f'API respondeu HTTP {status}')
        self.status, self.corpo = status, corpo


class Api:
    def __init__(self, base, token, tentativas=4, espera=2.0):
        if len(token or '') < 32:
            raise RuntimeError('ARARA_API_TOKEN ausente ou menor que 32 caracteres')
        self.base, self._token, self.tentativas, self.espera = base.rstrip('/'), token, tentativas, espera

    def chamar(self, metodo, caminho, corpo=None, chave=None):
        """Repete só erro de rede e 5xx, sempre com a mesma Idempotency-Key."""
        cab = {'Authorization': 'Bearer ' + self._token, 'Content-Type': 'application/json'}
        if chave:
            cab['Idempotency-Key'] = chave
        dados = None if corpo is None else json.dumps(corpo, ensure_ascii=False).encode()
        for tentativa in range(self.tentativas):
            req = urllib.request.Request(self.base + caminho, data=dados, headers=cab, method=metodo)
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    bruto = r.read()
                    return r.status, (json.loads(bruto) if bruto else None)
            except urllib.error.HTTPError as e:
                bruto = e.read()
                try:
                    corpo_erro = json.loads(bruto) if bruto else None
                except ValueError:
                    corpo_erro = None
                if e.code < 500 or tentativa == self.tentativas - 1:
                    raise ErroApi(e.code, corpo_erro) from None
            except (urllib.error.URLError, TimeoutError, OSError):
                if tentativa == self.tentativas - 1:
                    raise ErroApi(0) from None
            time.sleep(self.espera * (2 ** tentativa))


class Batimento(threading.Thread):
    """Renova o lease enquanto o Lumi pensa; se a API recusar, marca o lease como perdido."""
    def __init__(self, api, tarefa, intervalo):
        super().__init__(daemon=True)
        self.api, self.tarefa, self.intervalo = api, tarefa, intervalo
        self.parar, self.perdido = threading.Event(), threading.Event()

    def run(self):
        while not self.parar.wait(self.intervalo):
            try:
                self.api.chamar('POST', f"/api/v1/script-tasks/{self.tarefa['taskId']}/heartbeat",
                                {'leaseId': self.tarefa['leaseId']})
            except ErroApi as e:
                if e.status == 409:
                    self.perdido.set()
                    return


NOTA_MINIMA = 4


def revisar(prop, contexto, buscar, modelo):
    """Revisor de coerência: uma chamada por fala + uma geral; a nota é calculada pelo código (P.ler_revisao).
    Falha do revisor não derruba a proposta."""
    def pedir(req):
        return json.loads(buscar(req)['choices'][0]['message']['content'])
    try:
        geral = pedir(P.pedido_revisao(prop, contexto, modelo))
        if not isinstance(geral, dict):
            return None
        if 'nota' in geral and 'falas' not in geral and 'produto_resolve_o_problema' not in geral:
            return P.ler_revisao(geral)                       # revisor antigo (nota direta)
        falas = []
        for i in range(len(prop['beats'])):
            r = pedir(P.pedido_revisao_fala(prop, contexto, i, modelo))
            if not isinstance(r, dict) or type(r.get('faz_sentido')) is not bool:
                return None
            falas.append({'i': i, 'faz_sentido': r['faz_sentido'], 'por_que': r.get('por_que', '')})
        return P.ler_revisao({**geral, 'falas': falas}, len(prop['beats']), bool(contexto.get('briefing')))
    except (RuntimeError, KeyError, IndexError, TypeError, ValueError):
        return None


def _json_da_resposta(texto):
    ini, fim = texto.find('{'), texto.rfind('}')
    return json.loads(texto[ini:fim + 1]) if 0 <= ini < fim else None


def revisar_claude(prop, contexto, executar=subprocess.run, cmd=None, modelo=None, tempo=180):
    """Revisor de coerência pelo Claude CLI (sem ferramentas, um turno, sem sessão). None se falhar."""
    cmd = list(cmd or shlex.split(os.environ.get('ARARA_CLAUDE_CMD', 'claude')))
    cmd += ['-p', P.texto_revisao_completa(prop, contexto), '--output-format', 'json', '--max-turns', '1',
            '--no-session-persistence', '--strict-mcp-config', '--permission-mode', 'dontAsk', '--tools', '']
    modelo = modelo or os.environ.get('ROTEIRO_REVISOR_MODELO', 'sonnet')
    if modelo:
        cmd += ['--model', modelo]
    try:
        r = executar(cmd, capture_output=True, text=True, timeout=tempo, cwd=tempfile.gettempdir())
        saida = json.loads(r.stdout or '{}')
        if r.returncode != 0 or saida.get('is_error'):
            return None
        bruto = _json_da_resposta(saida.get('result') or '')
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    rev = P.ler_revisao(bruto, len(prop['beats']), bool(contexto.get('briefing')))
    if rev is not None:
        rev['revisor'] = 'claude'
    return rev


def escrever_claude(pedido, executar=subprocess.run, cmd=None, modelo=None, tempo=300):
    """Roteirista pelo Claude CLI com as mesmas mensagens do pedido ao Lumi (sistema + dados + erro anterior).
    Devolve a resposta no formato do chat do Lumi, para gerar() tratar igual; RuntimeError se o Claude falhar."""
    sistema = next(m['content'] for m in pedido['messages'] if m['role'] == 'system')
    resto = '\n\n'.join(m['content'] for m in pedido['messages'] if m['role'] != 'system')
    cmd = list(cmd or shlex.split(os.environ.get('ARARA_CLAUDE_CMD', 'claude')))
    cmd += ['-p', resto, '--append-system-prompt', sistema, '--output-format', 'json', '--max-turns', '1',
            '--no-session-persistence', '--strict-mcp-config', '--permission-mode', 'dontAsk', '--tools', '']
    modelo = modelo or os.environ.get('ROTEIRO_ESCRITOR_MODELO', 'sonnet')
    if modelo:
        cmd += ['--model', modelo]
    try:
        r = executar(cmd, capture_output=True, text=True, timeout=tempo, cwd=tempfile.gettempdir())
        saida = json.loads(r.stdout or '{}')
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        raise RuntimeError(f'claude indisponível: {e}') from None
    if r.returncode != 0 or saida.get('is_error'):
        raise RuntimeError(f"claude falhou (código {r.returncode}): {(saida.get('result') or r.stderr or '')[:200]}")
    bruto = _json_da_resposta(saida.get('result') or '')
    return {'choices': [{'message': {'content': json.dumps(bruto if bruto is not None else 'sem JSON',
                                                           ensure_ascii=False)}}]}


def gerar(tarefa, recursos, buscar, modelo='lumi-4b', tentativas=3, revisor=None, escritor=None, saida=None):
    """Chama o Lumi até `tentativas` vezes; devolve (proposta, None) ou (None, (codigo, mensagem)).

    Cada proposta válida passa pelo revisor. Nota abaixo de NOTA_MINIMA volta ao roteirista com o motivo. Se
    nenhuma tentativa chegar a NOTA_MINIMA, nada vai para aprovação: erro ROTEIRO_INCOERENTE (decisão do operador,
    14/12/2026: roteiro sem sentido não deve chegar ao WhatsApp). escritor (opcional) troca o Lumi por outro
    roteirista com a mesma interface de buscar (ex.: escrever_claude).
    """
    erro, melhor = None, None
    for _ in range(tentativas):
        try:
            resposta = (escritor or buscar)(P.pedido(tarefa['context'], recursos, modelo, erro, semente=tarefa['taskId']))
        except RuntimeError as e:
            return None, ('LUMI_INDISPONIVEL', str(e)[:200])
        try:
            bruto = json.loads(resposta['choices'][0]['message']['content'])
            prop = P.validar(bruto, tarefa['context'], recursos)
        except (KeyError, IndexError, TypeError, ValueError) as e:
            erro = str(e)[:200] if isinstance(e, P.PropostaInvalida) else 'resposta não é JSON válido'
            if saida:
                saida(f'  recusada pela validação: {erro}')
            continue
        rev = revisor(prop, tarefa['context']) if revisor else revisar(prop, tarefa['context'], buscar, modelo)
        prop['revisao'] = rev
        if saida:
            saida(f"  revisão: {'sem resposta' if rev is None else str(rev['nota']) + '/5 — ' + rev['motivo']}")
        if rev is None:
            prop['ressalvas'].append('O revisor de coerência não respondeu; leia o roteiro com atenção.')
            return prop, None
        if rev['nota'] >= NOTA_MINIMA:
            return prop, None
        if melhor is None or rev['nota'] > melhor['revisao']['nota']:
            melhor = prop
        erro = f"o revisor deu nota {rev['nota']} de cinco: {rev['motivo']}"
    if melhor is not None:
        return None, ('ROTEIRO_INCOERENTE', f"nota {melhor['revisao']['nota']}/5 depois de {tentativas} tentativas: "
                                            f"{melhor['revisao']['motivo']}"[:480])
    return None, ('LUMI_RESPOSTA_INVALIDA', erro)


def processar_uma(api, recursos, buscar, worker_id, lease, modelo='lumi-4b', agora=None, saida=print, revisor=None,
                  escritor=None):
    try:
        status, tarefa = api.chamar('POST', '/api/v1/script-tasks/claim', {'workerId': worker_id, 'leaseSeconds': lease})
    except ErroApi as e:
        saida(f'Reserva falhou: HTTP {e.status}')
        return 'FALHA_REGISTRADA'
    if status == 204 or not tarefa:
        saida('Nenhuma tarefa de roteiro disponível.')
        return 'SEM_TAREFA'
    tid = tarefa['taskId']
    saida(f"Tarefa {tid} (projeto {tarefa['projectId']}, versão {tarefa['projectVersion']}, tentativa {tarefa['attempt']}).")
    bat = Batimento(api, tarefa, max(10, lease // 3))
    bat.start()
    try:
        if tarefa['context'].get('roteiroModelo'):      # marco 122: falas escritas pelo dono, sem Lumi
            try:
                prop, erro = P.de_modelo(tarefa['context']), None
            except P.PropostaInvalida as e:
                prop, erro = None, ('ROTEIRO_MODELO_INVALIDO', str(e)[:200])
        else:
            prop, erro = gerar(tarefa, recursos, buscar, modelo, revisor=revisor, escritor=escritor, saida=saida)
    finally:
        bat.parar.set()
    if bat.perdido.is_set():
        saida('Lease perdido durante a geração; nada foi enviado.')
        return 'LEASE_PERDIDO'
    if erro:
        # roteiro incoerente não melhora repetindo a mesma tarefa: falha definitiva, a API avisa o operador
        return _falha(api, tarefa, erro[0], erro[1], erro[0] != 'ROTEIRO_INCOERENTE', saida)
    momento = (agora or datetime.datetime.now(datetime.timezone.utc)).isoformat()
    pacote = P.montar_pacote(prop, tarefa, recursos, momento)
    chave = f"proposal-{tid}-{tarefa['leaseId']}"
    try:
        _, r = api.chamar('POST', f'/api/v1/script-tasks/{tid}/proposal',
                          {'leaseId': tarefa['leaseId'], 'package': pacote}, chave)
    except ErroApi as e:
        if e.status == 409 and (e.corpo or {}).get('status') == 'SUPERSEDED':
            saida('Produto, versão ou etapa mudou durante a geração; a proposta foi descartada.')
            return 'SUBSTITUIDA'
        if e.status == 400:
            return _falha(api, tarefa, 'PROPOSTA_RECUSADA_API', 'A API recusou a proposta', True, saida)
        if e.status == 409:
            saida('Lease perdido ou tarefa já concluída por outro worker; nada foi enviado.')
            return 'LEASE_PERDIDO'
        # Rede caiu: a API pode ter gravado. A próxima tentativa com a mesma chave devolve o mesmo pacote;
        # se o lease vencer antes, a tarefa volta para a fila e nada é duplicado (SUBMITTED não é reservada).
        saida('Envio da proposta sem resposta; a tarefa volta para a fila quando o lease vencer.')
        return 'FALHA_REGISTRADA'
    saida(f"Proposta enviada: pacote {r['packageId']} v{r['version']}, aprovação {r['approvalId']} "
          f"({'repetição' if r.get('replayed') else 'nova'}). Cena: {r['sceneStatus']}.")
    return 'ENVIADA'


def _falha(api, tarefa, codigo, mensagem, repetir, saida):
    try:
        _, r = api.chamar('POST', f"/api/v1/script-tasks/{tarefa['taskId']}/failure",
                          {'leaseId': tarefa['leaseId'], 'code': codigo, 'message': (mensagem or '')[:300],
                           'retryable': repetir})
        saida(f"Falha {codigo} registrada; tarefa {r['status']} (próxima tentativa a partir de {r['availableAt']}).")
    except ErroApi as e:
        saida(f'Falha {codigo}; registro na API não confirmado (HTTP {e.status}). O lease vencerá sozinho.')
    return 'FALHA_REGISTRADA'


def main(argv=None):
    ap = argparse.ArgumentParser(description='Agente de roteiro do Arara (Lumi local).')
    ap.add_argument('--uma-vez', action='store_true', help='processa no máximo uma tarefa e sai')
    ap.add_argument('--api', default=os.environ.get('ARARA_API_URL', 'http://127.0.0.1:8085'))
    ap.add_argument('--lease', type=int, default=int(os.environ.get('ROTEIRO_LEASE_S', '900')))
    ap.add_argument('--intervalo', type=int, default=int(os.environ.get('ROTEIRO_INTERVALO_S', '60')))
    ap.add_argument('--worker-id', default=os.environ.get('ROTEIRO_WORKER_ID', f'roteiro-{socket.gethostname()}-{os.getpid()}'))
    a = ap.parse_args(argv)
    try:
        api = Api(a.api, os.environ.get('ARARA_API_TOKEN', ''))
        usa_lumi = 'lumi' in (os.environ.get('ROTEIRO_ESCRITOR', 'claude'), os.environ.get('ROTEIRO_REVISOR', 'claude'))
        if usa_lumi and len(os.environ.get('LUMI_API_TOKEN', '')) < 32:
            raise RuntimeError('LUMI_API_TOKEN ausente ou menor que 32 caracteres')
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 64
    recursos = P.carregar_recursos()
    modelo = os.environ.get('LUMI_MODEL', 'lumi-4b')
    timeout = int(os.environ.get('LUMI_TIMEOUT_S', '600'))
    buscar = lambda pedido: fetch_local(pedido, timeout=timeout)  # noqa: E731
    # Revisor de coerência: Claude por padrão (o Lumi 4B aprova tudo quando revisa); ROTEIRO_REVISOR=lumi volta ao Lumi.
    revisor = revisar_claude if os.environ.get('ROTEIRO_REVISOR', 'claude') == 'claude' else None
    # Roteirista: Claude por padrão (decisão do operador, 14/12/2026: o Lumi 4B não escreve história coerente nem com
    # briefing e exemplo); ROTEIRO_ESCRITOR=lumi volta ao Lumi.
    escritor = escrever_claude if os.environ.get('ROTEIRO_ESCRITOR', 'claude') == 'claude' else None
    while True:
        resultado = processar_uma(api, recursos, buscar, a.worker_id, a.lease, modelo, revisor=revisor,
                                  escritor=escritor)
        if a.uma_vez:
            return CODIGOS_SAIDA[resultado]
        if resultado == 'SEM_TAREFA' or resultado == 'FALHA_REGISTRADA':
            time.sleep(a.intervalo)
