"""Pinterest video & original-resolution image extractor (HTML/JSON + yt-dlp fallback)."""

from html import unescape
from re import IGNORECASE, findall, search, sub

from requests import Session

from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename, read_bounded_text, safe_get
from .ytdlp import ytdlp_extract


def _to_pinimg_original(url: str) -> str:
    if "i.pinimg.com/" in url:
        return sub(r"i\.pinimg\.com/\d+x/", "i.pinimg.com/originals/", url)
    return url


def extract_pinterest_from_html(html: str) -> dict | None:
    """Extract HD MP4 video or original-resolution image from Pinterest page HTML."""
    if not html:
        return None

    title = ""
    if tm := search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']', html, IGNORECASE):
        title = unescape(tm.group(1)).strip()
    elif tm := search(r"<title>(.*?)</title>", html, IGNORECASE):
        title = unescape(tm.group(1)).strip()
    if title.lower().startswith("pinterest"):
        title = ""

    # 1. Direct MP4 videos from embedded JSON (v1.pinimg.com/videos/...mp4)
    mp4s = []
    for m in findall(r'https://v\d*\.pinimg\.com/videos/[^"\'\\<>]+\.mp4', html):
        u = unescape(m.replace("\\/", "/"))
        if u not in mp4s:
            mp4s.append(u)

    # Prefer 720p / highest resolution MP4 first
    mp4s.sort(key=lambda u: (1 if "720p" in u else 0, 1 if "expMp4" in u else 0, len(u)), reverse=True)

    # Thumbnail / image candidates
    og_img = ""
    if im := search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html, IGNORECASE):
        og_img = _to_pinimg_original(unescape(im.group(1)).strip())

    orig_imgs = []
    for m in findall(r'https://i\.pinimg\.com/originals/[^"\'\\<>]+\.(?:jpg|jpeg|png|webp|gif)', html, IGNORECASE):
        u = unescape(m.replace("\\/", "/"))
        if u not in orig_imgs:
            orig_imgs.append(u)

    if mp4s:
        choices = []
        seen = set()
        for idx, u in enumerate(mp4s[:3]):
            lbl = "720p MP4" if "720p" in u else f"Video MP4{'' if idx == 0 else f' #{idx + 1}'}"
            if lbl in seen:
                continue
            seen.add(lbl)
            choices.append(
                {
                    "label": lbl,
                    "url": u,
                    "ext": "mp4",
                    "size": 0,
                    "direct": True,
                    "hls": False,
                    "kind": "video",
                    "codec": "H.264",
                }
            )
        res = {
            "url": choices[0]["url"],
            "filename": clean_filename(title, "pinterest_video", "mp4"),
        }
        if len(choices) > 1:
            res["formats"] = choices
        thumb = orig_imgs[0] if orig_imgs else og_img
        if thumb.startswith(("http://", "https://")):
            res["thumbnail"] = thumb
        return res

    best_img = orig_imgs[0] if orig_imgs else og_img
    if best_img and best_img.startswith(("http://", "https://")):
        ext = "png" if ".png" in best_img.lower() else "webp" if ".webp" in best_img.lower() else "gif" if ".gif" in best_img.lower() else "jpg"
        return {
            "url": best_img,
            "filename": clean_filename(title, "pinterest_image", ext),
            "thumbnail": best_img,
        }
    return None


def pinterest(url: str):
    """Resolve Pinterest pins (videos, GIFs, original-resolution images) including pin.it short links."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    try:
        with Session() as session:
            resp = safe_get(session, url, headers=headers, timeout=(5, 12))
            if resp.status_code == 200:
                html_text = read_bounded_text(resp)
                if parsed := extract_pinterest_from_html(html_text):
                    return parsed
            else:
                resp.close()
    except DirectDownloadLinkException:
        raise
    except Exception:
        pass

    try:
        if yt_res := ytdlp_extract(url):
            return yt_res
    except DirectDownloadLinkException:
        pass

    raise DirectDownloadLinkException(
        "ERROR: No se pudo extraer el contenido de Pinterest."
    )
