"""Reddit video, image, and gallery carousel extractor via public .json endpoint + yt-dlp fallback."""

from html import unescape
from urllib.parse import urlparse, urlunparse

from requests import Session

from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename
from .ytdlp import ytdlp_extract


def build_reddit_json_response(payload) -> dict | None:
    """Extract video, image, or gallery carousel from Reddit's public post `.json` payload."""
    if not isinstance(payload, list) or not payload:
        return None
    children = (((payload[0] or {}).get("data") or {}).get("children")) or []
    if not children:
        return None
    post = (children[0] or {}).get("data") or {}
    if not isinstance(post, dict):
        return None

    # Follow crosspost parent if original post holds the media
    if post.get("crosspost_parent_list") and isinstance(post["crosspost_parent_list"], list):
        parent = post["crosspost_parent_list"][0]
        if isinstance(parent, dict) and (parent.get("is_video") or parent.get("is_gallery") or parent.get("secure_media")):
            post = parent

    title = (post.get("title") or "").strip() or "reddit_media"
    post_id = str(post.get("id") or "reddit")

    # 1. Multi-image gallery carousel
    if post.get("is_gallery") and isinstance(post.get("gallery_data"), dict):
        items = (post["gallery_data"].get("items")) or []
        meta = post.get("media_metadata") or {}
        contents = []
        for idx, it in enumerate(items, start=1):
            mid = (it or {}).get("media_id")
            m = meta.get(mid) or {}
            src = m.get("s") or {}
            u = unescape(str(src.get("u") or src.get("gif") or src.get("mp4") or "")).strip()
            if not u.startswith(("http://", "https://")):
                continue
            mime = str(m.get("m") or "image/jpeg").lower()
            ext = "mp4" if "mp4" in mime else "gif" if "gif" in mime else "png" if "png" in mime else "webp" if "webp" in mime else "jpg"
            contents.append(
                {
                    "filename": clean_filename(f"reddit_{post_id}_{idx}", f"slide_{idx}", ext),
                    "path": "",
                    "url": u,
                    "thumbnail": u if ext != "mp4" else "",
                }
            )
        if contents:
            return {
                "contents": contents,
                "title": clean_filename(title, f"Reddit_{post_id}", "", max_len=70),
                "total_size": 0,
                "header": "",
            }

    # 2. Reddit hosted video (v.redd.it)
    sec_media = post.get("secure_media") or post.get("media") or {}
    rv = sec_media.get("reddit_video") if isinstance(sec_media, dict) else None
    if isinstance(rv, dict):
        fb_url = unescape(str(rv.get("fallback_url") or "")).strip()
        if fb_url.startswith(("http://", "https://")):
            height = rv.get("height")
            lbl = f"{height}p MP4 (Sin audio)" if height else "Video MP4 (Sin audio)"
            choices = [
                {
                    "label": lbl,
                    "url": fb_url,
                    "ext": "mp4",
                    "size": 0,
                    "direct": True,
                    "hls": False,
                    "kind": "video_only",
                    "codec": "H.264",
                }
            ]
            hls_url = unescape(str(rv.get("hls_url") or "")).strip()
            if hls_url.startswith(("http://", "https://")):
                choices.append(
                    {
                        "label": "Video + Audio (HLS)",
                        "url": hls_url,
                        "ext": "m3u8",
                        "size": 0,
                        "direct": False,
                        "hls": True,
                        "kind": "video",
                        "codec": "",
                    }
                )
            res = {
                "url": choices[0]["url"],
                "filename": clean_filename(title, f"reddit_{post_id}", "mp4"),
            }
            if len(choices) > 1:
                res["formats"] = choices
            thumb = str(post.get("thumbnail") or "")
            if thumb.startswith(("http://", "https://")):
                res["thumbnail"] = thumb
            if rv.get("duration"):
                try:
                    res["duration"] = int(rv["duration"])
                except (ValueError, TypeError):
                    pass
            return res

    # 3. Direct image / GIF post (i.redd.it, i.imgur.com, etc.)
    dest = unescape(str(post.get("url_overridden_by_dest") or post.get("url") or "")).strip()
    if dest.startswith(("http://", "https://")):
        low = dest.lower().split("?", 1)[0]
        for ext in (".mp4", ".gif", ".png", ".webp", ".jpg", ".jpeg"):
            if low.endswith(ext):
                clean_ext = "jpg" if ext == ".jpeg" else ext.lstrip(".")
                return {
                    "url": dest,
                    "filename": clean_filename(title, f"reddit_{post_id}", clean_ext),
                    "thumbnail": dest if clean_ext != "mp4" else "",
                }

    return None


def reddit(url: str):
    """Resolve public Reddit videos, images, and gallery carousels without cookies."""
    headers = {
        "User-Agent": "NESS-Link/1.0 (+https://github.com/WayK17/LinkGen-HT)",
        "Accept": "application/json",
    }

    try:
        with Session() as session:
            # Resolve short links (redd.it / /s/...) first
            target = url
            parsed = urlparse(url)
            if parsed.hostname and ("redd.it" in parsed.hostname or "/s/" in parsed.path):
                r_head = session.get(url, headers={"User-Agent": headers["User-Agent"]}, timeout=10, allow_redirects=True)
                target = r_head.url

            tp = urlparse(target)
            clean_path = tp.path.rstrip("/")
            if not clean_path.endswith(".json"):
                clean_path += ".json"
            json_url = urlunparse(("https", "www.reddit.com", clean_path, "", "raw_json=1", ""))

            resp = session.get(json_url, headers=headers, timeout=12)
            if resp.status_code == 200:
                if res := build_reddit_json_response(resp.json()):
                    return res
    except Exception:
        pass

    try:
        if yt_res := ytdlp_extract(url):
            return yt_res
    except DirectDownloadLinkException:
        pass

    raise DirectDownloadLinkException(
        "ERROR: No se pudo extraer el contenido de Reddit (puede requerir sesión o no tener fotos/videos)."
    )
