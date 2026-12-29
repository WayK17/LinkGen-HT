"""Public Telegram channel post extractor (t.me/channel/123) without login or API keys."""

from html import unescape
from re import IGNORECASE, DOTALL, findall, search
from urllib.parse import urlparse

from requests import Session

from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename

_TG_POST_RE = r"^/(?:s/)?([A-Za-z0-9_]{3,})/(\d+)/?$"


def _parse_tg_post(url: str):
    m = search(_TG_POST_RE, urlparse(url).path or "")
    if not m:
        return None, None
    return m.group(1), m.group(2)


def extract_telegram_from_html(html: str, channel: str = "telegram", post_id: str = "post") -> dict | None:
    """Extract videos, photos, thumbnails, and caption from Telegram's public `?embed=1` HTML."""
    if not html:
        return None

    # Caption / title
    caption = ""
    if tm := search(r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', html, IGNORECASE | DOTALL):
        # Strip HTML tags from caption
        text_only = search(r".*", tm.group(1), DOTALL).group(0)
        from re import sub as re_sub
        caption = unescape(re_sub(r"<[^>]+>", " ", text_only)).strip()
    title = caption or f"{channel}_{post_id}"

    # Video URLs (<video ... src="https://...">)
    videos = []
    for v in findall(r'<video[^>]+src=["\'](https?://[^"\']+)["\']', html, IGNORECASE):
        u = unescape(v).strip()
        if u not in videos:
            videos.append(u)

    # Video thumbnails
    vthumbs = []
    for t in findall(r'tgme_widget_message_video_thumb[^>]+background-image:url\(["\']?(https?://[^"\'\)]+)["\']?\)', html, IGNORECASE):
        u = unescape(t).strip()
        if u not in vthumbs:
            vthumbs.append(u)

    # Photo URLs (tgme_widget_message_photo_wrap ... background-image:url('...'))
    photos = []
    for p in findall(r'tgme_widget_message_photo_wrap[^>]+background-image:url\(["\']?(https?://[^"\'\)]+)["\']?\)', html, IGNORECASE):
        u = unescape(p).strip()
        if u not in photos:
            photos.append(u)

    total = len(videos) + len(photos)
    if total == 0:
        return None

    if len(videos) == 1 and not photos:
        res = {
            "url": videos[0],
            "filename": clean_filename(title, f"{channel}_{post_id}", "mp4"),
        }
        if vthumbs:
            res["thumbnail"] = vthumbs[0]
        return res

    if len(photos) == 1 and not videos:
        return {
            "url": photos[0],
            "filename": clean_filename(title, f"{channel}_{post_id}", "jpg"),
            "thumbnail": photos[0],
        }

    contents = []
    for idx, v in enumerate(videos, start=1):
        contents.append(
            {
                "filename": clean_filename(f"{channel}_{post_id}_video_{idx}", f"video_{idx}", "mp4"),
                "path": "",
                "url": v,
                "thumbnail": vthumbs[idx - 1] if idx - 1 < len(vthumbs) else "",
            }
        )
    for idx, p in enumerate(photos, start=1):
        contents.append(
            {
                "filename": clean_filename(f"{channel}_{post_id}_foto_{idx}", f"foto_{idx}", "jpg"),
                "path": "",
                "url": p,
                "thumbnail": p,
            }
        )

    return {
        "contents": contents,
        "title": clean_filename(title, f"Telegram_{channel}_{post_id}", "", max_len=70),
        "total_size": 0,
        "header": "",
    }


def telegram(url: str):
    """Resolve photos and videos from public Telegram channel posts (t.me/channel/123)."""
    channel, post_id = _parse_tg_post(url)
    if not channel or not post_id:
        raise DirectDownloadLinkException(
            "ERROR: Usa un enlace a una publicación pública de Telegram (ej. https://t.me/canal/123)."
        )

    embed_url = f"https://t.me/{channel}/{post_id}?embed=1&mode=tme"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    try:
        with Session() as session:
            resp = session.get(embed_url, headers=headers, timeout=12)
            if resp.status_code == 200:
                if res := extract_telegram_from_html(resp.text, channel, post_id):
                    return res
    except Exception as e:
        raise DirectDownloadLinkException(
            f"ERROR: No se pudo consultar el canal público de Telegram ({e})."
        ) from e

    raise DirectDownloadLinkException(
        "ERROR: No se encontró foto o video descargable en esa publicación de Telegram "
        "(el canal puede ser privado o el archivo supera el límite de vista previa web de Telegram)."
    )
