import unittest
from arara_pesquisa.tendencias.enviar import build_submission

class ResearchSubmissionTest(unittest.TestCase):
    def test_preserves_observation_and_distinct_windows(self):
        r={'generated_at':'2026-12-07T10:00:00Z','topic_suggestions':[{'topic':'casa','evidence':[]}],
           'youtube_search':[{'query':'casa','window_days':7,'url':'https://www.youtube.com/watch?v=x','title':'Casa','observed_at':'2026-12-07T10:00:00Z'}, {'query':'casa','window_days':30,'url':'https://www.youtube.com/watch?v=x','title':'Casa','observed_at':'2026-12-07T10:00:00Z'}]}
        payload=build_submission(r,0)
        self.assertEqual(len(payload['evidence']),2)
        self.assertEqual(payload['evidence'][1]['windowDays'],30)
    def test_no_unsubstantiated_topic(self):
        with self.assertRaises(ValueError): build_submission({'topic_suggestions':[{'topic':'casa'}],'generated_at':'2026-12-07T00:00:00Z'},0)
