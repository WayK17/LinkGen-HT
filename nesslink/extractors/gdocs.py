"""Google Docs, Sheets, and Slides direct export extractor (PDF, DOCX, XLSX, PPTX, CSV, TXT)."""

from html import unescape
from re import IGNORECASE, search
from urllib.parse import urlparse

from requests import Session

from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename

_GDOCS_RE = r"/(document|spreadsheets|presentation)/(?:u/\d+/)?d/([A-Za-z0-9_-]{10,})"

_EXPORT_FORMATS = {
    "document": [
        ("PDF", "pdf", "pdf"),
        ("DOCX (Word)", "docx", "docx"),
        ("TXT", "txt", "txt"),
        ("EPUB", "epub", "epub"),
    ],
    "spreadsheets": [
        ("XLSX (Excel)", "xlsx", "xlsx"),
        ("PDF", "pdf", "pdf"),
        ("CSV", "csv", "csv"),
    ],
    "presentation": [
        ("PDF", "pdf", "pdf"),
        ("PPTX (PowerPoint)", "pptx", "pptx"),
    ],
}

_DEFAULT_NAMES = {
    "document": "google_doc",
    "spreadsheets": "google_sheet",
    "presentation": "google_slides",
}


def parse_gdocs_url(url: str):
    """Return (doc_type, doc_id) for docs.google.com URLs, else (None, None)."""
    m = search(_GDOCS_RE, urlparse(url).path or "")
    if not m:
        return None, None
    return m.group(1).lower(), m.group(2)


def build_gdocs_response(doc_type: str, doc_id: str, title: str = "") -> dict:
    """Build a NESS Link response with selectable export formats for Google Docs/Sheets/Slides."""
    base_export = f"https://docs.google.com/{doc_type}/d/{doc_id}/export"
    fmt_specs = _EXPORT_FORMATS[doc_type]

    choices = []
    for label, export_fmt, ext in fmt_specs:
        choices.append(
            {
                "label": label,
                "url": f"{base_export}?format={export_fmt}",
                "ext": ext,
                "size": 0,
                "direct": True,
                "hls": False,
                "kind": "document",
                "codec": "",
            }
        )

    cleaned_title = (title or "").strip()
    for suffix in (
        " - Google Docs",
        " - Documentos de Google",
        " - Google Sheets",
        " - Hojas de cálculo de Google",
        " - Google Slides",
        " - Presentaciones de Google",
    ):
        if cleaned_title.endswith(suffix):
            cleaned_title = cleaned_title[: -len(suffix)].strip()

    best = choices[0]
    res = {
        "url": best["url"],
        "filename": clean_filename(cleaned_title, f"{_DEFAULT_NAMES[doc_type]}_{doc_id[:8]}", best["ext"]),
    }
    if len(choices) > 1:
        res["formats"] = choices
    return res


def gdocs(url: str):
    """Resolve public Google Docs, Sheets, and Slides links into direct multi-format exports."""
    doc_type, doc_id = parse_gdocs_url(url)
    if not doc_type or not doc_id:
        raise DirectDownloadLinkException(
            "ERROR: Enlace de Google Docs/Sheets/Slides no reconocido."
        )

    title = ""
    try:
        with Session() as session:
            resp = session.get(
                f"https://docs.google.com/{doc_type}/d/{doc_id}/view",
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=8,
                allow_redirects=True,
            )
            if "accounts.google.com" in resp.url:
                raise DirectDownloadLinkException(
                    "ERROR: Este documento de Google es privado y requiere permisos de acceso."
                )
            if resp.status_code == 200:
                if tm := search(r"<title>(.*?)</title>", resp.text, IGNORECASE):
                    title = unescape(tm.group(1)).strip()
    except DirectDownloadLinkException:
        raise
    except Exception:
        pass

    return build_gdocs_response(doc_type, doc_id, title)
