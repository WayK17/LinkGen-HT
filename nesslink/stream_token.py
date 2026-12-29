"""HMAC-SHA256 signed tokens for the standalone /api/stream proxy endpoint."""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from urllib.parse import quote

from .security import clean_filename

_SECRET_BYTES = (
    os.environ.get("STREAM_SECRET", "").encode("utf-8")
    or secrets.token_bytes(32)
)

DEFAULT_STREAM_TTL = 1800  # 30 minutes


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def sign_stream_token(url: str, filename: str = "archivo", ttl: int = DEFAULT_STREAM_TTL) -> str:
    """Create a signed token encoding `url`, `filename`, and expiration timestamp."""
    payload = {
        "u": url,
        "f": clean_filename(filename, "archivo", ""),
        "e": int(time.time()) + max(30, int(ttl)),
    }
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    body = _b64url_encode(raw)
    sig = hmac.new(_SECRET_BYTES, body.encode("ascii"), hashlib.sha256).digest()
    return f"{body}.{_b64url_encode(sig)}"


def verify_stream_token(token: str) -> dict | None:
    """Verify signature and expiration; return payload dict or None if invalid/expired."""
    if not token or "." not in token:
        return None
    try:
        body, sig_b64 = token.split(".", 1)
        expected = hmac.new(_SECRET_BYTES, body.encode("ascii"), hashlib.sha256).digest()
        provided = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected, provided):
            return None
        payload = json.loads(_b64url_decode(body).decode("utf-8"))
        if int(payload.get("e", 0)) < int(time.time()):
            return None
        if not str(payload.get("u") or "").startswith(("http://", "https://")):
            return None
        return payload
    except Exception:
        return None


def attach_stream_urls(result):
    """Attach `/api/stream?t=...` URLs to a result dict when running on server.py."""
    if not isinstance(result, dict) or result.get("external_only"):
        return result

    if isinstance(result.get("url"), str) and result["url"].startswith(("http://", "https://")):
        fname = result.get("filename") or "archivo"
        tok = sign_stream_token(result["url"], fname)
        result["stream_url"] = f"/api/stream?t={quote(tok, safe='')}"

    if isinstance(result.get("formats"), list):
        base_fname = result.get("filename") or "archivo"
        for fmt in result["formats"]:
            if (
                isinstance(fmt, dict)
                and not fmt.get("hls")
                and str(fmt.get("url") or "").startswith(("http://", "https://"))
            ):
                ext = fmt.get("ext") or "mp4"
                f_name = clean_filename(base_fname.rsplit(".", 1)[0], "archivo", ext)
                tok = sign_stream_token(fmt["url"], f_name)
                fmt["stream_url"] = f"/api/stream?t={quote(tok, safe='')}"
    return result
