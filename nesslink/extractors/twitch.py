"""Twitch Clips (GraphQL) and VODs (yt-dlp) extractor."""

from re import search
from urllib.parse import urlencode, urlparse

from requests import Session

from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename
from .ytdlp import ytdlp_extract

# Twitch's public web client ID used on twitch.tv
_TWITCH_WEB_CLIENT_ID = "kimne78kx3ncx6brgo4mv6wki5h1ko"


def extract_twitch_clip_slug(url: str) -> str | None:
    """Extract clip slug from clips.twitch.tv/<slug> or twitch.tv/<ch>/clip/<slug>."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").strip("/")

    if host == "clips.twitch.tv":
        slug = path.split("/", 1)[0]
        return slug if slug and slug not in ("embed",) else None

    if m := search(r"/clip/([A-Za-z0-9_-]+)", "/" + path):
        return m.group(1)
    return None


def build_twitch_clip_response(clip: dict, slug: str = "twitch_clip") -> dict | None:
    """Convert Twitch GraphQL `clip` payload into NESS Link selectable MP4 choices."""
    if not isinstance(clip, dict):
        return None
    qualities = clip.get("videoQualities") or []
    token_obj = clip.get("playbackAccessToken") or {}
    sig = str(token_obj.get("signature") or "").strip()
    tok_val = str(token_obj.get("value") or "").strip()
    if not qualities or not sig or not tok_val:
        return None

    def _q_sort(q):
        try:
            return (int(q.get("quality") or 0), float(q.get("frameRate") or 0))
        except (ValueError, TypeError):
            return (0, 0.0)

    ordered = sorted(qualities, key=_q_sort, reverse=True)
    choices = []
    seen = set()
    qs = urlencode({"sig": sig, "token": tok_val})

    for q in ordered:
        src = str(q.get("sourceURL") or "").strip()
        if not src.startswith(("http://", "https://")):
            continue
        q_num = str(q.get("quality") or "").strip()
        fps = int(float(q.get("frameRate") or 0)) if q.get("frameRate") else 0
        lbl = f"{q_num}p{fps if fps >= 50 else ''} MP4" if q_num else "MP4"
        if lbl in seen:
            continue
        seen.add(lbl)
        sep = "&" if "?" in src else "?"
        choices.append(
            {
                "label": lbl,
                "url": f"{src}{sep}{qs}",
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

    if not choices:
        return None

    title = (clip.get("title") or "").strip()
    broadcaster = ((clip.get("broadcaster") or {}).get("displayName") or "").strip()
    full_title = f"{broadcaster} - {title}" if broadcaster and title else (title or slug)

    res = {
        "url": choices[0]["url"],
        "filename": clean_filename(full_title, slug, "mp4"),
    }
    if len(choices) > 1:
        res["formats"] = choices
    thumb = str(clip.get("thumbnailURL") or "")
    if thumb.startswith(("http://", "https://")):
        res["thumbnail"] = thumb
    if clip.get("durationSeconds"):
        try:
            res["duration"] = int(float(clip["durationSeconds"]))
        except (ValueError, TypeError):
            pass
    return res


def twitch(url: str):
    """Resolve Twitch Clips via GraphQL (all MP4 qualities) and VODs via yt-dlp."""
    slug = extract_twitch_clip_slug(url)
    if slug:
        gql_query = {
            "query": (
                "query($slug: ID!) { "
                "clip(slug: $slug) { "
                "id slug title durationSeconds thumbnailURL "
                "broadcaster { displayName } "
                "videoQualities { frameRate quality sourceURL } "
                "playbackAccessToken(params: { platform: \"web\", playerType: \"embed\" }) { signature value } "
                "} }"
            ),
            "variables": {"slug": slug},
        }
        try:
            with Session() as session:
                resp = session.post(
                    "https://gql.twitch.tv/gql",
                    headers={
                        "Client-ID": _TWITCH_WEB_CLIENT_ID,
                        "Content-Type": "application/json",
                        "User-Agent": "Mozilla/5.0",
                    },
                    json=gql_query,
                    timeout=10,
                )
                if resp.status_code == 200:
                    clip = ((resp.json().get("data")) or {}).get("clip")
                    if res := build_twitch_clip_response(clip, slug):
                        return res
        except Exception:
            pass

    if yt_res := ytdlp_extract(url):
        return yt_res

    raise DirectDownloadLinkException("ERROR: No se pudo extraer el clip o video de Twitch.")
