"""Shared URL validation (SSRF guard), safe HTTP fetch, rate limiting, domain matching, and filename sanitization."""

import ipaddress
import socket
import threading
import time
import unicodedata
from collections import deque
from re import sub as re_sub
from urllib.parse import urljoin, urlparse

from .exceptions import DirectDownloadLinkException

MAX_URL_LENGTH = 2048
MAX_HTML_BYTES = 2 * 1024 * 1024  # 2 MB cap for HTML/JSON scraping responses

_BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "ip6-localhost",
        "ip6-loopback",
        "metadata.google.internal",
        "metadata",
    }
)


def host_matches(domain: str, *targets: str) -> bool:
    """Return True if `domain` equals or is a subdomain of any target host."""
    d = (domain or "").lower().rstrip(".")
    if not d:
        return False
    for t in targets:
        t_clean = t.lower().rstrip(".")
        if d == t_clean or d.endswith("." + t_clean):
            return True
    return False


def _is_public_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return (
        ip.is_global
        and not ip.is_private
        and not ip.is_loopback
        and not ip.is_link_local
        and not ip.is_multicast
        and not ip.is_reserved
        and not ip.is_unspecified
    )


def validate_public_url(url: str) -> str:
    """Validate that `url` is a public http(s) URL (fail-closed SSRF protection)."""
    if not url or len(url) > MAX_URL_LENGTH:
        raise DirectDownloadLinkException("ERROR: URL inválida o demasiado larga.")

    # Strip optional ::password suffix consistently (last :: if present)
    raw_url = url.rsplit("::", 1)[0].strip() if "::" in url else url.strip()
    parsed = urlparse(raw_url)
    if parsed.scheme not in ("http", "https"):
        raise DirectDownloadLinkException(
            "ERROR: Solo se admiten enlaces http:// o https://."
        )

    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise DirectDownloadLinkException("ERROR: URL inválida.")

    if (
        host in _BLOCKED_HOSTNAMES
        or host.endswith(".local")
        or host.endswith(".internal")
        or host.endswith(".localhost")
    ):
        raise DirectDownloadLinkException(
            "ERROR: Enlace no permitido (host privado o interno)."
        )

    if parsed.port is not None and parsed.port not in (80, 443):
        raise DirectDownloadLinkException(
            "ERROR: Puerto no permitido en el enlace."
        )

    # Check if hostname is a literal IP
    try:
        ipaddress.ip_address(host)
        if not _is_public_ip(host):
            raise DirectDownloadLinkException(
                "ERROR: Dirección IP privada o reservada no permitida."
            )
        return host
    except ValueError:
        pass

    # Fail closed on DNS errors or private/non-global resolved IPs
    try:
        infos = socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)
    except socket.gaierror as e:
        raise DirectDownloadLinkException(
            "ERROR: No se pudo resolver el dominio del enlace."
        ) from e

    if not infos:
        raise DirectDownloadLinkException("ERROR: Dominio sin direcciones válidas.")

    for info in infos:
        ip_str = info[4][0]
        if not _is_public_ip(ip_str):
            raise DirectDownloadLinkException(
                "ERROR: El dominio apunta a una dirección IP privada o interna no permitida."
            )

    return host


def safe_get(session, url: str, max_redirects: int = 5, timeout=(5, 12), **kwargs):
    """Perform a GET validating every redirect hop against SSRF (returns open streamed Response)."""
    current = url
    kwargs.pop("allow_redirects", None)
    kwargs.setdefault("stream", True)

    for _ in range(max_redirects + 1):
        validate_public_url(current)
        resp = session.get(current, allow_redirects=False, timeout=timeout, **kwargs)
        if resp.status_code in (301, 302, 303, 307, 308):
            loc = (resp.headers.get("Location") or "").strip()
            resp.close()
            if not loc:
                return resp
            current = urljoin(current, loc)
            continue
        return resp

    raise DirectDownloadLinkException("ERROR: Demasiadas redirecciones en el enlace.")


def read_bounded_text(resp, max_bytes: int = MAX_HTML_BYTES) -> str:
    """Read at most `max_bytes` from a streamed requests.Response to prevent OOM DoS."""
    chunks = []
    total = 0
    try:
        for chunk in resp.iter_content(chunk_size=16384):
            if not chunk:
                continue
            total += len(chunk)
            if total > max_bytes:
                chunks.append(chunk[: max_bytes - (total - len(chunk))])
                break
            chunks.append(chunk)
    finally:
        resp.close()
    raw = b"".join(chunks)
    enc = resp.encoding or "utf-8"
    return raw.decode(enc, errors="replace")


class RateLimiter:
    """Thread-safe per-IP sliding-window rate limiter."""

    def __init__(self, max_requests: int = 25, window_seconds: int = 60, max_keys: int = 4096):
        self.max_requests = max(1, int(max_requests))
        self.window_seconds = max(1, int(window_seconds))
        self.max_keys = max_keys
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            if len(self._buckets) > self.max_keys:
                # Evict stale keys
                stale = [k for k, dq in self._buckets.items() if not dq or dq[-1] < cutoff]
                for k in stale:
                    self._buckets.pop(k, None)
            dq = self._buckets.get(key)
            if dq is None:
                dq = deque()
                self._buckets[key] = dq
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= self.max_requests:
                return False
            dq.append(now)
            return True


def clean_filename(title: str, fallback: str = "archivo", ext: str = "mp4", max_len: int = 90) -> str:
    """Sanitize a media title into a safe cross-platform filename."""
    text = unicodedata.normalize("NFC", str(title or "")).strip()
    text = re_sub(r'[\\/:*?"<>|\r\n\t]+', " ", text)
    text = re_sub(r"\s+", " ", text).strip(" .")
    if len(text) > max_len:
        text = text[:max_len].rstrip(" .")
    base = text or fallback
    ext_clean = (ext or "").lstrip(".").lower()
    if not ext_clean:
        return base
    return base if base.lower().endswith(f".{ext_clean}") else f"{base}.{ext_clean}"
