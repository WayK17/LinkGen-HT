"""Threads (threads.net / threads.com) video, photo, and carousel extractor."""

import html as html_lib
import json
from html.parser import HTMLParser
from re import compile as re_compile
from urllib.parse import urljoin, urlsplit, urlunsplit

from requests import Session

from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename, host_matches, read_bounded_text, safe_get
from .ytdlp import ytdlp_extract

_THREADS_HOSTS = ("threads.com", "threads.net")
_MEDIA_HOST_SUFFIXES = ("fbcdn.net", "cdninstagram.com", "threads.com", "threads.net")
_POST_PATHS = (
    re_compile(r"/@[^/]+/post/([A-Za-z0-9_-]+)(?:/|$)"),
    re_compile(r"/t/([A-Za-z0-9_-]+)(?:/|$)"),
)
_SHARE_PATH = re_compile(r"/share/([A-Za-z0-9_-]+)(?:/|$)")


class _ThreadsPageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.json_scripts: list[str] = []
        self.meta: dict[str, str] = {}
        self._parts: list[str] = []
        self._capture = False

    def handle_starttag(self, tag: str, attrs) -> None:
        values = {k.lower(): v or "" for k, v in attrs}
        if tag == "meta":
            key = values.get("property") or values.get("name")
            content = values.get("content")
            if key and content:
                self.meta[key.lower()] = content
        elif tag == "script":
            self._capture = (
                values.get("type", "").lower() == "application/json"
                or "data-sjs" in values
            )
            self._parts = []

    def handle_data(self, data: str) -> None:
        if self._capture:
            self._parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._capture:
            self.json_scripts.append("".join(self._parts))
            self._parts = []
            self._capture = False


def _post_id_from_path(path: str) -> str:
    for pat in _POST_PATHS:
        if m := pat.search(path or ""):
            return m.group(1)
    return ""


def _clean_media_url(value, base_url: str) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    cleaned = html_lib.unescape(value.strip()).replace("\\/", "/")
    try:
        absolute = urljoin(base_url, cleaned)
        parsed = urlsplit(absolute)
    except ValueError:
        return None
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host_matches(host, *_MEDIA_HOST_SUFFIXES):
        return None
    return absolute


def _walk_dicts(value, max_nodes: int = 5000):
    stack = [value]
    seen = 0
    while stack and seen < max_nodes:
        cur = stack.pop()
        seen += 1
        if isinstance(cur, dict):
            yield cur
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)
        elif isinstance(cur, str) and len(cur) <= 500_000 and cur.lstrip().startswith(("{", "[")):
            try:
                stack.append(json.loads(cur))
            except (json.JSONDecodeError, RecursionError):
                continue


def _best_video_choices(media: dict, base_url: str) -> list[dict]:
    choices = []
    seen = set()
    versions = media.get("video_versions")
    if isinstance(versions, list):
        scored = []
        for v in versions:
            if not isinstance(v, dict):
                continue
            u = _clean_media_url(v.get("url"), base_url)
            if not u:
                continue
            w = v.get("width") if isinstance(v.get("width"), int) else 0
            h = v.get("height") if isinstance(v.get("height"), int) else 0
            scored.append((w * h, h, u))
        scored.sort(key=lambda x: x[0], reverse=True)
        for _, h, u in scored:
            lbl = f"{h}p MP4" if h >= 240 else "MP4"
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
            if len(choices) >= 3:
                break
    if not choices:
        if direct := _clean_media_url(media.get("video_url"), base_url):
            choices.append(
                {
                    "label": "MP4",
                    "url": direct,
                    "ext": "mp4",
                    "size": 0,
                    "direct": True,
                    "hls": False,
                    "kind": "video",
                    "codec": "H.264",
                }
            )
    return choices


def _best_image_url(media: dict, base_url: str) -> str | None:
    iv2 = media.get("image_versions2")
    if isinstance(iv2, dict) and isinstance(iv2.get("candidates"), list):
        best_area = -1
        best_url = None
        for c in iv2["candidates"]:
            if not isinstance(c, dict):
                continue
            u = _clean_media_url(c.get("url"), base_url)
            if not u:
                continue
            w = c.get("width") if isinstance(c.get("width"), int) else 0
            h = c.get("height") if isinstance(c.get("height"), int) else 0
            if w * h > best_area:
                best_area = w * h
                best_url = u
        if best_url:
            return best_url
    return _clean_media_url(media.get("display_url"), base_url)


