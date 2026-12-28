"""Facebook video & Reel direct extractor (HTML HD/SD parser + yt-dlp fallback)."""

import json
from html import unescape
from re import IGNORECASE, findall, search

from requests import Session

from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename
from .ytdlp import ytdlp_extract


def _decode_fb_url(raw: str) -> str:
    if not raw:
        return ""
    try:
        decoded = json.loads(f'"{raw}"')
    except Exception:
        decoded = raw.replace("\\/", "/")
    return unescape(decoded).strip()


def extract_facebook_from_html(html: str) -> dict | None:
    """Extract HD/SD MP4 direct URLs, title, and thumbnail from Facebook page HTML."""
    if not html:
        return None

    hd_candidates = []
    for pat in (
        r'"browser_native_hd_url"\s*:\s*"([^"]+)"',
        r'"playable_url_quality_hd"\s*:\s*"([^"]+)"',
        r'hd_src\s*:\s*"([^"]+)"',
    ):
        for m in findall(pat, html):
            u = _decode_fb_url(m)
            if u.startswith(("http://", "https://")) and u not in hd_candidates:
                hd_candidates.append(u)

    sd_candidates = []
    for pat in (
        r'"browser_native_sd_url"\s*:\s*"([^"]+)"',
        r'"playable_url"\s*:\s*"([^"]+)"',
        r'sd_src\s*:\s*"([^"]+)"',
    ):
        for m in findall(pat, html):
            u = _decode_fb_url(m)
            if u.startswith(("http://", "https://")) and u not in sd_candidates:
                sd_candidates.append(u)

    choices = []
    if hd_candidates:
        choices.append(
            {
                "label": "HD MP4",
                "url": hd_candidates[0],
                "ext": "mp4",
                "size": 0,
                "direct": True,
                "hls": False,
                "kind": "video",
                "codec": "H.264",
            }
        )
    if sd_candidates and (not hd_candidates or sd_candidates[0] != hd_candidates[0]):
        choices.append(
            {
                "label": "SD MP4",
                "url": sd_candidates[0],
                "ext": "mp4",
                "size": 0,
                "direct": True,
                "hls": False,
                "kind": "video",
                "codec": "H.264",
            }
        )

    if not choices:
        return None

    title = ""
    if tm := search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']', html, IGNORECASE):
        title = unescape(tm.group(1)).strip()
    elif tm := search(r"<title>(.*?)</title>", html, IGNORECASE):
        title = unescape(tm.group(1)).strip()
    if title.lower() in ("facebook", "watch", "log in or sign up to view"):
        title = ""

    thumb = ""
    if im := search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html, IGNORECASE):
        thumb = unescape(im.group(1)).strip()

    best = choices[0]
    res = {
        "url": best["url"],
        "filename": clean_filename(title, "facebook_video", "mp4"),
    }
    if len(choices) > 1:
        res["formats"] = choices
    if thumb.startswith(("http://", "https://")):
        res["thumbnail"] = thumb
    return res


def facebook(url: str):
    """Resolve public Facebook videos, Reels, Watch, and fb.watch links."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Sec-Fetch-Mode": "navigate",
    }

    # 1. Fast direct HTML extraction (HD + SD MP4, works for public Watch/Reels/fb.watch)
    try:
        with Session() as session:
            resp = session.get(url, headers=headers, timeout=12, allow_redirects=True)
            if resp.status_code == 200:
                parsed = extract_facebook_from_html(resp.text)
                if parsed:
                    return parsed
    except Exception:
        pass

    # 2. Fallback to yt-dlp
    try:
        if yt_res := ytdlp_extract(url):
            return yt_res
    except DirectDownloadLinkException:
        raise

    raise DirectDownloadLinkException(
        "ERROR: No se pudo extraer el video de Facebook (puede ser privado o requerir inicio de sesión)."
    )
