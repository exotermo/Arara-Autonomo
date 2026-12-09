#!/usr/bin/env python3
"""Porta loopback exclusiva para callbacks assinados; não valida HMAC (API valida)."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import http.client
import os
import socket

PATH = '/api/v1/pombo/webhook'
HEADERS = ('Content-Type', 'X-Webhook-Timestamp', 'X-Webhook-Id', 'X-Signature')
LIMIT = 65536
UPSTREAM_PORT = int(os.environ.get('ARARA_API_HOST_PORT', '8085'))
LISTEN_PORT = int(os.environ.get('ARARA_CALLBACK_PROXY_PORT', '18085'))

class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def setup(self):
        super().setup()
        self.connection.settimeout(10)
    def log_message(self, *args):
        pass
    def respond(self, status, message=b''):
        self.send_response(status)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Content-Length', str(len(message)))
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(message)
        self.close_connection = True
    def do_POST(self):
        if self.path != PATH:
            return self.respond(404)
        if self.headers.get('Transfer-Encoding') is not None or len(self.headers.get_all('Content-Length', [])) != 1:
            return self.respond(400)
        raw_length = self.headers.get('Content-Length', '')
        if not raw_length.isascii() or not raw_length.isdecimal() or len(raw_length) > 6:
            return self.respond(400)
        length = int(raw_length)
        if length > LIMIT:
            return self.respond(413)
        if any(len(self.headers.get_all(name, [])) != 1 for name in HEADERS):
            return self.respond(400)
        try:
            body = self.rfile.read(length)
            if len(body) != length:
                return self.respond(400)
            headers = {name: self.headers[name] for name in HEADERS}
            upstream = http.client.HTTPConnection('127.0.0.1', UPSTREAM_PORT, timeout=10)
            try:
                upstream.request('POST', PATH, body=body, headers=headers)
                result = upstream.getresponse()
                status = result.status
                result.read(LIMIT + 1)
            finally:
                upstream.close()
            return self.respond(status)
        except (OSError, TimeoutError, http.client.HTTPException):
            return self.respond(502)
    def do_GET(self):
        self.respond(404)
    do_PUT = do_DELETE = do_PATCH = do_GET

class Server(ThreadingHTTPServer):
    daemon_threads = True

if __name__ == '__main__':
    if not (1 <= LISTEN_PORT <= 65535 and 1 <= UPSTREAM_PORT <= 65535):
        raise SystemExit('Porta inválida')
    server = Server(('127.0.0.1', LISTEN_PORT), Handler)
    print(f'Proxy de callback ativo em 127.0.0.1:{LISTEN_PORT}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
