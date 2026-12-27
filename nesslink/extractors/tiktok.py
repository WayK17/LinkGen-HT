"""TikTok direct video/slideshow/audio extractor (no-watermark, cookie-free)."""

from requests import Session

from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename
from .ytdlp import ytdlp_extract


def build_tiktok_response(data: dict) -> dict:
    """Build a NESS Link response dict from a TikWM `data` payload."""
    vid_id = str(data.get("id") or "tiktok")
    title = (data.get("title") or "").strip() or f"tiktok_{vid_id}"

    # Photo slideshow posts
    images = data.get("images") or []
    if images:
        contents = []
        for idx, img_url in enumerate(images, start=1):
            if str(img_url).startswith(("http://", "https://")):
                contents.append(
                    {
                        "filename": f"{vid_id}_slide_{idx:02d}.jpg",
                        "path": "",
                        "url": img_url,
                    }
                )
        music_url = data.get("music")
        if music_url and str(music_url).startswith(("http://", "https://")):
            contents.append(
                {
                    "filename": clean_filename(title, f"tiktok_{vid_id}_audio", "mp3"),
                    "path": "",
                    "url": music_url,
                }
            )
        if contents:
            return {
                "contents": contents,
                "title": title[:80],
                "total_size": 0,
                "header": "",
            }

    choices = []
    hdplay = data.get("hdplay")
    play = data.get("play")
    music = data.get("music")

    # Put H.264 (`play`) first so it plays natively in Firefox/Chrome/Safari;
    # keep HEVC (`hdplay`) as an explicit high-bitrate option for VLC/downloaders.
    if play and str(play).startswith(("http://", "https://")):
        choices.append(
            {
                "label": "MP4 H.264 (Sin marca)",
                "url": play,
                "ext": "mp4",
                "size": int(data.get("size") or 0),
                "direct": True,
                "hls": False,
                "kind": "video",
                "codec": "H.264",
            }
        )
    if hdplay and str(hdplay).startswith(("http://", "https://")) and hdplay != play:
        choices.append(
            {
                "label": "HD MP4 (HEVC)",
                "url": hdplay,
                "ext": "mp4",
                "size": int(data.get("hd_size") or 0),
                "direct": True,
                "hls": False,
                "kind": "video",
                "codec": "HEVC",
            }
        )
    if music and str(music).startswith(("http://", "https://")):
        choices.append(
            {
                "label": "Audio MP3",
                "url": music,
                "ext": "mp3",
                "size": 0,
                "direct": True,
                "hls": False,
                "kind": "audio",
                "codec": "",
            }
        )

    if not choices:
        raise DirectDownloadLinkException("ERROR: No direct video found for TikTok URL")

    best = choices[0]
    res = {
        "url": best["url"],
        "filename": clean_filename(title, f"tiktok_{vid_id}", best["ext"]),
    }
    if len(choices) > 1:
        res["formats"] = choices
    if data.get("cover"):
        res["thumbnail"] = data["cover"]
    if data.get("duration"):
        try:
            res["duration"] = int(data["duration"])
        except (ValueError, TypeError):
            pass
    return res


def tiktok(url: str):
    """Resolve TikTok video/slideshow links into cookie-free direct MP4/audio URLs."""
    try:
        with Session() as session:
            resp = session.post(
                "https://www.tikwm.com/api/",
                data={"url": url, "hd": 1},
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/131.0.0.0 Safari/537.36"
                    ),
                    "Accept": "application/json",
                },
                timeout=12,
            )
            payload = resp.json()
        if payload.get("code") == 0 and isinstance(payload.get("data"), dict):
            return build_tiktok_response(payload["data"])
        api_err = payload.get("msg") or "TikTok API error"
    except Exception as e:
        api_err = str(e)

    # Fallback to yt-dlp if available (preserve api_err if yt-dlp also fails)
    try:
        if yt_res := ytdlp_extract(url):
            return yt_res
    except DirectDownloadLinkException:
        pass

    raise DirectDownloadLinkException(
        f"ERROR: No se pudo extraer el enlace de TikTok ({api_err})"
    )
