#!/usr/bin/env python3
"""Testa Cloudflare Access e OAuth Pombo sem salvar segredos ou enviar mensagens."""
import base64
import getpass
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(url, headers=None, data=None):
    req = urllib.request.Request(url, data=data, headers={'User-Agent': 'Arara-Autonomo/1.0', **(headers or {})})
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(req, timeout=20) as response:
            return response.status, response.read(65537)
    except urllib.error.HTTPError as error:
        return error.code, error.read(65537)


def main():
    if len(sys.argv) != 2:
        print('Uso: python3 scripts/testar-pombo-cloudflare.py https://HOSTNAME', file=sys.stderr)
        return 2
    url = urllib.parse.urlsplit(sys.argv[1])
    if url.scheme != 'https' or not url.hostname or url.username or url.password or url.query or url.fragment or url.path not in ('', '/'):
        print('Informe somente uma origem HTTPS válida, sem caminho ou credenciais.', file=sys.stderr)
        return 2
    base = f'https://{url.netloc}'
    try:
        status, _ = request(base + '/actuator/health')
        print(f'Sem credenciais Access: HTTP {status}')
        if status not in (401, 403, 302, 303):
            print('Proteção não comprovada: interrompendo.', file=sys.stderr)
            return 1
        print('Um redirecionamento só indica proteção se levar ao login Access; confira no navegador.')
        cf_id = getpass.getpass('Cloudflare Access Client ID: ')
        cf_secret = getpass.getpass('Cloudflare Access Client Secret: ')
        pombo_id = getpass.getpass('Pombo Client ID: ')
        pombo_secret = getpass.getpass('Pombo Client Secret: ')
        if not all((cf_id, cf_secret, pombo_id, pombo_secret)):
            raise ValueError('Credenciais vazias')
        cf = {'CF-Access-Client-Id': cf_id, 'CF-Access-Client-Secret': cf_secret}
        status, body = request(base + '/actuator/health', cf)
        print(f'Com credenciais Access: HTTP {status}')
        if status != 200:
            print('Access/rota falhou; nenhuma chamada OAuth foi feita.', file=sys.stderr)
            return 1
        try:
            if json.loads(body).get('status') != 'UP':
                print('Resposta não confirma saúde do core; OAuth não foi chamado.', file=sys.stderr)
                return 1
        except (ValueError, AttributeError):
            print('Resposta de saúde não é JSON válido; OAuth não foi chamado.', file=sys.stderr)
            return 1
        basic = base64.b64encode((pombo_id + ':' + pombo_secret).encode()).decode()
        headers = {**cf, 'Authorization': 'Basic ' + basic, 'Content-Type': 'application/x-www-form-urlencoded'}
        status, body = request(base + '/oauth/token', headers, b'grant_type=client_credentials')
        print(f'OAuth Pombo: HTTP {status}')
        if status != 200:
            return 1
        token = json.loads(body).get('access_token', '')
        if not token:
            print('Resposta OAuth sem access token.', file=sys.stderr)
            return 1
        status, body = request(base + '/api/v1/integrations/me', {**cf, 'Authorization': 'Bearer ' + token})
        print(f'Identidade da integração: HTTP {status}')
        if status != 200:
            return 1
        print('Conexão autenticada validada. Nenhuma mensagem foi enviada.')
        return 0
    except (urllib.error.URLError, TimeoutError, ValueError, OSError, EOFError, KeyboardInterrupt) as error:
        print(f'Teste interrompido ou erro de conexão: {type(error).__name__}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
