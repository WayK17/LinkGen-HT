"""Optional Debrid-Link resolver."""

from os import path as ospath

from cloudscraper import create_scraper

from ..config import Config
from ..exceptions import DirectDownloadLinkException


def debrid_link(url: str):
    with create_scraper() as session:
        resp = session.post(
            f"https://debrid-link.com/api/v2/downloader/add?access_token={Config.DEBRID_LINK_API}",
            data={"url": url},
            timeout=20,
        ).json()
    if not resp.get("success"):
        raise DirectDownloadLinkException(
            f"ERROR: {resp.get('error')} & ERROR ID: {resp.get('error_id')}"
        )
    value = resp.get("value")
    if isinstance(value, dict):
        return {
            "url": value["downloadUrl"],
            "filename": value.get("name", ""),
        }
    if isinstance(value, list):
        details = {
            "contents": [],
            "title": ospath.basename(url.rstrip("/")),
            "total_size": 0,
        }
        for dl in value:
            if dl.get("expired", False):
                continue
            details["contents"].append(
                {
                    "path": ospath.join(details["title"]),
                    "filename": dl["name"],
                    "url": dl["downloadUrl"],
                }
            )
            if "size" in dl:
                details["total_size"] += dl["size"]
        return details
    raise DirectDownloadLinkException("ERROR: Respuesta inesperada de Debrid-Link.")
