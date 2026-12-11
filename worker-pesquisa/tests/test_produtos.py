import unittest
from arara_pesquisa.tendencias.filtro_compras import filter_items
from arara_pesquisa.tendencias.produtos import produtos_mencionados, oportunidades

class ProdutoTest(unittest.TestCase):
    def test_rodo_expression_is_not_cleaning_product(self):
        self.assertEqual(filter_items([{'title':'♪ Enjin (Gachiakuta) - PASSA O RODO | AniRap'}])[0],[])
        self.assertEqual(produtos_mencionados('PASSA O RODO | AniRap'),[])
    def test_real_rodo_is_still_found(self):
        accepted,_=filter_items([{'title':'Rodo para limpeza do banheiro'}])
        self.assertEqual(accepted[0]['classificacao'],'PRODUTO_MENCIONADO')
        self.assertEqual(accepted[0]['produtos_mencionados'][0]['produto'],'rodo')
    def test_ganchos_and_context_are_distinct(self):
        items=[{'title':'Ganchos adesivos para organização da cozinha'}, {'title':'Organização do quarto e fazendo almoço'}]
        accepted,_=filter_items(items)
        self.assertEqual(accepted[0]['produtos_mencionados'][0]['produto'],'gancho adesivo')
        self.assertEqual(accepted[0]['classificacao'],'PRODUTO_MENCIONADO')
        self.assertEqual(accepted[1]['classificacao'],'CONTEXTO_DE_NICHO')
    def test_no_product_guess_from_ambiguous_support(self):
        self.assertEqual(produtos_mencionados('transformei minha cozinha com esse suporte'),[])
    def test_dedupe_same_video_in_both_windows(self):
        common={'title':'Ganchos adesivos','video_id':'abc','url':'https://www.youtube.com/watch?v=abc','source':'youtube_search','views_total':100,'produtos_mencionados':[{'produto':'gancho adesivo','termos':['ganchos adesivos']}]}
        result=oportunidades([{**common,'window_days':7},{**common,'window_days':30}])
        self.assertEqual(result[0]['quantidade_referencias'],1)
        self.assertEqual(result[0]['janelas_dias'],[7,30])
        self.assertIn('não comprova venda',result[0]['limites'])
