import unittest
from arara_pesquisa.submeter import build_payload

class SubmitTest(unittest.TestCase):
    def test_maps_candidate(self):
        data=build_payload({'name':'Copo','product_url':'https://example.com/p','source_url':'https://example.com','price_text':'R$ 10','availability_text':'sim'})
        self.assertEqual(data['productUrl'],'https://example.com/p')
        self.assertEqual(data['priceText'],'R$ 10')
    def test_rejects_untrusted_schemes(self):
        with self.assertRaises(ValueError):
            build_payload({'name':'Copo','product_url':'file:///etc/passwd','source_url':'https://example.com'})
