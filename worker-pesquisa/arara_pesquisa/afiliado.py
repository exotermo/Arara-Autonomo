"""Converte um produto aprovado no portal Shopee e encaminha o link para revisão."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit
import urllib.request
import uuid

from .verificar_produto import identity

PORTAL = 'https://affiliate.shopee.com.br/custom_link'
ROOT = Path.home() / '.local/share/arara/shopee'


def affiliate_url(value):
    p = urlsplit(value)
    if p.scheme != 'https' or p.hostname != 's.shopee.com.br' or p.username or p.password or p.port not in (None, 443):
        raise ValueError('Resultado não é link curto HTTPS da Shopee')
    if not p.path.strip('/') or p.query or p.fragment:
        raise ValueError('Formato do link retornado requer conferência manual')
    return value


def api(project, suffix, data=None):
    token = os.environ.get('ARARA_API_TOKEN', '')
    if len(token) < 32:
        raise ValueError('ARARA_API_TOKEN ausente')
    url = f'http://127.0.0.1:8085/api/v1/projects/{project}/{suffix}'
    request = urllib.request.Request(url, data=None if data is None else json.dumps(data).encode(),
                                    headers={'Authorization': 'Bearer '+token, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


def convert(page, product, config, before_submit=lambda: None):
    # Operators supply locators observed in their account. Page text never becomes executable code.
    expected = {'input', 'generate', 'output'}
    if not isinstance(config, dict) or set(config) != expected or any(not isinstance(v,str) or not v or len(v)>300 for v in config.values()):
        raise ValueError('Configure input, generate e output com seletores observados no portal')
    if urlsplit(page.url).hostname != 'affiliate.shopee.com.br':
        raise ValueError('Login ou navegação fora do portal; intervenção necessária')
    for selector in ('input[type=password]', 'iframe[src*="captcha" i]', '[id*="captcha" i]'):
        if page.locator(selector).count():
            raise ValueError('Login ou desafio requer intervenção humana')
    field = page.locator(config['input'])
    button = page.locator(config['generate'])
    result = page.locator(config['output'])
    if field.count()!=1 or button.count()!=1 or result.count()!=1:
        raise ValueError('Interface diferente da configuração')
    old = result.input_value() if result.evaluate("(e)=>'value' in e") else result.inner_text()
    if old.strip():
        raise ValueError('Limpe o resultado anterior no portal e revise antes de converter')
    field.fill(product)
    before_submit()
    button.click(timeout=10000)
    page.wait_for_function("""selector => {
        const e=document.querySelector(selector);
        return e && String(e.value ?? e.innerText ?? '').trim().startsWith('https://s.shopee.com.br/');
    }""", arg=config['output'], timeout=20000)
    value = result.input_value() if result.evaluate("(e)=>'value' in e") else result.inner_text()
    return affiliate_url(value.strip())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--login', action='store_true')
    parser.add_argument('--project', type=uuid.UUID)
    parser.add_argument('--selectors', type=Path)
    parser.add_argument('--account-approved', action='store_true')
    args=parser.parse_args()
    os.umask(0o077)
    ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
    ROOT.chmod(0o700)
    with (ROOT/'lock').open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error('Já existe uma sessão do conector aberta')
        from playwright.sync_api import sync_playwright
        if args.login:
            with sync_playwright() as pw:
                browser=pw.chromium.launch_persistent_context(str(ROOT/'profile'), headless=False,
                                                            accept_downloads=False)
                try:
                    page=browser.new_page()
                    page.goto('https://affiliate.shopee.com.br/', wait_until='domcontentloaded')
                    input('Faça login, confira a aprovação da conta e pressione Enter para fechar: ')
                finally:
                    browser.close()
            return
        if not args.project or not args.selectors or not args.account_approved:
            parser.error('Informe project, selectors e account-approved após conferir a conta')
        context=api(args.project,'affiliate-context')
        product=context['product_url']
        if not identity(product):
            raise ValueError('Produto não identifica anúncio direto Shopee')
        key=hashlib.sha256(json.dumps(context,sort_keys=True).encode()).hexdigest()
        db=sqlite3.connect(ROOT/'conversions.sqlite3')
        try:
            db.execute('CREATE TABLE IF NOT EXISTS conversions (key TEXT PRIMARY KEY, status TEXT, link TEXT)')
            saved=db.execute('SELECT status,link FROM conversions WHERE key=?',(key,)).fetchone()
            if saved and saved[0]=='PENDING':
                raise ValueError('Conversão anterior sem confirmação; confira o portal antes de retomar')
            if saved:
                link=saved[1]
            else:
                config=json.loads(args.selectors.read_text())
                def before_submit():
                    db.execute("INSERT INTO conversions VALUES(?,'PENDING',NULL)",(key,))
                    db.commit()
                with sync_playwright() as pw:
                    browser=pw.chromium.launch_persistent_context(str(ROOT/'profile'),headless=False,
                                                                accept_downloads=False)
                    try:
                        page=browser.new_page()
                        page.goto(PORTAL,wait_until='domcontentloaded',timeout=30000)
                        link=convert(page,product,config,before_submit)
                    finally:
                        browser.close()
                db.execute("UPDATE conversions SET status='GENERATED',link=? WHERE key=?",(link,key))
                db.commit()
            # Fresh API read must still identify the approved candidate.
            current=api(args.project,'affiliate-context')
            if current['candidate_id']!=context['candidate_id'] or current['project_version']!=context['project_version']:
                raise ValueError('Produto mudou durante a conversão')
            result=api(args.project,'affiliate-link',{'url':link,'candidateId':context['candidate_id'],
                                                     'projectVersion':context['project_version']})
            print(json.dumps({'link':link,'approval':result,'review':'Confira destino, variante e atribuição no portal antes de aprovar.'},ensure_ascii=False,indent=2))
        finally:
            db.close()

if __name__=='__main__':
    main()
