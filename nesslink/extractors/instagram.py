"""Instagram Reels, videos, photos, and carousels extractor (GraphQL + embed + API + yt-dlp)."""

import json
from html import unescape
from re import findall, search
from urllib.parse import quote, urlparse

from requests import Session

from ..config import Config
from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename
from .ytdlp import ytdlp_extract

_IG_SHORTCODE_RE = r"/(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)"


def _extract_shortcode(url: str) -> str | None:
    m = search(_IG_SHORTCODE_RE, urlparse(url).path or "")
    return m.group(1) if m else None


def build_instagram_graphql_response(media: dict, shortcode: str = "instagram") -> dict | None:
    """Convert an Instagram `xdt_shortcode_media` / `shortcode_media` dict into NESS Link format."""
    if not isinstance(media, dict):
        return None
    owner = (media.get("owner") or {}).get("username") or "instagram"
    edges_cap = ((media.get("edge_media_to_caption") or {}).get("edges")) or []
    caption = ""
    if edges_cap and isinstance(edges_cap[0], dict):
        caption = ((edges_cap[0].get("node") or {}).get("text") or "").strip()
    title = f"{owner} - {caption}" if caption else f"{owner}_{shortcode}"

    # Multi-item carousel
    sidecar = ((media.get("edge_sidecar_to_children") or {}).get("edges")) or []
    if sidecar:
        contents = []
        for idx, edge in enumerate(sidecar, start=1):
            node = (edge or {}).get("node") or {}
            if node.get("is_video") and str(node.get("video_url") or "").startswith(("http://", "https://")):
                contents.append(
                    {
                        "filename": clean_filename(f"{owner}_{shortcode}_video_{idx}", f"video_{idx}", "mp4"),
                        "path": "",
                        "url": node["video_url"],
                    }
                )
            elif str(node.get("display_url") or "").startswith(("http://", "https://")):
                contents.append(
                    {
                        "filename": clean_filename(f"{owner}_{shortcode}_foto_{idx}", f"foto_{idx}", "jpg"),
                        "path": "",
                        "url": node["display_url"],
                    }
                )
        if contents:
            return {
                "contents": contents,
                "title": clean_filename(title, f"IG_{shortcode}", "", max_len=70),
                "total_size": 0,
                "header": "",
            }

    # Single video / Reel
    if media.get("is_video") and str(media.get("video_url") or "").startswith(("http://", "https://")):
        res = {
            "url": media["video_url"],
            "filename": clean_filename(title, f"{owner}_{shortcode}", "mp4"),
        }
        if str(media.get("display_url") or "").startswith(("http://", "https://")):
            res["thumbnail"] = media["display_url"]
        if media.get("video_duration"):
            try:
                res["duration"] = int(float(media["video_duration"]))
            except (ValueError, TypeError):
                pass
        return res

    # Single photo
    if str(media.get("display_url") or "").startswith(("http://", "https://")):
        return {
            "url": media["display_url"],
            "filename": clean_filename(title, f"{owner}_{shortcode}", "jpg"),
            "thumbnail": media["display_url"],
        }
    return None


def extract_instagram_from_embed_html(html_text: str, shortcode: str = "instagram") -> dict | None:
    """Extract video/photo URL from Instagram `/embed/captioned/` HTML."""
    if not html_text:
        return None
    vids = findall(r'\\?"video_url\\?"\s*:\s*\\?"(https?:(?:\\/|[^"\\])+)\\?"', html_text)
    imgs = findall(r'\\?"display_url\\?"\s*:\s*\\?"(https?:(?:\\/|[^"\\])+)\\?"', html_text)
    if vids:
        vurl = unescape(vids[0].replace("\\/", "/"))
        res = {"url": vurl, "filename": clean_filename(f"instagram_{shortcode}", "instagram", "mp4")}
        if imgs:
            res["thumbnail"] = unescape(imgs[0].replace("\\/", "/"))
        return res
    if imgs:
        iurl = unescape(imgs[0].replace("\\/", "/"))
        return {
            "url": iurl,
            "filename": clean_filename(f"instagram_{shortcode}", "instagram", "jpg"),
            "thumbnail": iurl,
        }
    if m := search(r'class="EmbeddedMediaImage"[^>]+src="([^"]+)"', html_text):
        iurl = unescape(m.group(1))
        if iurl.startswith(("http://", "https://")):
            return {
                "url": iurl,
                "filename": clean_filename(f"instagram_{shortcode}", "instagram", "jpg"),
                "thumbnail": iurl,
            }
    return None


def instagram(url: str):
    """Resolve public Instagram Reels, videos, photos, and carousels."""
    shortcode = _extract_shortcode(url)
    ua = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )

    with Session() as session:
        # 1. Instagram Polaris public GraphQL API (Reels, photos, carousels)
        if shortcode:
            try:
                g = session.post(
                    "https://www.instagram.com/api/graphql",
                    headers={
                        "User-Agent": ua,
                        "X-IG-App-ID": "936619743392459",
                        "X-FB-LSD": "AVqbxe3J_YA",
                        "X-ASBD-ID": "129477",
                        "Content-Type": "application/x-www-form-urlencoded",
                    },
                    data={
                        "variables": json.dumps({"shortcode": shortcode}),
                        "doc_id": "8845758582119845",
                        "lsd": "AVqbxe3J_YA",
                    },
                    timeout=10,
                )
                if g.status_code == 200:
                    media = (g.json().get("data") or {}).get("xdt_shortcode_media")
                    if res := build_instagram_graphql_response(media, shortcode):
                        return res
            except Exception:
                pass

            # 2. Public embed/captioned fallback
            try:
                emb = session.get(
                    f"https://www.instagram.com/p/{shortcode}/embed/captioned/",
                    headers={"User-Agent": ua},
                    timeout=10,
                )
                if emb.status_code == 200:
                    if res := extract_instagram_from_embed_html(emb.text, shortcode):
                        return res
            except Exception:
                pass

        # 3. External INSTADL_API fallback (configurable or default public mirror)
        api_url = (Config.INSTADL_API or "https://instagramcdn.vercel.app").rstrip("/")
        try:
            resp = session.get(f"{api_url}/api/video?postUrl={quote(url)}", timeout=12)
            if resp.status_code == 200:
                data = resp.json()
                vid = (data.get("data") or {}).get("videoUrl")
                if data.get("status") == "success" and str(vid or "").startswith(("http://", "https://")):
                    return {
                        "url": vid,
                        "filename": clean_filename(f"instagram_{shortcode or 'reel'}", "instagram", "mp4"),
                    }
        except Exception:
            pass

    # 4. yt-dlp fallback (works best on VPS or with YTDLP_COOKIES_FILE)
    try:
        if yt_res := ytdlp_extract(url):
            return yt_res
    except DirectDownloadLinkException:
        pass

    raise DirectDownloadLinkException(
        "ERROR: No se pudo extraer el contenido de Instagram (puede ser privado o Instagram bloqueó la IP del servidor)."
    )
