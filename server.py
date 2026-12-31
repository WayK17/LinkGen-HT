"""Servidor HTTP standalone de NESS Link para VPS / Docker / ejecución local."""

import http.server
import os
import sys
import threading
from re import match as re_match
from urllib.parse import parse_qs, quote, urlparse

from requests import Session

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from api.generate import handler as api_handler  # noqa: E402
from nesslink import DirectDownloadLinkException, direct_link_generator  # noqa: E402
from nesslink.security import RateLimiter, safe_get, validate_public_url  # noqa: E402
from nesslink.status import get_engine_status  # noqa: E402
from nesslink.stream_token import attach_stream_urls, verify_stream_token  # noqa: E402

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
_MAX_CONCURRENT_STREAMS = int(os.environ.get("MAX_CONCURRENT_STREAMS", "12"))
_EXTRACTION_SEMAPHORE = threading.BoundedSemaphore(_MAX_CONCURRENT_EXTRACTIONS)
_STREAM_SEMAPHORE = threading.BoundedSemaphore(_MAX_CONCURRENT_STREAMS)
_GENERATE_LIMITER = RateLimiter(
    max_requests=int(os.environ.get("RATE_LIMIT_PER_MIN", "30")),
    window_seconds=60,
)
_RANGE_RE = r"^bytes=\d*-\d*$"
_CSP_HEADER = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; img-src 'self' https: data: blob:; "
    "media-src 'self' https: blob:; connect-src 'self' https:; manifest-src 'self'; "
    "worker-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; object-src 'none'"
)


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
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Content-Security-Policy", _CSP_HEADER)
        super().end_headers()

    def list_directory(self, path):
        self.send_error(404, "Not Found")
        return None

    def _client_ip(self) -> str:
        xff = (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
        return xff or (self.client_address[0] if self.client_address else "unknown")

    def do_OPTIONS(self):
        api_handler.do_OPTIONS(self)

    def _handle_generate(self):
        try:
            query_components = parse_qs(urlparse(self.path).query)
            url_to_process = query_components.get("url", [None])[0]
            if not url_to_process:
                self.send_json_response(
                    {"error": "Parámetro 'url' no encontrado."}, 400
                )
                return
            result = direct_link_generator(url_to_process)
            if isinstance(result, dict):
                result = attach_stream_urls(result)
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

    def _handle_stream(self):
        token = parse_qs(urlparse(self.path).query).get("t", [None])[0]
        payload = verify_stream_token(token or "")
        if not payload:
            self.send_json_response({"error": "Token de descarga inválido o expirado."}, 403)
            return

        target_url = payload["u"]
        filename = payload.get("f") or "archivo"
        try:
            validate_public_url(target_url)
        except DirectDownloadLinkException as e:
            self.send_json_response({"error": str(e)}, 403)
            return

        req_headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            )
        }
        rng = (self.headers.get("Range") or "").strip()
        if rng and re_match(_RANGE_RE, rng):
            req_headers["Range"] = rng

        try:
            with Session() as session:
                with safe_get(
                    session,
                    target_url,
                    max_redirects=5,
                    headers=req_headers,
                    timeout=(8, 60),
                ) as upstream:
                    self.send_response(upstream.status_code)
                    ct = upstream.headers.get("Content-Type") or "application/octet-stream"
                    self.send_header("Content-Type", ct)
                    if cl := upstream.headers.get("Content-Length"):
                        self.send_header("Content-Length", cl)
                    if cr := upstream.headers.get("Content-Range"):
                        self.send_header("Content-Range", cr)
                    self.send_header("Accept-Ranges", upstream.headers.get("Accept-Ranges", "bytes"))
                    ascii_name = filename.encode("ascii", "ignore").decode("ascii").replace('"', "") or "archivo"
                    self.send_header(
                        "Content-Disposition",
                        f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}",
                    )
                    self.end_headers()
                    for chunk in upstream.iter_content(chunk_size=65536):
                        if chunk:
                            self.wfile.write(chunk)
        except DirectDownloadLinkException as e:
            self.send_json_response({"error": str(e)}, 403)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            print(f"[NESS Link] Stream error: {e}", file=sys.stderr, flush=True)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/generate":
            if not _GENERATE_LIMITER.allow(self._client_ip()):
                self.send_json_response(
                    {"error": "Demasiadas solicitudes desde tu IP. Espera un minuto."},
                    429,
                )
                return
            if not _EXTRACTION_SEMAPHORE.acquire(blocking=False):
                self.send_json_response(
                    {"error": "Servidor ocupado, intenta de nuevo en unos segundos."},
                    429,
                )
                return
            try:
                self._handle_generate()
            finally:
                _EXTRACTION_SEMAPHORE.release()
            return
        if path == "/api/stream":
            if not _STREAM_SEMAPHORE.acquire(blocking=False):
                self.send_json_response(
                    {"error": "Demasiadas descargas simultáneas. Intenta en unos segundos."},
                    429,
                )
                return
            try:
                self._handle_stream()
            finally:
                _STREAM_SEMAPHORE.release()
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
    if not os.environ.get("STREAM_SECRET"):
        print(
            "[NESS Link] WARNING: STREAM_SECRET is not set; using ephemeral per-process secret.",
            file=sys.stderr,
            flush=True,
        )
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
