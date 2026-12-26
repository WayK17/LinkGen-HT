"""Universal media extractor powered by yt-dlp with selectable quality formats."""

from os import path as ospath

from ..config import Config
from ..exceptions import DirectDownloadLinkException


def _is_direct_http(fmt: dict) -> bool:
    u = str(fmt.get("url") or "")
    proto = str(fmt.get("protocol") or "").lower()
    return (
        u.startswith(("http://", "https://"))
        and "m3u8" not in proto
        and "hls" not in proto
        and "manifest.googlevideo.com" not in u
    )


def _format_score(fmt: dict):
    direct_bonus = 2 if _is_direct_http(fmt) else 0
    ext_bonus = 1 if str(fmt.get("ext") or "").lower() == "mp4" else 0
    return (direct_bonus, ext_bonus, fmt.get("height") or 0, fmt.get("tbr") or 0)


def build_format_choices(entry: dict) -> list[dict]:
    """Build a clean, deduplicated list of selectable quality choices (video+audio & audio-only)."""
    formats = entry.get("formats") or []
    choices = []
    seen_labels = set()

    # 1. Progressive video+audio formats (prefer direct HTTP MP4 over HLS)
    prog = [
        f
        for f in formats
        if str(f.get("url") or "").startswith(("http://", "https://"))
        and f.get("vcodec") not in (None, "none")
        and f.get("acodec") not in (None, "none")
    ]
    prog.sort(key=_format_score, reverse=True)

    for f in prog:
        height = f.get("height")
        ext = (f.get("ext") or "mp4").upper()
        tag = f"{height}p {ext}" if height else f"Video {ext}"
        if not _is_direct_http(f):
            tag += " (HLS)"
        if tag in seen_labels:
            continue
        seen_labels.add(tag)
        choices.append(
            {
                "label": tag,
                "url": f["url"],
                "ext": (f.get("ext") or "mp4").lower(),
                "size": int(f.get("filesize") or f.get("filesize_approx") or 0),
                "direct": _is_direct_http(f),
            }
        )
        if len(choices) >= 4:
            break

    # 2. Best direct audio-only stream
    audio_only = [
        f
        for f in formats
        if _is_direct_http(f)
        and f.get("vcodec") in (None, "none")
        and f.get("acodec") not in (None, "none")
    ]
    if audio_only:
        audio_only.sort(
            key=lambda f: (
                1 if str(f.get("ext") or "").lower() == "m4a" else 0,
                f.get("abr") or f.get("tbr") or 0,
            ),
            reverse=True,
        )
        best_audio = audio_only[0]
        a_ext = (best_audio.get("ext") or "m4a").upper()
        a_label = f"Audio {a_ext}"
        if a_label not in seen_labels:
            choices.append(
                {
                    "label": a_label,
                    "url": best_audio["url"],
                    "ext": (best_audio.get("ext") or "m4a").lower(),
                    "size": int(
                        best_audio.get("filesize")
                        or best_audio.get("filesize_approx")
                        or 0
                    ),
                    "direct": True,
                }
            )

    # 3. Fallback to top-level URL if no structured formats matched
    if not choices:
        top_url = str(entry.get("url") or "")
        if top_url.startswith(("http://", "https://")):
            ext = (entry.get("ext") or "mp4").lower()
            choices.append(
                {
                    "label": f"Original {ext.upper()}",
                    "url": top_url,
                    "ext": ext,
                    "size": int(
                        entry.get("filesize") or entry.get("filesize_approx") or 0
                    ),
                    "direct": "m3u8" not in top_url,
                }
            )

    return choices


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
        "extractor_args": {
            "youtube": {
                "player_client": ["android_vr", "default"],
            }
        },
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
            choices = build_format_choices(entry)
            if not choices:
                continue
            best = choices[0]
            title = entry.get("title") or "video"
            ext = best["ext"]
            fname = (
                title if title.lower().endswith(f".{ext}") else f"{title}.{ext}"
            )
            details["contents"].append(
                {"filename": fname, "path": "", "url": best["url"]}
            )
            details["total_size"] += best["size"]
        return details if details["contents"] else None

    choices = build_format_choices(info)
    if not choices:
        return None
    best = choices[0]
    title = info.get("title") or "video"
    ext = best["ext"]
    fname = title if title.lower().endswith(f".{ext}") else f"{title}.{ext}"
    result = {"url": best["url"], "filename": fname}
    if len(choices) > 1:
        result["formats"] = choices
    return result
