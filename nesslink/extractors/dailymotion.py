"""Dailymotion direct video extractor (Player Metadata API + yt-dlp fallback)."""

from re import search
from urllib.parse import urlparse

from requests import Session

from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename
from .ytdlp import ytdlp_extract


def extract_dailymotion_id(url: str) -> str | None:
    """Extract Dailymotion video ID from dailymotion.com/video/<id> or dai.ly/<id>."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").strip("/")

    if host == "dai.ly":
        vid = path.split("/", 1)[0]
        return vid if vid else None
    if m := search(r"(?:video|embed/video)/([A-Za-z0-9]+)", path):
        return m.group(1)
    return None


def build_dailymotion_response(meta: dict, vid_id: str = "dailymotion") -> dict | None:
    """Parse Dailymotion `/player/metadata/video/<id>` JSON into NESS Link format."""
    if not isinstance(meta, dict) or meta.get("error"):
        return None
    title = (meta.get("title") or "").strip() or f"dailymotion_{vid_id}"
    qualities = meta.get("qualities") or {}
    if not isinstance(qualities, dict):
        return None

    direct_choices = []
    hls_choices = []
    seen = set()

    def _q_key(k):
        try:
            return int(k)
        except (ValueError, TypeError):
            return 0

    for q_name in sorted(qualities.keys(), key=_q_key, reverse=True):
        entries = qualities.get(q_name) or []
        if not isinstance(entries, list):
            continue
        for ent in entries:
            if not isinstance(ent, dict):
                continue
            u = str(ent.get("url") or "").strip()
            if not u.startswith(("http://", "https://")):
                continue
            mtype = str(ent.get("type") or "").lower()
            is_hls = "mpegurl" in mtype or ".m3u8" in u.lower()
            lbl = f"{q_name}p MP4" if q_name.isdigit() else ("Auto (HLS)" if is_hls else "Video MP4")
            if is_hls and "(HLS)" not in lbl:
                lbl += " (HLS)"
            if lbl in seen:
                continue
            seen.add(lbl)
            choice = {
                "label": lbl,
                "url": u,
                "ext": "m3u8" if is_hls else "mp4",
                "size": 0,
                "direct": not is_hls,
                "hls": is_hls,
                "kind": "video",
                "codec": "" if is_hls else "H.264",
            }
            if is_hls:
                hls_choices.append(choice)
            else:
                direct_choices.append(choice)

    choices = (direct_choices[:3] if direct_choices else hls_choices[:2])
    if not choices:
        return None

    best = choices[0]
    res = {
        "url": best["url"],
        "filename": clean_filename(title, f"dailymotion_{vid_id}", best["ext"]),
    }
    if len(choices) > 1:
        res["formats"] = choices
    posters = meta.get("posters") or {}
    if isinstance(posters, dict) and posters:
        best_poster = posters.get("720") or posters.get("480") or next(iter(posters.values()), "")
        if str(best_poster).startswith(("http://", "https://")):
            res["thumbnail"] = best_poster
    if meta.get("duration"):
        try:
            res["duration"] = int(float(meta["duration"]))
        except (ValueError, TypeError):
            pass
    return res


def dailymotion(url: str):
    """Resolve Dailymotion videos via player metadata API with yt-dlp fallback."""
    vid_id = extract_dailymotion_id(url)
    if vid_id:
        try:
            with Session() as session:
                resp = session.get(
                    f"https://www.dailymotion.com/player/metadata/video/{vid_id}",
                    headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
                    timeout=10,
                )
                if resp.status_code == 200:
                    if res := build_dailymotion_response(resp.json(), vid_id):
                        return res
        except Exception:
            pass

    if yt_res := ytdlp_extract(url):
        return yt_res

    raise DirectDownloadLinkException("ERROR: No se pudo extraer el video de Dailymotion.")
