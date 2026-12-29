"""Public Google Drive direct download extractor (handles large-file confirm forms)."""

from html import unescape
from re import IGNORECASE, search
from urllib.parse import parse_qs, unquote, urlencode, urlparse

from requests import Session

from ..exceptions import DirectDownloadLinkException


def extract_gdrive_file_id(url: str) -> str | None:
    """Extract the Google Drive file ID from common share/download URL formats."""
    parsed = urlparse(url)
    path = parsed.path or ""
    if m := search(r"/(?:file/d|d)/([A-Za-z0-9_-]{10,})", path):
        return m.group(1)
    qs = parse_qs(parsed.query)
    if ids := qs.get("id"):
        if ids[0] and len(ids[0]) >= 10:
            return ids[0]
    return None


def parse_gdrive_confirm_html(html: str, file_id: str) -> dict | None:
    """Parse Google Drive's large-file virus-scan confirmation HTML into a direct download URL."""
    if not html:
        return None
    action_m = search(r'<form[^>]+id=["\']download-form["\'][^>]+action=["\']([^"\']+)["\']', html, IGNORECASE)
    if not action_m:
        return None

    action_url = unescape(action_m.group(1))
    params = {"id": file_id, "export": "download", "confirm": "t"}
    for name in ("id", "export", "confirm", "uuid", "at"):
        if m := search(rf'name=["\']{name}["\'][^>]+value=["\']([^"\']+)["\']', html, IGNORECASE):
            params[name] = unescape(m.group(1))
        elif m := search(rf'value=["\']([^"\']+)["\'][^>]+name=["\']{name}["\']', html, IGNORECASE):
            params[name] = unescape(m.group(1))

    filename = ""
    if fn := search(r'class=["\']uc-name-size["\'][^>]*>\s*<a[^>]*>([^<]+)</a>', html, IGNORECASE):
        filename = unescape(fn.group(1)).strip()

    direct_url = f"{action_url}?{urlencode(params)}"
    res = {"url": direct_url}
    if filename:
        res["filename"] = filename
    return res


def _filename_from_cd(cd: str) -> str:
    if not cd:
        return ""
    if m := search(r"filename\*=UTF-8''([^;\r\n]+)", cd, IGNORECASE):
        return unquote(m.group(1)).strip().strip('"')
    if m := search(r'filename="?([^";\r\n]+)"?', cd, IGNORECASE):
        return m.group(1).strip()
    return ""


def gdrive(url: str):
    """Resolve public Google Drive file links into direct download URLs."""
    file_id = extract_gdrive_file_id(url)
    if not file_id:
        raise DirectDownloadLinkException(
            "ERROR: No se encontró un ID de archivo válido en el enlace de Google Drive."
        )

    base_dl = f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        )
    }

    try:
        with Session() as session:
            resp = session.get(base_dl, headers=headers, allow_redirects=True, stream=True, timeout=15)
            ct = (resp.headers.get("Content-Type") or "").lower()
            cd = resp.headers.get("Content-Disposition") or ""
            cl = resp.headers.get("Content-Length") or "0"

            if "text/html" not in ct:
                final_url = resp.url or base_dl
                resp.close()
                fname = _filename_from_cd(cd) or f"gdrive_{file_id}"
                res = {"url": final_url, "filename": fname}
                try:
                    size = int(cl)
                    if size > 0:
                        res["size"] = size
                except ValueError:
                    pass
                return res

            html = resp.text
            resp.close()

            if "accounts.google.com" in resp.url or "ServiceLogin" in html:
                raise DirectDownloadLinkException(
                    "ERROR: Este archivo de Google Drive es privado y requiere permisos de acceso."
                )
            if "Quota exceeded" in html or "too many users have viewed or downloaded" in html:
                raise DirectDownloadLinkException(
                    "ERROR: Google Drive superó temporalmente la cuota de descargas para este archivo."
                )
            if parsed := parse_gdrive_confirm_html(html, file_id):
                return parsed
    except DirectDownloadLinkException:
        raise
    except Exception as e:
        raise DirectDownloadLinkException(
            f"ERROR: No se pudo resolver el enlace de Google Drive ({e})."
        ) from e

    return {"url": base_dl, "filename": f"gdrive_{file_id}"}
