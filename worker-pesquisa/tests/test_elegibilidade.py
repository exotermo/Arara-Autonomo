import unittest
from arara_pesquisa.elegibilidade import evaluate

class EligibilityTest(unittest.TestCase):
    def test_new_account_is_blocked(self):
        e = evaluate('shopee', account_approved=False, identity_verified=False, terms_confirmed=False, automation_authorized=False)
        self.assertFalse(e.ready)
        self.assertEqual(len(e.reasons), 4)

    def test_tiktok_follower_requirement_is_checked(self):
        kwargs = dict(account_approved=True, identity_verified=True, terms_confirmed=True, automation_authorized=True)
        self.assertFalse(evaluate('tiktok_shop', followers=999, **kwargs).ready)
        self.assertTrue(evaluate('tiktok_shop', followers=1000, **kwargs).ready)

    def test_string_boolean_not_accepted(self):
        with self.assertRaises(ValueError):
            evaluate('shopee', account_approved='false', identity_verified=True, terms_confirmed=True, automation_authorized=True)
