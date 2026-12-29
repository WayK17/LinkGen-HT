"""Audio extractors for Bandcamp (tracks & albums) and SoundCloud (direct audio + cover)."""

import json
from html import unescape
from re import IGNORECASE, DOTALL, search

from requests import Session

from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename
from .ytdlp import ytdlp_extract


def extract_bandcamp_from_html(html: str) -> dict | None:
    """Extract Bandcamp track or album MP3 streams and cover art from `data-tralbum` HTML."""
    if not html:
        return None

    thumb = ""
    if im := search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html, IGNORECASE):
        thumb = unescape(im.group(1)).strip()

    tralbum_m = search(r'data-tralbum="([^"]+)"', html, IGNORECASE | DOTALL)
    if not tralbum_m:
        return None

    try:
        data = json.loads(unescape(tralbum_m.group(1)))
    except Exception:
        return None

    artist = (data.get("artist") or "").strip()
    album_title = ((data.get("current") or {}).get("title") or "").strip()
    tracks = data.get("trackinfo") or []

    valid_tracks = []
    for idx, t in enumerate(tracks, start=1):
        if not isinstance(t, dict):
            continue
        files = t.get("file") or {}
        if not isinstance(files, dict):
            continue
        mp3_url = files.get("mp3-128") or next(
            (v for v in files.values() if isinstance(v, str) and v.startswith(("http://", "https://"))),
            None,
        )
        if not mp3_url:
            continue
        t_title = (t.get("title") or f"Track {idx}").strip()
        full_name = f"{artist} - {t_title}" if artist else t_title
        valid_tracks.append(
            {
                "title": full_name,
                "url": mp3_url,
                "duration": t.get("duration"),
            }
        )

    if not valid_tracks:
        return None

    if len(valid_tracks) == 1:
        t = valid_tracks[0]
        res = {
            "url": t["url"],
            "filename": clean_filename(t["title"], "bandcamp_track", "mp3"),
        }
        if thumb.startswith(("http://", "https://")):
            res["thumbnail"] = thumb
        if t.get("duration"):
            try:
                res["duration"] = int(float(t["duration"]))
            except (ValueError, TypeError):
                pass
        return res

    contents = [
        {
            "filename": clean_filename(f"{idx:02d} - {t['title']}", f"track_{idx:02d}", "mp3"),
            "path": "",
            "url": t["url"],
            "thumbnail": thumb if thumb.startswith(("http://", "https://")) else "",
        }
        for idx, t in enumerate(valid_tracks, start=1)
    ]
    folder_title = f"{artist} - {album_title}" if artist and album_title else (album_title or artist or "Bandcamp Album")
    return {
        "contents": contents,
        "title": clean_filename(folder_title, "Bandcamp", "", max_len=70),
        "total_size": 0,
        "header": "",
    }


def bandcamp(url: str):
    """Resolve Bandcamp tracks and albums with direct MP3 audio and cover art."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        )
    }
    try:
        with Session() as session:
            resp = session.get(url, headers=headers, timeout=12, allow_redirects=True)
            if resp.status_code == 200:
                if res := extract_bandcamp_from_html(resp.text):
                    return res
    except Exception:
        pass

    try:
        if yt_res := ytdlp_extract(url):
            return yt_res
    except DirectDownloadLinkException:
        raise

    raise DirectDownloadLinkException("ERROR: No se pudo extraer el audio de Bandcamp.")


def soundcloud(url: str):
    """Resolve SoundCloud tracks and short `on.soundcloud.com` links into direct audio + cover."""
    target = url
    if "on.soundcloud.com" in url.lower():
        try:
            with Session() as session:
                r = session.get(url, headers={"User-Agent": "Mozilla/5.0"}, allow_redirects=True, timeout=10)
                if r.url:
                    target = r.url
        except Exception:
            pass

    if yt_res := ytdlp_extract(target):
        return yt_res

    raise DirectDownloadLinkException("ERROR: No se pudo extraer el audio de SoundCloud.")
