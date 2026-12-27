"""Servidor HTTP standalone de NESS Link para VPS / Docker / ejecución local."""

import http.server
import os
import sys
import threading
from urllib.parse import urlparse

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from api.generate import handler as api_handler  # noqa: E402
from nesslink.status import get_engine_status  # noqa: E402

ALLOWED_STATIC_PATHS = frozenset(
    {
        "/",
        "/index.html",
        "/favicon.svg",
        "/manifest.json",
        "/sw.js",
        "/icon-192.png",
        "/icon-512.png",
    }
)

_MAX_CONCURRENT_EXTRACTIONS = int(os.environ.get("MAX_CONCURRENT_EXTRACTIONS", "16"))
_EXTRACTION_SEMAPHORE = threading.BoundedSemaphore(_MAX_CONCURRENT_EXTRACTIONS)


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

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def list_directory(self, path):
        self.send_error(404, "Not Found")
        return None

    def do_OPTIONS(self):
        api_handler.do_OPTIONS(self)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/generate":
            if not _EXTRACTION_SEMAPHORE.acquire(blocking=False):
                self.send_json_response(
                    {"error": "Servidor ocupado, intenta de nuevo en unos segundos."},
                    429,
                )
                return
            try:
                api_handler.do_GET(self)
            finally:
                _EXTRACTION_SEMAPHORE.release()
            return
        if path == "/api/status":
            self.send_json_response(get_engine_status(), 200)
            return
        if path == "/health":
            self.send_json_response({"status": "ok", "service": "ness-link"}, 200)
            return
        if path not in ALLOWED_STATIC_PATHS:
            self.send_error(404, "Not Found")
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
