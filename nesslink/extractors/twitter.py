"""X / Twitter extractor for videos, GIFs, photos, and sensitive media (FxTwitter + VxTwitter + yt-dlp)."""

from re import search as re_search
from urllib.parse import urlparse

from requests import Session

from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename
from .ytdlp import ytdlp_extract

_TWEET_ID_RE = r"(?:/status(?:es)?/|/i/web/status/)(\d+)"


def _extract_tweet_parts(url: str):
    """Return (screen_name, tweet_id) from any x.com / twitter.com status URL."""
    parsed = urlparse(url)
    path = parsed.path or ""
    m = re_search(_TWEET_ID_RE, path)
    if not m:
        return None, None
    tweet_id = m.group(1)
    parts = [p for p in path.split("/") if p]
    screen_name = parts[0] if parts and parts[0] not in ("i", "status", "statuses") else "i"
    return screen_name, tweet_id


def _orig_photo_url(url: str) -> str:
    if "pbs.twimg.com/media/" in url and "name=" not in url:
        sep = "&" if "?" in url else "?"
        return f"{url}{sep}name=orig"
    return url


def _video_variants_to_choices(video: dict) -> list[dict]:
    """Convert FxTwitter video object (with variants) into selectable MP4 quality choices."""
    choices = []
    seen = set()
    variants = video.get("variants") or []

    mp4_variants = [
        v
        for v in variants
        if str(v.get("content_type") or "").lower() == "video/mp4"
        and str(v.get("url") or "").startswith(("http://", "https://"))
    ]
    mp4_variants.sort(key=lambda v: int(v.get("bitrate") or 0), reverse=True)

    for v in mp4_variants:
        vurl = v["url"]
        res_match = re_search(r"/(\d+)x(\d+)/", vurl)
        if res_match:
            h = min(int(res_match.group(1)), int(res_match.group(2)))
            w = max(int(res_match.group(1)), int(res_match.group(2)))
            label = f"{h}p MP4" if h >= 240 else f"{w}x{h} MP4"
        else:
            br = int(v.get("bitrate") or 0)
            label = f"{round(br / 1000)}k MP4" if br else "MP4"
        if label in seen:
            continue
        seen.add(label)
        choices.append(
            {
                "label": label,
                "url": vurl,
                "ext": "mp4",
                "size": 0,
                "direct": True,
                "hls": False,
                "kind": "video",
                "codec": "H.264",
            }
        )
        if len(choices) >= 4:
            break

    if not choices and str(video.get("url") or "").startswith(("http://", "https://")):
        choices.append(
            {
                "label": "MP4",
                "url": video["url"],
                "ext": "mp4",
                "size": 0,
                "direct": True,
                "hls": False,
                "kind": "video",
                "codec": "H.264",
            }
        )
    return choices


def build_fxtwitter_response(tweet: dict) -> dict:
    """Build a NESS Link response from an FxTwitter `tweet` payload (videos, GIFs, photos, NSFW)."""
    tweet_id = str(tweet.get("id") or "tweet")
    author = (tweet.get("author") or {}).get("screen_name") or "x"
    raw_text = (tweet.get("text") or "").strip()
    title = f"{author} - {raw_text}" if raw_text else f"{author}_{tweet_id}"

    media = tweet.get("media") or {}
    videos = media.get("videos") or []
    photos = media.get("photos") or []

    total_items = len(videos) + len(photos)
    if total_items == 0:
        raise DirectDownloadLinkException("ERROR: Este post de X/Twitter no contiene videos ni fotos.")

    # Single video/GIF -> return with selectable quality variants + thumbnail + duration
    if len(videos) == 1 and not photos:
        vid = videos[0]
        choices = _video_variants_to_choices(vid)
        if not choices:
            raise DirectDownloadLinkException("ERROR: No se encontró una URL directa para el video de X.")
        best = choices[0]
        res = {
            "url": best["url"],
            "filename": clean_filename(title, f"{author}_{tweet_id}", "mp4"),
        }
        if len(choices) > 1:
            res["formats"] = choices
        if vid.get("thumbnail_url"):
            res["thumbnail"] = vid["thumbnail_url"]
        if vid.get("duration"):
            try:
                res["duration"] = int(float(vid["duration"]))
            except (ValueError, TypeError):
                pass
        return res

    # Single photo -> direct original image
    if len(photos) == 1 and not videos:
        photo = photos[0]
        purl = _orig_photo_url(str(photo.get("url") or ""))
        if not purl.startswith(("http://", "https://")):
            raise DirectDownloadLinkException("ERROR: No se encontró una URL válida para la foto de X.")
        ext = "png" if ".png" in purl.lower() else "jpg"
        return {
            "url": purl,
            "filename": clean_filename(title, f"{author}_{tweet_id}", ext),
            "thumbnail": purl,
        }

    # Multiple photos and/or videos -> return folder contents
    contents = []
    for idx, vid in enumerate(videos, start=1):
        choices = _video_variants_to_choices(vid)
        if choices:
            contents.append(
                {
                    "filename": clean_filename(f"{author}_{tweet_id}_video_{idx}", f"video_{idx}", "mp4"),
                    "path": "",
                    "url": choices[0]["url"],
                }
            )
    for idx, photo in enumerate(photos, start=1):
        purl = _orig_photo_url(str(photo.get("url") or ""))
        if purl.startswith(("http://", "https://")):
            ext = "png" if ".png" in purl.lower() else "jpg"
            contents.append(
                {
                    "filename": clean_filename(f"{author}_{tweet_id}_foto_{idx}", f"foto_{idx}", ext),
                    "path": "",
                    "url": purl,
                }
            )
    if not contents:
        raise DirectDownloadLinkException("ERROR: No se encontraron archivos multimedia en este post de X.")

    return {
        "contents": contents,
        "title": clean_filename(title, f"X_{tweet_id}", "", max_len=70),
        "total_size": 0,
        "header": "",
    }


