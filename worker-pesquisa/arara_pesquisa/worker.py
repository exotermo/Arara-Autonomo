"""Pesquisa controlada em páginas autorizadas; não cria links nem acessa contas."""
from __future__ import annotations

import ipaddress
import json
import os
import socket
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit


class PolicyError(ValueError):
    """A tarefa viola as restrições de navegação."""


def validate_url(url: str, allowed_hosts: set[str], allow_test_loopback: bool = False) -> str:
    parts = urlsplit(url)
    host = (parts.hostname or '').lower().rstrip('.')
    if parts.scheme not in {'https', 'http'} or not host or parts.username or parts.password:
        raise PolicyError('URL inválida ou com credenciais')
    if host not in allowed_hosts:
        raise PolicyError('Domínio não autorizado')
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(host, parts.port or (443 if parts.scheme == 'https' else 80), type=socket.SOCK_STREAM)}
    except OSError as exc:
        raise PolicyError('Falha ao resolver domínio') from exc
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if not ip.is_global and not (allow_test_loopback and ip.is_loopback):
            raise PolicyError('Destino privado ou local não permitido')
    if parts.scheme != 'https' and not (allow_test_loopback and all(ipaddress.ip_address(a).is_loopback for a in addresses)):
        raise PolicyError('HTTPS obrigatório')
    return urlunsplit((parts.scheme, parts.netloc, parts.path or '/', parts.query, ''))


def parse_task(data: dict) -> tuple[str, dict[str, str], int]:
    if set(data) != {'url', 'selectors', 'limit'}:
        raise ValueError('Campos esperados: url, selectors, limit')
    selectors = data['selectors']
    if not isinstance(selectors, dict) or set(selectors) != {'item', 'name', 'price', 'availability', 'link'}:
        raise ValueError('Seletores inválidos')
    if any(not isinstance(v, str) or not v or len(v) > 256 for v in selectors.values()):
        raise ValueError('Seletores devem ser textos curtos')
    limit = data['limit']
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError('Limite deve estar entre 1 e 20')
    if not isinstance(data['url'], str) or len(data['url']) > 2048:
        raise ValueError('URL inválida')
    return data['url'], selectors, limit


def collect(data: dict, allowed_hosts: set[str], *, allow_test_loopback: bool = False) -> dict:
    from playwright.sync_api import sync_playwright
    url, selectors, limit = parse_task(data)
    url = validate_url(url, allowed_hosts, allow_test_loopback)
    blocked = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(accept_downloads=False, service_workers='block')
        def route_handler(route):
            try:
                validate_url(route.request.url, allowed_hosts, allow_test_loopback)
            except PolicyError:
                blocked.append(route.request.url)
                route.abort()
            else:
                route.continue_()
        context.route('**/*', route_handler)
        page = context.new_page()
        try:
            response = page.goto(url, wait_until='domcontentloaded', timeout=20000)
            if response is None or response.status >= 400:
                raise PolicyError(f'Página indisponível: HTTP {response.status if response else "sem resposta"}')
            validate_url(page.url, allowed_hosts, allow_test_loopback)
            if page.locator('iframe[src*="captcha" i], [class*="captcha" i], [id*="captcha" i]').count():
                raise PolicyError('Possível CAPTCHA: parar e solicitar intervenção humana')
            items = page.locator(selectors['item'])
            results = []
            for index in range(min(items.count(), limit)):
                item = items.nth(index)
                def field(name):
                    node = item.locator(selectors[name]).first
                    return node.inner_text(timeout=2000).strip()[:500] if node.count() else None
                anchor = item.locator(selectors['link']).first
                target = anchor.evaluate('(a) => a.href') if anchor.count() else None
                if not target:
                    continue
                try:
                    target = validate_url(target, allowed_hosts, allow_test_loopback)
                except PolicyError:
                    continue
                name = field('name')
                if not name:
                    continue
                results.append({'name': name, 'price_text': field('price'), 'availability_text': field('availability'),
                                'product_url': target, 'source_url': page.url,
                                'observed_at': datetime.now(timezone.utc).isoformat()})
            return {'source_url': page.url, 'http_status': response.status, 'candidates': results, 'blocked_requests': len(blocked)}
        finally:
            context.close()
            browser.close()


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description='Pesquisa com lista explícita de domínios autorizados')
    parser.add_argument('task', help='JSON da tarefa')
    parser.add_argument('--test-loopback', action='store_true', help='Permite HTTP em loopback para testes locais')
    args = parser.parse_args()
    hosts = {h.strip().lower().rstrip('.') for h in os.environ.get('ARARA_ALLOWED_HOSTS', '').split(',') if h.strip()}
    if not hosts:
        parser.error('ARARA_ALLOWED_HOSTS deve listar domínios permitidos')
    with open(args.task, encoding='utf-8') as stream:
        data = json.load(stream)
    print(json.dumps(collect(data, hosts, allow_test_loopback=args.test_loopback), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
