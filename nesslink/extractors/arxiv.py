"""arXiv direct PDF extractor using the official arXiv Atom metadata API."""

from html import unescape
from re import IGNORECASE, DOTALL, search, sub
from urllib.parse import urlparse

from requests import Session

from ..exceptions import DirectDownloadLinkException
from ..security import clean_filename

_ARXIV_ID_RE = r"/(?:abs|pdf|html)/([a-z\-]+/\d{7}(?:v\d+)?|\d{4}\.\d{4,5}(?:v\d+)?)"


def extract_arxiv_id(url: str) -> str | None:
    """Extract arXiv paper ID from /abs/, /pdf/, or /html/ URLs."""
    path = (urlparse(url).path or "").removesuffix(".pdf")
    if m := search(_ARXIV_ID_RE, path, IGNORECASE):
        return m.group(1)
    return None


def parse_arxiv_atom_title(xml_text: str) -> str:
    """Extract the paper title from an arXiv Atom XML response."""
    if not xml_text:
        return ""
    entry_m = search(r"<entry>(.*?)</entry>", xml_text, IGNORECASE | DOTALL)
    if not entry_m:
        return ""
    title_m = search(r"<title>(.*?)</title>", entry_m.group(1), IGNORECASE | DOTALL)
    if not title_m:
        return ""
    return sub(r"\s+", " ", unescape(title_m.group(1))).strip()


def arxiv(url: str):
    """Resolve arXiv abstract/HTML/PDF links into direct PDF downloads with real paper titles."""
    paper_id = extract_arxiv_id(url)
    if not paper_id:
        raise DirectDownloadLinkException(
            "ERROR: No se encontró un ID de artículo válido en el enlace de arXiv."
        )

    title = ""
    try:
        with Session() as session:
            resp = session.get(
                f"https://export.arxiv.org/api/query?id_list={paper_id}",
                headers={"User-Agent": "NESS-Link/1.0"},
                timeout=8,
            )
            if resp.status_code == 200:
                title = parse_arxiv_atom_title(resp.text)
    except Exception:
        pass

    pdf_url = f"https://arxiv.org/pdf/{paper_id}.pdf"
    return {
        "url": pdf_url,
        "filename": clean_filename(title, f"arxiv_{paper_id.replace('/', '_')}", "pdf"),
    }
