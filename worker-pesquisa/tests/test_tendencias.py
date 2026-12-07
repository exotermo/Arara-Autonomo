import unittest
from datetime import date, datetime, timezone
from arara_pesquisa.tendencias.fontes import ga4_report, youtube_search, youtube_chart, SourceError, google_trends_rss
from arara_pesquisa.tendencias.analise import suggest
from arara_pesquisa.tendencias.historico import aggregate
NOW=datetime(2026,12,7,12,tzinfo=timezone.utc)
class SourcesTest(unittest.TestCase):
    def test_youtube_search_uses_window_and_details_without_key_in_url(self):
        seen=[]
        def fetch(url,**kwargs):
            seen.append((url,kwargs))
            if 'search?' in url: return {'items':[{'id':{'videoId':'abc'}}]}
            return {'items':[{'id':'abc','snippet':{'title':'Produto','publishedAt':'2026-12-06T00:00:00Z'},'statistics':{'viewCount':'50'}}]}
        rows=youtube_search('secret','casa',7,NOW,fetch=fetch)
        self.assertEqual(rows[0]['views_total'],50)
        self.assertIn('2026-11-30',seen[0][0])
        self.assertTrue(all('secret' not in url for url,_ in seen))
        self.assertIn('não visualizações dentro da janela',rows[0]['interpretation'])
    def test_ga4_reports_only_previous_complete_days(self):
        calls=[]
        def fetch(url,**kwargs):
            calls.append(kwargs['data'])
            return {'rows':[{'dimensionValues':[{'value':'/produto'}],'metricValues':[{'value':'17'},{'value':'11'}]}], 'rowCount':1}
        report=ga4_report('token','123',7,date(2026,12,7),fetch=fetch)
        self.assertEqual((report['start_date'],report['end_date']),('2026-11-30','2026-12-06'))
        self.assertEqual(report['rows'][0]['active_users'],11)
        self.assertEqual(calls[0]['dimensions'][0]['name'],'pagePath')
    def test_chart_is_current_snapshot(self):
        result=youtube_chart('key',NOW,fetch=lambda *a,**k:{'items':[{'id':'abc','snippet':{},'statistics':{}}]})
        self.assertEqual(result[0]['source'],'youtube_popular_snapshot')
        self.assertIsNone(result[0]['views_total'])
    def test_partial_missing_details_is_ignored(self):
        def fetch(url,**kwargs): return {'items':[{'id':{'videoId':'missing'}}]} if 'search?' in url else {'items':[]}
        self.assertEqual(youtube_search('key','teste',30,NOW,fetch=fetch),[])
    def test_invalid_ga_property_is_rejected(self):
        with self.assertRaises(ValueError): ga4_report('token','../evil',7,date(2026,12,7))
    def test_snapshot_and_approximate_count(self):
        xml=b'<rss xmlns:ht="https://trends.google.com/trending/rss"><channel><item><title>Casa</title><ht:approx_traffic>2K+</ht:approx_traffic></item></channel></rss>'
        self.assertEqual(google_trends_rss(NOW,fetch=lambda url:xml)[0]['approx_traffic'],'2K+')
    def test_xml_doctype_rejected(self):
        with self.assertRaises(SourceError): google_trends_rss(NOW,fetch=lambda url:b'<!DOCTYPE rss><rss/>')
class AnalysisTest(unittest.TestCase):
    def test_ranking_explains_evidence_without_fake_sales(self):
        result=suggest(['organização da casa'], [{'query':'organização da casa','window_days':7,'url':'https://youtube.com/watch?v=1'}], [{'title':'Organização da casa','source_url':'https://trends.google.com/'}])
        self.assertEqual(result[0]['score'],13)
        self.assertIn('não mede vendas',result[0]['score_definition'])
    def test_no_evidence_no_suggestion(self): self.assertEqual(suggest(['cozinha'],[],[]),[])
class HistoryTest(unittest.TestCase):
    def test_distinct_days(self):
        item={'title':'Casa'}
        reports=[{'generated_at':'2026-12-07T10:00:00+00:00','region':'BR','google_trends_collected':True,'google_trends_snapshot':[item]}, {'generated_at':'2026-12-07T11:00:00+00:00','region':'BR','google_trends_collected':True,'google_trends_snapshot':[item]}, {'generated_at':'2026-12-06T11:00:00+00:00','region':'BR','google_trends_collected':False,'google_trends_snapshot':[]}]
        result=aggregate(reports,NOW)['7']
        self.assertEqual((result['snapshots'],result['days_observed'],result['terms'][0]['days_seen']),(2,1,1))
