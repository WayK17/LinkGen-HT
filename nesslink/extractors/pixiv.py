"""Pixiv extractor for illustrations, multi-page manga carousels, and Ugoira."""

import os
from re import search
from urllib.parse import parse_qs, urlparse

from requests import Session

from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename


def extract_pixiv_id(url: str) -> str | None:
    """Extract numeric Pixiv artwork ID from /artworks/<id>, /i/<id>, or ?illust_id=<id>."""
    parsed = urlparse(url)
    path = parsed.path or ""
    if m := search(r"/(?:artworks|i)/(\d+)", path):
        return m.group(1)
    qs = parse_qs(parsed.query)
    if ids := qs.get("illust_id"):
        if ids[0].isdigit():
            return ids[0]
    return None


def _to_public_pximg(url: str) -> str:
    """Rewrite i.pximg.net to i.pixiv.re so browsers can download/preview without Referer 403."""
    if not url:
        return ""
    if url.startswith("https://i.pximg.net/"):
        return "https://i.pixiv.re/" + url[len("https://i.pximg.net/"):]
    return url


def _ext_from_url(url: str, default: str = "jpg") -> str:
    low = (url or "").lower().split("?", 1)[0]
    for ext in ("png", "gif", "webp", "zip", "jpg", "jpeg"):
        if low.endswith(f".{ext}"):
            return "jpg" if ext == "jpeg" else ext
    return default


def build_pixiv_response(body: dict, pages: list | None = None, ugoira_meta: dict | None = None) -> dict | None:
    """Build a NESS Link response from Pixiv AJAX illust + optional pages/ugoira payloads."""
    if not isinstance(body, dict):
        return None

    illust_id = str(body.get("illustId") or body.get("id") or "pixiv")
    raw_title = (body.get("illustTitle") or body.get("title") or "").strip()
    artist = (body.get("userName") or "").strip()
    title = f"{artist} - {raw_title}" if artist and raw_title else (raw_title or f"pixiv_{illust_id}")

    urls = body.get("urls") or {}
    thumb_url = _to_public_pximg(str(urls.get("regular") or urls.get("small") or urls.get("original") or ""))

    # 1. Ugoira (animated zip)
    if body.get("illustType") == 2 and isinstance(ugoira_meta, dict):
        zip_src = _to_public_pximg(str(ugoira_meta.get("originalSrc") or ugoira_meta.get("src") or ""))
        if zip_src.startswith(("http://", "https://")):
            res = {
                "url": zip_src,
                "filename": clean_filename(title, f"pixiv_{illust_id}_ugoira", "zip"),
            }
            if thumb_url.startswith(("http://", "https://")):
                res["thumbnail"] = thumb_url
            return res

    # 2. Multi-page artwork / manga carousel
    if isinstance(pages, list) and len(pages) > 1:
        contents = []
        for idx, page in enumerate(pages, start=1):
            p_urls = (page or {}).get("urls") or {}
            orig = _to_public_pximg(str(p_urls.get("original") or p_urls.get("regular") or ""))
            if not orig.startswith(("http://", "https://")):
                continue
            p_thumb = _to_public_pximg(str(p_urls.get("small") or p_urls.get("regular") or orig))
            ext = _ext_from_url(orig)
            contents.append(
                {
                    "filename": clean_filename(f"{title}_p{idx:02d}", f"pixiv_{illust_id}_p{idx:02d}", ext),
                    "path": "",
                    "url": orig,
                    "thumbnail": p_thumb,
                }
            )
        if contents:
            return {
                "contents": contents,
                "title": clean_filename(title, f"Pixiv_{illust_id}", "", max_len=70),
                "total_size": 0,
                "header": "",
            }

    # 3. Single illustration
    orig = _to_public_pximg(str(urls.get("original") or urls.get("regular") or ""))
    if not orig.startswith(("http://", "https://")):
        return None
    ext = _ext_from_url(orig)
    res = {
        "url": orig,
        "filename": clean_filename(title, f"pixiv_{illust_id}", ext),
        "thumbnail": thumb_url if thumb_url.startswith(("http://", "https://")) else orig,
    }
    return res


def pixiv(url: str):
    """Resolve Pixiv illustrations, multi-page manga albums, and Ugoira."""
    illust_id = extract_pixiv_id(url)
    if not illust_id:
        raise DirectDownloadLinkException(
            "ERROR: Enlace de Pixiv no reconocido (usa https://www.pixiv.net/artworks/ID)."
        )

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.pixiv.net/",
        "Accept": "application/json",
    }
    phpsessid = os.environ.get("PIXIV_PHPSESSID", "").strip()
    if phpsessid:
        headers["Cookie"] = f"PHPSESSID={phpsessid}"

    try:
        with Session() as session:
            resp = session.get(
                f"https://www.pixiv.net/ajax/illust/{illust_id}",
                headers=headers,
                timeout=12,
            )
            if resp.status_code != 200:
                raise DirectDownloadLinkException(
                    f"ERROR: Pixiv devolvió HTTP {resp.status_code} para esta publicación."
                )
            payload = resp.json()
            if payload.get("error"):
                msg = payload.get("message") or "Ilustración no disponible"
                raise DirectDownloadLinkException(f"ERROR: Pixiv ({msg}).")

            body = payload.get("body") or {}
            pages = None
            ugoira_meta = None

            if body.get("illustType") == 2:
                r_ug = session.get(
                    f"https://www.pixiv.net/ajax/illust/{illust_id}/ugoira_meta",
                    headers=headers,
                    timeout=10,
                )
                if r_ug.status_code == 200 and not r_ug.json().get("error"):
                    ugoira_meta = r_ug.json().get("body")
            elif int(body.get("pageCount") or 1) > 1:
                r_pg = session.get(
                    f"https://www.pixiv.net/ajax/illust/{illust_id}/pages",
                    headers=headers,
                    timeout=10,
                )
                if r_pg.status_code == 200 and not r_pg.json().get("error"):
                    pages = r_pg.json().get("body")

            if res := build_pixiv_response(body, pages=pages, ugoira_meta=ugoira_meta):
                return res
    except DirectDownloadLinkException:
        raise
    except Exception as e:
        raise DirectDownloadLinkException(
            f"ERROR: No se pudo extraer la obra de Pixiv ({e})."
        ) from e

    raise DirectDownloadLinkException(
        "ERROR: Esta obra de Pixiv requiere sesión (R-18 o restringida; configura PIXIV_PHPSESSID en tu servidor)."
    )
