"""SSRF-safe URL shortener expander (t.co, bit.ly, tinyurl, etc.)."""

from urllib.parse import urljoin, urlparse

from requests import Session

from .exceptions import DirectDownloadLinkException
from .security import host_matches, validate_public_url

SHORTENER_DOMAINS = (
    "t.co",
    "bit.ly",
    "bitly.com",
    "tinyurl.com",
    "goo.gl",
    "ow.ly",
    "is.gd",
    "v.gd",
    "rebrand.ly",
    "cutt.ly",
    "rb.gy",
    "shorturl.at",
    "buff.ly",
    "lnkd.in",
    "tiny.cc",
    "s.id",
)


def is_shortener_domain(domain: str) -> bool:
    return host_matches(domain, *SHORTENER_DOMAINS)


def expand_short_url(url: str, max_hops: int = 5) -> str:
    """Resolve shortener redirects hop-by-hop while validating every hop against SSRF."""
    current = (url or "").strip()
    if "::" in current:
        # Preserve optional ::password suffix
        base, pw = current.split("::", 1)
    else:
        base, pw = current, ""

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        )
    }

    with Session() as session:
        for _ in range(max_hops):
            domain = validate_public_url(base)
            if not is_shortener_domain(domain):
                break
            try:
                resp = session.get(
                    base,
                    headers=headers,
                    allow_redirects=False,
                    timeout=8,
                    stream=True,
                )
                loc = (resp.headers.get("Location") or "").strip()
                resp.close()
            except Exception as e:
                raise DirectDownloadLinkException(
                    f"ERROR: No se pudo expandir el enlace acortado ({domain})."
                ) from e

            if not loc or resp.status_code not in (301, 302, 303, 307, 308):
                break
            next_url = urljoin(base, loc)
            validate_public_url(next_url)
            if next_url == base:
                break
            base = next_url

    return f"{base}::{pw}" if pw else base
