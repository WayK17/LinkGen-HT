"""Imgur single image, GIF/MP4, album, and gallery carousel extractor."""

import json
from html import unescape
from re import IGNORECASE, search
from urllib.parse import urlparse

from requests import Session

from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename

# Imgur's public web frontend client ID used by imgur.com itself
_IMGUR_PUBLIC_CLIENT_ID = "546c25a59c58ad7"


def _parse_imgur_target(url: str):
    """Return (kind, item_id) where kind is 'album', 'gallery', 'image', or 'direct'."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").strip("/")

    if host == "i.imgur.com":
        return "direct", path

    if m := search(r"^a/([A-Za-z0-9]+)", path):
        return "album", m.group(1)
    if m := search(r"^gallery/(?:[^/]+-)?([A-Za-z0-9]+)$", path):
        return "gallery", m.group(1)
    if m := search(r"^gallery/([A-Za-z0-9]+)", path):
        return "gallery", m.group(1)
    if m := search(r"^([A-Za-z0-9]{5,10})(?:\.[a-z0-9]+)?$", path, IGNORECASE):
        return "image", m.group(1)
    return None, None


def build_imgur_post_response(post: dict, fallback_id: str = "imgur") -> dict | None:
    """Convert an Imgur post/album JSON dict into NESS Link single or carousel format."""
    if not isinstance(post, dict):
        return None
    title = (post.get("title") or "").strip() or f"imgur_{fallback_id}"
    media_list = post.get("media") or post.get("images") or []
    if not media_list and post.get("url"):
        media_list = [post]

    items = []
    for idx, m in enumerate(media_list, start=1):
        if not isinstance(m, dict):
            continue
        m_url = str(m.get("url") or m.get("link") or "").strip()
        if not m_url.startswith(("http://", "https://")):
            continue
        if m_url.lower().endswith(".gifv"):
            m_url = m_url[:-5] + ".mp4"
        mime = str(m.get("mime_type") or m.get("type") or "").lower()
        ext = (
            "mp4"
            if ("mp4" in mime or m_url.lower().endswith(".mp4"))
            else "gif"
            if ("gif" in mime or m_url.lower().endswith(".gif"))
            else "png"
            if ("png" in mime or m_url.lower().endswith(".png"))
            else "webp"
            if ("webp" in mime or m_url.lower().endswith(".webp"))
            else "jpg"
        )
        m_id = str(m.get("id") or f"{fallback_id}_{idx}")
        thumb = ""
        if ext != "mp4":
            thumb = m_url
        elif m_id:
            thumb = f"https://i.imgur.com/{m_id}h.jpg"
        items.append(
            {
                "url": m_url,
                "ext": ext,
                "filename": clean_filename(
                    m.get("title") or f"{title}_{idx}" if len(media_list) > 1 else title,
                    f"imgur_{m_id}",
                    ext,
                ),
                "thumbnail": thumb,
            }
        )

    if not items:
        return None

    if len(items) == 1:
        it = items[0]
        res = {"url": it["url"], "filename": it["filename"]}
        if it["thumbnail"]:
            res["thumbnail"] = it["thumbnail"]
        return res

    return {
        "contents": [
            {
                "filename": it["filename"],
                "path": "",
                "url": it["url"],
                "thumbnail": it["thumbnail"],
            }
            for it in items
        ],
        "title": clean_filename(title, f"Imgur_{fallback_id}", "", max_len=70),
        "total_size": 0,
        "header": "",
    }


def extract_imgur_from_html(html: str, fallback_id: str = "imgur") -> dict | None:
    """Fallback parser for `window.postDataJSON` or OG meta tags in Imgur HTML."""
    if not html:
        return None
    if m := search(r'window\.postDataJSON\s*=\s*"((?:\\.|[^"\\])+)"', html):
        try:
            raw_json = json.loads(f'"{m.group(1)}"')
            post = json.loads(raw_json)
            if res := build_imgur_post_response(post, fallback_id):
                return res
        except Exception:
            pass
    if m := search(r'<meta[^>]+property=["\']og:video(?::secure_url)?["\'][^>]+content=["\'](https?://[^"\']+\.mp4[^"\']*)["\']', html, IGNORECASE):
        vurl = unescape(m.group(1))
        return {"url": vurl, "filename": clean_filename(f"imgur_{fallback_id}", "imgur", "mp4")}
    if m := search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\'](https?://i\.imgur\.com/[^"\']+)["\']', html, IGNORECASE):
        iurl = unescape(m.group(1)).split("?", 1)[0]
        ext = "png" if iurl.lower().endswith(".png") else "gif" if iurl.lower().endswith(".gif") else "jpg"
        return {"url": iurl, "filename": clean_filename(f"imgur_{fallback_id}", "imgur", ext), "thumbnail": iurl}
    return None


def imgur(url: str):
    """Resolve Imgur images, GIF/MP4 clips, albums, and gallery carousels."""
    kind, item_id = _parse_imgur_target(url)
    if not kind or not item_id:
        raise DirectDownloadLinkException("ERROR: Enlace de Imgur no reconocido.")

    if kind == "direct":
        clean_url = url.split("?", 1)[0]
        if clean_url.lower().endswith(".gifv"):
            clean_url = clean_url[:-5] + ".mp4"
        fname = clean_url.rsplit("/", 1)[-1] or "imgur_file"
        res = {"url": clean_url, "filename": fname}
        if not clean_url.lower().endswith(".mp4"):
            res["thumbnail"] = clean_url
        return res

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json",
    }

    endpoints = (
        [f"https://api.imgur.com/post/v1/albums/{item_id}?client_id={_IMGUR_PUBLIC_CLIENT_ID}&include=media,adconfig,account"]
        if kind in ("album", "gallery")
        else [
            f"https://api.imgur.com/post/v1/media/{item_id}?client_id={_IMGUR_PUBLIC_CLIENT_ID}&include=media",
            f"https://api.imgur.com/post/v1/albums/{item_id}?client_id={_IMGUR_PUBLIC_CLIENT_ID}&include=media",
        ]
    )

    with Session() as session:
        for ep in endpoints:
            try:
                resp = session.get(ep, headers=headers, timeout=10)
                if resp.status_code == 200:
                    if res := build_imgur_post_response(resp.json(), item_id):
                        return res
            except Exception:
                continue

        # Fallback: page HTML
        try:
            resp = session.get(url, headers={**headers, "Accept": "text/html"}, timeout=10)
            if resp.status_code == 200:
                if res := extract_imgur_from_html(resp.text, item_id):
                    return res
        except Exception:
            pass

    raise DirectDownloadLinkException(
        "ERROR: No se pudo extraer el contenido de Imgur (puede haber sido eliminado o no ser público)."
    )
