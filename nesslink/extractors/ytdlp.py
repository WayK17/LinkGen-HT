"""Universal media extractor powered by yt-dlp with selectable quality formats."""

import os
import shutil
import tempfile
from os import path as ospath
from re import sub as re_sub
from urllib.parse import urlparse

from ..config import Config
from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename, host_matches

_COOKIE_ALLOWED_DOMAINS = (
    "youtube.com",
    "youtu.be",
    "instagram.com",
    "vimeo.com",
    "reddit.com",
    "x.com",
    "twitter.com",
    "facebook.com",
    "fb.watch",
    "threads.net",
    "threads.com",
)


def _strip_ansi(text: str) -> str:
    return re_sub(r"\x1b\[[0-9;]*m", "", str(text or "")).strip()


def format_ytdlp_error(exc: Exception) -> str:
    """Map raw yt-dlp exceptions into clean, actionable Spanish messages."""
    raw = _strip_ansi(str(exc))
    low = raw.lower()

    if any(
        k in low
        for k in (
            "sign in to confirm",
            "use --cookies",
            "only works when logged-in",
            "account authentication is required",
            "empty media response",
            "login required",
            "confirm your age",
        )
    ):
        return (
            "ERROR: Este sitio bloqueó la IP del servidor o requiere iniciar sesión "
            "(común en Vercel para YouTube, Instagram, Reddit o Vimeo). "
            "Usa un servidor propio con cookies (YTDLP_COOKIES_FILE) o abre el enlace directo."
        )
    if "drm protected" in low:
        return "ERROR: Este video está protegido con DRM y no se puede extraer."
    if any(k in low for k in ("private video", "video unavailable", "has been removed", "deleted")):
        return "ERROR: El video es privado, fue eliminado o no está disponible."
    if "unsupported url" in low:
        return "ERROR: Enlace no compatible con el extractor multimedia."
    if any(k in low for k in ("not available in your country", "geo-restricted", "blocked it in your country")):
        return "ERROR: Contenido bloqueado por restricción geográfica en la región del servidor."
    if "429" in low or "too many requests" in low:
        return "ERROR: Demasiadas solicitudes al servidor de origen. Intenta de nuevo en unos minutos."
    if "live" in low and ("cannot" in low or "is live" in low):
        return "ERROR: Las transmisiones en vivo no admiten descarga directa."

    return "ERROR: No se pudo extraer este enlace multimedia."


def _is_direct_http(fmt: dict) -> bool:
    u = str(fmt.get("url") or "")
    proto = str(fmt.get("protocol") or "").lower()
    return (
        u.startswith(("http://", "https://"))
        and "m3u8" not in proto
        and "hls" not in proto
        and "manifest.googlevideo.com" not in u
        and ".m3u8" not in u.lower().split("?", 1)[0]
    )


def _detect_codec_label(vcodec: str) -> str:
    vc = str(vcodec or "").lower()
    if vc.startswith(("avc1", "h264")):
        return "H.264"
    if vc.startswith(("hvc1", "hev1", "hevc", "h265")):
        return "HEVC"
    if vc.startswith(("vp09", "vp9")):
        return "VP9"
    if vc.startswith(("av01", "av1")):
        return "AV1"
    return ""


def _estimate_size(fmt: dict, duration) -> int:
    sz = int(fmt.get("filesize") or fmt.get("filesize_approx") or 0)
    if sz > 0:
        return sz
    tbr = fmt.get("tbr") or fmt.get("abr") or 0
    if tbr and duration:
        try:
            return int(float(tbr) * 1000 / 8 * float(duration))
        except (ValueError, TypeError):
            return 0
    return 0


def _format_score(fmt: dict):
    direct_bonus = 2 if _is_direct_http(fmt) else 0
    ext_bonus = 1 if str(fmt.get("ext") or "").lower() == "mp4" else 0
    vc = str(fmt.get("vcodec") or "").lower()
    h264_bonus = 1 if vc.startswith(("avc1", "h264")) else 0
    return (
        direct_bonus,
        ext_bonus,
        h264_bonus,
        fmt.get("height") or 0,
        fmt.get("tbr") or 0,
    )


def _has_video(fmt: dict) -> bool:
    ext = str(fmt.get("ext") or "").lower()
    if ext in ("mhtml", "vtt", "srt", "jpg", "jpeg", "png", "webp"):
        return False
    vc = fmt.get("vcodec")
    # Treat `None` as unknown (many extractors like Twitter omit vcodec on MP4s)
    if vc == "none":
        return False
    if vc is None and ext in ("m4a", "mp3", "opus", "ogg", "wav", "flac", "aac"):
        return False
    return True


def _has_audio(fmt: dict) -> bool:
    ac = fmt.get("acodec")
    if ac == "none":
        return False
    return True


