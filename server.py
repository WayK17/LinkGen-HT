"""Servidor HTTP standalone de NESS Link para VPS / Docker / ejecución local.

Sirve el frontend estático (index.html, favicon.svg) y el endpoint /api/generate
usando el mismo motor de api/generate.py, sin límites de timeout serverless.
"""

import http.server
import json
import os
import sys
from urllib.parse import urlparse

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
API_DIR = os.path.join(ROOT_DIR, "api")
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

import generate  # noqa: E402


class NessLinkHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT_DIR, **kwargs)

    def do_OPTIONS(self):
        generate.handler.do_OPTIONS(self)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/generate":
            generate.handler.do_GET(self)
            return
        if path == "/health":
            self.send_json_response({"status": "ok", "service": "ness-link"}, 200)
            return
        super().do_GET()

    def send_json_response(self, data, status_code):
        generate.handler.send_json_response(self, data, status_code)


def main():
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    server = http.server.ThreadingHTTPServer((host, port), NessLinkHandler)
    print(f"NESS Link running on http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down NESS Link...", flush=True)
        server.server_close()


if __name__ == "__main__":
    main()
