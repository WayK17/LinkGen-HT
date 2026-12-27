"""Shared URL validation (SSRF guard), domain matching, and filename sanitization."""

import ipaddress
import socket
import unicodedata
from re import sub as re_sub
from urllib.parse import urlparse

from .exceptions import DirectDownloadLinkException

MAX_URL_LENGTH = 2048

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
    """Validate that `url` is a public http(s) URL (blocks SSRF to internal/private hosts)."""
    if not url or len(url) > MAX_URL_LENGTH:
        raise DirectDownloadLinkException("ERROR: URL inválida o demasiado larga.")

    # Strip optional ::password suffix before parsing host/port
    raw_url = url.split("::", 1)[0].strip()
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

    # Resolve DNS and ensure every returned address is globally routable
    try:
        infos = socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)
    except socket.gaierror:
        # Let downstream extractor handle unreachable / nonexistent domains cleanly
        return host

    for info in infos:
        ip_str = info[4][0]
        if not _is_public_ip(ip_str):
            raise DirectDownloadLinkException(
                "ERROR: El dominio apunta a una dirección IP privada o interna no permitida."
            )

    return host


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
