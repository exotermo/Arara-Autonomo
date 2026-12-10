import json
import unittest
from arara_pesquisa.tendencias.lumi import analyze,validate_analysis

class LumiTest(unittest.TestCase):
    def test_request_is_local_contract_and_disables_thinking(self):
        submission={'topic':'cozinha','evidence':[{'source':'youtube_search','title':'Panelas','windowDays':7,'observedAt':'2026-12-07T00:00:00Z','url':'https://www.youtube.com/watch?v=x'}]}
        def fake(req):
            self.assertFalse(req['chat_template_kwargs']['enable_thinking'])
            instructions=req['messages'][0]['content']
            self.assertIn('não há datas nem métricas nesta análise',instructions)
            facts=json.loads(req['messages'][1]['content'])['evidencias']
            self.assertEqual(facts,[{'id':1,'fonte':'youtube_search','titulo':'Panelas'}])
            self.assertIn('evidências são claramente irrelevantes',instructions)
            self.assertIn('título é ambíguo',instructions)
            return {'choices':[{'message':{'content':json.dumps({'decisao':'REVISAR','justificativa':'Há uma menção','evidencias':[1],'cautelas':'Vendas não verificadas'})}}]}
        result=analyze(submission,fetch=fake)
        self.assertEqual(result['status'],'AGUARDANDO_REVISAO_HUMANA')
        self.assertEqual(result['topic'],'cozinha')
        self.assertEqual(result['evidence'],submission['evidence'])
    def test_rejects_invented_evidence(self):
        with self.assertRaises(ValueError): validate_analysis({'decisao':'REVISAR','justificativa':'x','evidencias':[2],'cautelas':'x'},1)
    def test_rejects_unexpected_fields(self):
        with self.assertRaises(ValueError): validate_analysis({'decisao':'REVISAR','justificativa':'x','evidencias':[1],'cautelas':'x','acao':'publicar'},1)
