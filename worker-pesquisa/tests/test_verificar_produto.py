import json
import unittest
from arara_pesquisa.verificar_produto import identity, offer, verify

URL='https://shopee.com.br/product/1/2'
class ProductVerificationTest(unittest.TestCase):
    def facts(self, **changes):
        data={'@type':'Product','name':'Fita organizadora','offers':{'@type':'Offer','priceCurrency':'BRL','price':'12.90','availability':'https://schema.org/InStock',**changes}}
        return offer(data['name'],[json.dumps(data)],'Oferta R$ 12,90',URL)

    def test_identity(self):
        self.assertEqual(identity(URL),identity('https://shopee.com.br/fita-i.1.2'))
        self.assertIsNone(identity('https://example.com/product/1/2'))

    def test_conflicting_offer(self):
        for change in [{'price':'15'},{'availability':'OutOfStock'},{'url':'https://shopee.com.br/product/1/3'}]:
            with self.assertRaises(ValueError):
                self.facts(**change)

    def test_inaccessible_skips_lumi(self):
        def unavailable(url): raise ValueError('Página indisponível')
        self.assertEqual(verify(URL,'Fita',unavailable,lambda _:self.fail())['status'],'REVISAO_MANUAL')

    def test_model_gate(self):
        for value, expected in [(True,'PRONTO_PARA_APROVACAO'),(False,'REVISAO_MANUAL'),('true','REVISAO_MANUAL')]:
            response={'choices':[{'message':{'content':json.dumps({'corresponde':value})}}]}
            self.assertEqual(verify(URL,'Fita',lambda _:self.facts(),lambda _:response)['status'],expected)