def build_vxtwitter_response(data: dict) -> dict:
    """Build a NESS Link response from a VxTwitter JSON payload."""
    tweet_id = str(data.get("tweetID") or "tweet")
    author = data.get("user_screen_name") or "x"
    raw_text = (data.get("text") or "").strip()
    title = f"{author} - {raw_text}" if raw_text else f"{author}_{tweet_id}"

    items = data.get("media_extended") or []
    valid = [m for m in items if str(m.get("url") or "").startswith(("http://", "https://"))]
    if not valid:
        raise DirectDownloadLinkException("ERROR: Este post de X/Twitter no contiene videos ni fotos.")

    if len(valid) == 1:
        item = valid[0]
        mtype = str(item.get("type") or "").lower()
        is_img = mtype == "image"
        url = _orig_photo_url(item["url"]) if is_img else item["url"]
        ext = ("png" if ".png" in url.lower() else "jpg") if is_img else "mp4"
        res = {
            "url": url,
            "filename": clean_filename(title, f"{author}_{tweet_id}", ext),
        }
        thumb = item.get("thumbnail_url") or (url if is_img else None)
        if thumb:
            res["thumbnail"] = thumb
        if item.get("duration_millis"):
            try:
                res["duration"] = int(int(item["duration_millis"]) / 1000)
            except (ValueError, TypeError):
                pass
        return res

    contents = []
    for idx, item in enumerate(valid, start=1):
        mtype = str(item.get("type") or "").lower()
        is_img = mtype == "image"
        url = _orig_photo_url(item["url"]) if is_img else item["url"]
        ext = ("png" if ".png" in url.lower() else "jpg") if is_img else "mp4"
        kind_lbl = "foto" if is_img else "video"
        contents.append(
            {
                "filename": clean_filename(f"{author}_{tweet_id}_{kind_lbl}_{idx}", f"{kind_lbl}_{idx}", ext),
                "path": "",
                "url": url,
            }
        )
    return {
        "contents": contents,
        "title": clean_filename(title, f"X_{tweet_id}", "", max_len=70),
        "total_size": 0,
        "header": "",
    }


def twitter(url: str):
    """Resolve X/Twitter videos, GIFs, photos, and sensitive media (FxTwitter -> VxTwitter -> yt-dlp)."""
    screen_name, tweet_id = _extract_tweet_parts(url)
    last_err = None

    if tweet_id:
        headers = {
            "User-Agent": "NESS-Link/1.0 (+https://github.com/WayK17/LinkGen-HT)",
            "Accept": "application/json",
        }
        with Session() as session:
            # 1. Primary: FxTwitter API (supports videos with variants, photos, and NSFW/sensitive tweets)
            try:
                resp = session.get(
                    f"https://api.fxtwitter.com/{screen_name}/status/{tweet_id}",
                    headers=headers,
                    timeout=10,
                )
                if resp.status_code == 200:
                    payload = resp.json()
                    if isinstance(payload.get("tweet"), dict):
                        return build_fxtwitter_response(payload["tweet"])
            except DirectDownloadLinkException as e:
                last_err = str(e)
            except Exception as e:
                last_err = str(e)

            # 2. Secondary: VxTwitter API (fallback for photos/videos/NSFW)
            try:
                resp = session.get(
                    f"https://api.vxtwitter.com/{screen_name}/status/{tweet_id}",
                    headers=headers,
                    timeout=10,
                )
                if resp.status_code == 200:
                    payload = resp.json()
                    if isinstance(payload, dict) and payload.get("media_extended"):
                        return build_vxtwitter_response(payload)
            except DirectDownloadLinkException as e:
                last_err = str(e)
            except Exception as e:
                last_err = str(e)

    # 3. Tertiary fallback: yt-dlp (videos)
    try:
        if yt_res := ytdlp_extract(url):
            return yt_res
    except DirectDownloadLinkException as e:
        if not last_err:
            last_err = str(e)

    raise DirectDownloadLinkException(
        last_err or "ERROR: No se pudo extraer el contenido de X/Twitter."
    )
