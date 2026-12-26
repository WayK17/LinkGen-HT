"""Universal media extractor powered by yt-dlp (optional on serverless, full on VPS/Docker)."""

from os import path as ospath

from ..config import Config
from ..exceptions import DirectDownloadLinkException


def _pick_best_direct_url(entry: dict):
    """Prefer direct progressive HTTP/HTTPS MP4/media URLs over HLS manifests."""
    formats = entry.get("formats") or []

    def _is_direct_http(fmt):
        u = str(fmt.get("url") or "")
        proto = str(fmt.get("protocol") or "").lower()
        return (
            u.startswith(("http://", "https://"))
            and "m3u8" not in proto
            and "hls" not in proto
            and "manifest.googlevideo.com" not in u
        )

    def _score(fmt):
        ext_bonus = 1 if str(fmt.get("ext") or "").lower() == "mp4" else 0
        return (ext_bonus, fmt.get("height") or 0, fmt.get("tbr") or 0)

    # 1. Direct progressive (video + audio) over plain HTTP/HTTPS
    direct_prog = [
        f
        for f in formats
        if _is_direct_http(f)
        and f.get("vcodec") not in (None, "none")
        and f.get("acodec") not in (None, "none")
    ]
    if direct_prog:
        direct_prog.sort(key=_score, reverse=True)
        return direct_prog[0]["url"], direct_prog[0].get("ext") or "mp4"

    # 2. Entry top-level direct URL if not HLS
    top_url = str(entry.get("url") or "")
    if top_url.startswith(("http://", "https://")) and "m3u8" not in top_url:
        return top_url, entry.get("ext") or "mp4"

    # 3. Any progressive format (including HLS fallback)
    any_prog = [
        f
        for f in formats
        if str(f.get("url") or "").startswith(("http://", "https://"))
        and f.get("vcodec") not in (None, "none")
        and f.get("acodec") not in (None, "none")
    ]
    if any_prog:
        any_prog.sort(key=_score, reverse=True)
        return any_prog[0]["url"], any_prog[0].get("ext") or "mp4"

    # 4. Any HTTP format
    any_http = [
        f for f in formats if str(f.get("url") or "").startswith(("http://", "https://"))
    ]
    if any_http:
        any_http.sort(key=_score, reverse=True)
        return any_http[0]["url"], any_http[0].get("ext") or "mp4"

    if top_url.startswith(("http://", "https://")):
        return top_url, entry.get("ext") or "mp4"
    return None, None


def ytdlp_extract(url: str):
    """Extract direct video/audio URLs using yt-dlp without downloading to disk."""
    try:
        from yt_dlp import YoutubeDL
    except ImportError:
        return None

    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "extract_flat": False,
        "socket_timeout": 15,
    }
    if Config.YTDLP_COOKIES_FILE and ospath.isfile(Config.YTDLP_COOKIES_FILE):
        opts["cookiefile"] = Config.YTDLP_COOKIES_FILE

    try:
        with YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as e:
        raise DirectDownloadLinkException(
            f"ERROR: yt-dlp no pudo extraer este enlace ({e})"
        ) from e

    if not info:
        return None

    if "entries" in info and info["entries"]:
        details = {
            "contents": [],
            "title": info.get("title") or "Playlist",
            "total_size": 0,
            "header": "",
        }
        for entry in info["entries"]:
            if not entry:
                continue
            direct, ext = _pick_best_direct_url(entry)
            if not direct:
                continue
            title = entry.get("title") or "video"
            fname = title if title.lower().endswith(f".{ext.lower()}") else f"{title}.{ext}"
            details["contents"].append({"filename": fname, "path": "", "url": direct})
            details["total_size"] += int(
                entry.get("filesize") or entry.get("filesize_approx") or 0
            )
        return details if details["contents"] else None

    direct, ext = _pick_best_direct_url(info)
    if not direct:
        return None
    title = info.get("title") or "video"
    fname = title if title.lower().endswith(f".{ext.lower()}") else f"{title}.{ext}"
    return {"url": direct, "filename": fname}