def build_format_choices(entry: dict) -> list[dict]:
    """Build a clean, deduplicated list of selectable quality choices (video+audio, video-only, audio-only)."""
    formats = entry.get("formats") or []
    duration = entry.get("duration")
    choices = []
    seen_labels = set()

    http_formats = [
        f for f in formats if str(f.get("url") or "").startswith(("http://", "https://"))
    ]

    # 1. Progressive video+audio formats (prefer direct HTTP MP4 H.264 over HLS)
    prog = [f for f in http_formats if _has_video(f) and _has_audio(f)]
    prog.sort(key=_format_score, reverse=True)

    direct_prog = [f for f in prog if _is_direct_http(f)]
    hls_prog = [f for f in prog if not _is_direct_http(f)]
    ordered_prog = direct_prog if direct_prog else hls_prog

    for f in ordered_prog:
        height = f.get("height")
        ext = (f.get("ext") or "mp4").upper()
        is_direct = _is_direct_http(f)
        tag = f"{height}p {ext}" if height else f"Video {ext}"
        if not is_direct:
            tag += " (HLS)"
        if tag in seen_labels:
            continue
        seen_labels.add(tag)
        choices.append(
            {
                "label": tag,
                "url": f["url"],
                "ext": (f.get("ext") or "mp4").lower(),
                "size": _estimate_size(f, duration),
                "direct": is_direct,
                "hls": not is_direct,
                "kind": "video",
                "codec": _detect_codec_label(f.get("vcodec")),
            }
        )
        if len(choices) >= 3:
            break

    # 2. If no progressive video+audio exists (DASH-only sites like Reddit/Vimeo),
    # pick the best direct video-only stream BEFORE audio so video stays primary.
    if not choices:
        video_only = [
            f
            for f in http_formats
            if _is_direct_http(f) and _has_video(f) and not _has_audio(f)
        ]
        video_only.sort(key=_format_score, reverse=True)
        for f in video_only[:2]:
            height = f.get("height")
            ext = (f.get("ext") or "mp4").upper()
            tag = f"{height}p {ext} (Sin audio)" if height else f"Video {ext} (Sin audio)"
            if tag in seen_labels:
                continue
            seen_labels.add(tag)
            choices.append(
                {
                    "label": tag,
                    "url": f["url"],
                    "ext": (f.get("ext") or "mp4").lower(),
                    "size": _estimate_size(f, duration),
                    "direct": True,
                    "hls": False,
                    "kind": "video_only",
                    "codec": _detect_codec_label(f.get("vcodec")),
                }
            )

    # 3. Best direct audio-only stream
    audio_only = [
        f
        for f in http_formats
        if _is_direct_http(f)
        and f.get("vcodec") == "none"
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
                    "size": _estimate_size(best_audio, duration),
                    "direct": True,
                    "hls": False,
                    "kind": "audio",
                    "codec": "",
                }
            )

    # 4. Fallback to top-level URL if no structured formats matched
    if not choices:
        top_url = str(entry.get("url") or "")
        if top_url.startswith(("http://", "https://")):
            ext = (entry.get("ext") or "mp4").lower()
            is_hls = ".m3u8" in top_url.lower()
            choices.append(
                {
                    "label": f"Original {ext.upper()}" + (" (HLS)" if is_hls else ""),
                    "url": top_url,
                    "ext": ext,
                    "size": _estimate_size(entry, duration),
                    "direct": not is_hls,
                    "hls": is_hls,
                    "kind": "video",
                    "codec": "",
                }
            )

    return choices


def ytdlp_extract(url: str):
    """Extract direct video/audio URLs using yt-dlp without downloading to disk."""
    try:
        from yt_dlp import YoutubeDL
    except ImportError:
        return None

    is_vercel = bool(os.environ.get("VERCEL"))
    cache_dir = ospath.join(tempfile.gettempdir(), "yt-dlp")
    yt_clients = ["android_vr"] if is_vercel else ["android_vr", "default"]

    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "playlistend": 10,
        "extract_flat": False,
        "socket_timeout": 7 if is_vercel else 10,
        "retries": 1,
        "cachedir": cache_dir,
        "extractor_args": {
            "youtube": {
                "player_client": yt_clients,
            }
        },
    }

    temp_cookie_path = None
    domain = urlparse(url).hostname or ""
    if (
        Config.YTDLP_COOKIES_FILE
        and ospath.isfile(Config.YTDLP_COOKIES_FILE)
        and host_matches(domain, *_COOKIE_ALLOWED_DOMAINS)
    ):
        fd, temp_cookie_path = tempfile.mkstemp(prefix="ness_ck_", suffix=".txt")
        os.close(fd)
        shutil.copyfile(Config.YTDLP_COOKIES_FILE, temp_cookie_path)
        opts["cookiefile"] = temp_cookie_path

    try:
        with YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as e:
        raise DirectDownloadLinkException(format_ytdlp_error(e)) from e
    finally:
        if temp_cookie_path and ospath.exists(temp_cookie_path):
            try:
                os.remove(temp_cookie_path)
            except OSError:
                pass

    if not info:
        return None

    if info.get("is_live"):
        raise DirectDownloadLinkException(
            "ERROR: Las transmisiones en vivo no admiten descarga directa."
        )

    if "entries" in info and info["entries"]:
        details = {
            "contents": [],
            "title": (info.get("title") or "Playlist")[:80],
            "total_size": 0,
            "header": "",
        }
        for entry in list(info["entries"])[:10]:
            if not entry or entry.get("is_live"):
                continue
            choices = build_format_choices(entry)
            if not choices:
                continue
            best = choices[0]
            fname = clean_filename(entry.get("title") or "", "video", best["ext"])
            details["contents"].append(
                {"filename": fname, "path": "", "url": best["url"]}
            )
            details["total_size"] += best["size"]
        return details if details["contents"] else None

    choices = build_format_choices(info)
    if not choices:
        return None
    best = choices[0]
    fname = clean_filename(info.get("title") or "", "video", best["ext"])
    result = {"url": best["url"], "filename": fname}
    if len(choices) > 1:
        result["formats"] = choices
    if info.get("thumbnail"):
        result["thumbnail"] = info["thumbnail"]
    if info.get("duration"):
        try:
            result["duration"] = int(info["duration"])
        except (ValueError, TypeError):
            pass
    if "googlevideo.com" in best["url"]:
        result["ip_bound"] = True
    return result
