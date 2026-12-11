import unittest
from unittest.mock import patch
from arara_pesquisa.worker import PolicyError, parse_task, validate_url

class ValidationTest(unittest.TestCase):
    def test_task_rejects_extra_fields(self):
        with self.assertRaises(ValueError):
            parse_task({'url': 'https://example.com', 'selectors': {}, 'limit': 2, 'command': 'ignored'})

    def test_private_target_denied(self):
        with patch('socket.getaddrinfo', return_value=[(2, 1, 6, '', ('127.0.0.1', 443))]):
            with self.assertRaises(PolicyError):
                validate_url('https://example.com/', {'example.com'})

    def test_allowlist_does_not_accept_subdomain(self):
        with self.assertRaises(PolicyError):
            validate_url('https://evil.example.com/', {'example.com'})

    def test_userinfo_rejected(self):
        with self.assertRaises(PolicyError):
            validate_url('https://user@example.com/', {'example.com'})

    def test_local_fixture_requires_explicit_opt_in(self):
        with self.assertRaises(PolicyError):
            validate_url('http://127.0.0.1:8765/', {'127.0.0.1'})
        self.assertEqual(validate_url('http://127.0.0.1:8765/', {'127.0.0.1'}, True), 'http://127.0.0.1:8765/')

if __name__ == '__main__':
    unittest.main()
