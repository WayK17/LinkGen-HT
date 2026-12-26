"""Servidor HTTP standalone de NESS Link para VPS / Docker / ejecución local."""

import http.server
import os
import sys
from urllib.parse import urlparse

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from api.generate import handler as api_handler  # noqa: E402
from nesslink.status import get_engine_status  # noqa: E402


class NessLinkHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".webmanifest": "application/manifest+json",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT_DIR, **kwargs)

    def guess_type(self, path):
        if os.path.basename(path) == "manifest.json":
            return "application/manifest+json"
        return super().guess_type(path)

    def do_OPTIONS(self):
        api_handler.do_OPTIONS(self)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/generate":
            api_handler.do_GET(self)
            return
        if path == "/api/status":
            self.send_json_response(get_engine_status(), 200)
            return
        if path == "/health":
            self.send_json_response({"status": "ok", "service": "ness-link"}, 200)
            return
        super().do_GET()

    def send_json_response(self, data, status_code):
        api_handler.send_json_response(self, data, status_code)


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
