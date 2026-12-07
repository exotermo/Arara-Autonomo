import unittest
from arara_pesquisa.tendencias.filtro_compras import categorizar,filter_items

class ShoppingFilterTest(unittest.TestCase):
    def test_examples_without_purchase_context_are_not_kept(self):
        for text in ('sarah andrade','previsão do tempo pelotas','corregedoria','kasimpasa','maranhão','água','bolão','al-hilal x al ain','kevin godley'):
            self.assertEqual(categorizar(text),[],text)
    def test_products_are_kept_with_category(self):
        for text in ('Air fryer em promoção','organização da cozinha','fone de ouvido bluetooth'):
            self.assertTrue(categorizar(text),text)
    def test_word_boundaries_avoid_substring_match(self):
        self.assertEqual(categorizar('copa do mundo'),[])
    def test_audit_and_preserve_data(self):
        selected,rejected=filter_items([{'title':'garrafa térmica','source_url':'https://example.com'},{'title':'água'}])
        self.assertEqual(len(selected),1)
        self.assertEqual(selected[0]['source_url'],'https://example.com')
        self.assertEqual(len(rejected),1)
    def test_custom_category(self):
        self.assertTrue(categorizar('bicicleta elétrica',{'mobilidade':['bicicleta']}))
        self.assertFalse(categorizar('garrafa térmica',{'mobilidade':['bicicleta']}))

class ReportFilterTest(unittest.TestCase):
    def test_default_filters_snapshot_and_can_audit_discards(self):
        import contextlib,io,json,sys
        from unittest.mock import patch
        from arara_pesquisa.tendencias import __main__ as cli
        feed=[{'title':'bolão','source_url':'https://example.com'}, {'title':'garrafa térmica','source_url':'https://example.com'}]
        for audit in (False,True):
            args=['app','--google-trends']+(['--incluir-descartados'] if audit else [])
            buf=io.StringIO()
            with patch.object(sys,'argv',args), patch.object(cli,'google_trends_rss',return_value=feed), contextlib.redirect_stdout(buf):
                self.assertEqual(cli.main(),0)
            data=json.loads(buf.getvalue())
            self.assertEqual([v['title'] for v in data['google_trends_snapshot']],['garrafa térmica'])
            self.assertEqual(data['filtro_compras']['fontes']['google_trends_snapshot']['descartados'],1)
            self.assertEqual('itens_descartados' in data,audit)
