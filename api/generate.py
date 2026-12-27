"""Thin Vercel Serverless Function adapter for NESS Link (/api/generate)."""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

# Ensure repository root is importable on Vercel and local runs
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from nesslink import DirectDownloadLinkException, direct_link_generator  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            query_components = parse_qs(urlparse(self.path).query)
            url_to_process = query_components.get("url", [None])[0]

            if not url_to_process:
                self.send_json_response(
                    {"error": "Parámetro 'url' no encontrado."}, 400
                )
                return

            result = direct_link_generator(url_to_process)
            self.send_json_response(result, 200)

        except DirectDownloadLinkException as e:
            self.send_json_response({"error": str(e)}, 400)

        except Exception as e:
            print(
                f"[NESS Link] Unhandled error ({type(e).__name__}): {e}",
                file=sys.stderr,
                flush=True,
            )
            self.send_json_response(
                {"error": "Error interno del servidor al procesar el enlace."},
                500,
            )

    def send_json_response(self, data, status_code):
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(
            json.dumps(data, default=str, ensure_ascii=False).encode("utf-8")
        )

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
