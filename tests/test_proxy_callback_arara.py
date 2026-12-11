import http.client
import importlib.util
from pathlib import Path
import threading
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('callback_proxy', Path(__file__).resolve().parents[1] / 'scripts/proxy-callback-arara.py')
proxy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proxy)

class ProxyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = proxy.Server(('127.0.0.1', 0), proxy.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
    def call(self, method, path, headers=None, body=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            response.read()
            return response.status
        finally:
            connection.close()
    def test_only_exact_webhook_post_is_eligible(self):
        self.assertEqual(404, self.call('GET', '/api/v1/projects'))
        self.assertEqual(404, self.call('POST', '/api/v1/projects', body=b'{}'))
        self.assertEqual(404, self.call('POST', proxy.PATH + '?x=1', body=b'{}'))
        self.assertEqual(400, self.call('POST', proxy.PATH, body=b'{}'))
    def test_signed_body_and_headers_reach_upstream_and_status_is_returned(self):
        class Response:
            status=202
            def read(self, *args): return b''
        class Upstream:
            def __init__(self, host, port, timeout):
                self.host, self.port = host, port
            def request(self, method, path, body, headers):
                self_test.assertEqual(('POST', proxy.PATH, b'{"x": 1}'), (method, path, body))
                self_test.assertEqual('sha256=exemplo', headers['X-Signature'])
                self_test.assertNotIn('Authorization', headers)
            def getresponse(self): return Response()
            def close(self): pass
        self_test = self
        headers={'Content-Type':'application/json','X-Webhook-Timestamp':'1','X-Webhook-Id':'id', 'X-Signature':'sha256=exemplo','Authorization':'nao-encaminhar'}
        real_connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        try:
            with patch.object(proxy.http.client, 'HTTPConnection', Upstream):
                real_connection.request('POST', proxy.PATH, body=b'{"x": 1}', headers=headers)
                response=real_connection.getresponse()
                self.assertEqual(202,response.status)
                response.read()
        finally:
            real_connection.close()

if __name__ == '__main__': unittest.main()
