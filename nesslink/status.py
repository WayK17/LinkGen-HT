"""Runtime engine capability introspection for NESS Link."""

from importlib.util import find_spec

from .config import Config


def get_engine_status() -> dict:
    """Return active engine capabilities without exposing secret values."""
    has_ytdlp = find_spec("yt_dlp") is not None
    return {
        "status": "ok",
        "service": "ness-link",
        "capabilities": {
            "yt_dlp": has_ytdlp,
            "terabox_cookie": bool((Config.TERABOX_NDUS or "").strip()),
            "alldebrid": bool((Config.ALLDEBRID_API_KEY or "").strip()),
            "debrid_link": bool((Config.DEBRID_LINK_API or "").strip()),
        },
    }
