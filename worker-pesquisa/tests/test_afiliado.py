import unittest
from arara_pesquisa.afiliado import affiliate_url

class AffiliateURLTest(unittest.TestCase):
    def test_requires_exact_shortlink_origin(self):
        self.assertEqual(affiliate_url('https://s.shopee.com.br/abc'),'https://s.shopee.com.br/abc')
        for url in ('http://s.shopee.com.br/abc','https://s.shopee.com.br.evil.test/abc',
                    'https://user@s.shopee.com.br/abc','https://s.shopee.com.br/',
                    'https://s.shopee.com.br/abc?redirect=other'):
            with self.assertRaises(ValueError):
                affiliate_url(url)

    def test_browser_conversion_and_stale_output(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('Playwright necessário para o teste de navegador')
        from arara_pesquisa.afiliado import convert
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            try:
                page=browser.new_page()
                page.route('https://affiliate.shopee.com.br/**',lambda route:route.fulfill(
                    content_type='text/html',
                    body="""<input id="product"><button id="generate" onclick="document.querySelector('#output').value='https://s.shopee.com.br/ficticio'">Gerar</button><textarea id="output"></textarea>"""))
                page.goto('https://affiliate.shopee.com.br/custom_link')
                selectors={'input':'#product','generate':'#generate','output':'#output'}
                submits=[]
                self.assertEqual(convert(page,'https://shopee.com.br/product/1/2',selectors,
                                         lambda:submits.append(True)),
                                 'https://s.shopee.com.br/ficticio')
                self.assertEqual(submits,[True])
                with self.assertRaises(ValueError):
                    convert(page,'https://shopee.com.br/product/1/2',selectors,
                            lambda:self.fail('Resultado antigo deve impedir novo clique'))
            finally:
                browser.close()