def extract_threads_from_html(html_text: str, target_id: str = "", page_url: str = "https://www.threads.com/") -> dict | None:
    """Parse Threads HTML (`data-sjs` Relay JSON + OG meta) into NESS Link media response."""
    if not html_text:
        return None
    parser = _ThreadsPageParser()
    parser.feed(html_text)
    parser.close()

    if not target_id:
        target_id = _post_id_from_path(urlsplit(parser.meta.get("og:url", "")).path)

    caption = (parser.meta.get("og:description") or parser.meta.get("og:title") or "").strip()
    matched_post = None

    for block in parser.json_scripts:
        try:
            root = json.loads(block)
        except (json.JSONDecodeError, TypeError, RecursionError):
            continue
        for item in _walk_dicts(root):
            code = item.get("code") or item.get("shortcode")
            if target_id and code != target_id:
                continue
            if item.get("video_versions") or item.get("carousel_media") or item.get("image_versions2"):
                matched_post = item
                break
        if matched_post:
            break

    if matched_post:
        post_code = str(matched_post.get("code") or target_id or "threads")
        cap_obj = matched_post.get("caption")
        if isinstance(cap_obj, dict) and cap_obj.get("text"):
            caption = str(cap_obj["text"]).strip()
        title = caption or f"threads_{post_code}"

        carousel = matched_post.get("carousel_media")
        if isinstance(carousel, list) and len(carousel) > 1:
            contents = []
            for idx, sub in enumerate(carousel, start=1):
                if not isinstance(sub, dict):
                    continue
                v_choices = _best_video_choices(sub, page_url)
                if v_choices:
                    contents.append(
                        {
                            "filename": clean_filename(f"threads_{post_code}_video_{idx}", f"video_{idx}", "mp4"),
                            "path": "",
                            "url": v_choices[0]["url"],
                        }
                    )
                elif img_u := _best_image_url(sub, page_url):
                    ext = "webp" if ".webp" in img_u.lower() else "jpg"
                    contents.append(
                        {
                            "filename": clean_filename(f"threads_{post_code}_foto_{idx}", f"foto_{idx}", ext),
                            "path": "",
                            "url": img_u,
                        }
                    )
            if contents:
                return {
                    "contents": contents,
                    "title": clean_filename(title, f"Threads_{post_code}", "", max_len=70),
                    "total_size": 0,
                    "header": "",
                }

        target_media = carousel[0] if isinstance(carousel, list) and carousel else matched_post
        v_choices = _best_video_choices(target_media, page_url)
        thumb = _best_image_url(target_media, page_url)
        if v_choices:
            res = {
                "url": v_choices[0]["url"],
                "filename": clean_filename(title, f"threads_{post_code}", "mp4"),
            }
            if len(v_choices) > 1:
                res["formats"] = v_choices
            if thumb:
                res["thumbnail"] = thumb
            return res
        if thumb:
            ext = "webp" if ".webp" in thumb.lower() else "jpg"
            return {
                "url": thumb,
                "filename": clean_filename(title, f"threads_{post_code}", ext),
                "thumbnail": thumb,
            }

    # Meta tag fallback (og:video / og:image)
    og_vid = _clean_media_url(parser.meta.get("og:video") or parser.meta.get("og:video:secure_url"), page_url)
    og_img = _clean_media_url(parser.meta.get("og:image"), page_url)
    if og_vid:
        res = {"url": og_vid, "filename": clean_filename(caption, "threads_video", "mp4")}
        if og_img:
            res["thumbnail"] = og_img
        return res
    if og_img:
        return {"url": og_img, "filename": clean_filename(caption, "threads_foto", "jpg"), "thumbnail": og_img}
    return None


def threads(url: str):
    """Resolve public Threads videos, photos, and carousels (threads.net / threads.com)."""
    parsed = urlsplit(url.strip())
    host = (parsed.hostname or "").lower().removeprefix("www.")
    if not host_matches(host, *_THREADS_HOSTS):
        raise DirectDownloadLinkException("ERROR: Enlace de Threads inválido.")

    target_id = _post_id_from_path(parsed.path)
    if not target_id and not _SHARE_PATH.search(parsed.path or ""):
        raise DirectDownloadLinkException("ERROR: El enlace debe apuntar a una publicación de Threads.")

    page_url = urlunsplit(("https", f"www.{host}", parsed.path, parsed.query, ""))
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.8",
    }

    try:
        with Session() as session:
            resp = safe_get(session, page_url, headers=headers, timeout=(5, 12))
            if resp.status_code == 200:
                final_url = resp.url
                html_text = read_bounded_text(resp)
                final_id = target_id or _post_id_from_path(urlsplit(final_url).path)
                if result := extract_threads_from_html(html_text, final_id, final_url):
                    return result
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
        "ERROR: No se pudo extraer el contenido de Threads (puede ser privado o no contener fotos/videos)."
    )
