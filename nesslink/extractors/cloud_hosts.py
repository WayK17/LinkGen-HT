"""Modern cloud & mirror host extractors (Buzzheavier, PixelDrain, SourceForge, GDFlix, HubDrive, HubCloud, Instagram)."""

from re import match
from urllib.parse import parse_qs, quote, urlparse

from cloudscraper import create_scraper
from lxml.etree import HTML
from requests import get

from ..config import Config, speed_string_to_bytes
from ..exceptions import DirectDownloadLinkException


def buzzheavier(url: str):
    """Direct download extractor for buzzheavier.com, bzzhr.co, and bzzhr.to."""
    pattern = r"^https?://(?:buzzheavier\.com|bzzhr\.(?:co|to))/[a-zA-Z0-9]+$"
    if not match(pattern, url):
        return url
    host = f"https://{urlparse(url).netloc}"

    def _bhscraper(session, target_url, folder=False):
        if "/download" not in target_url:
            target_url += "/download"
        target_url = target_url.strip()
        headers = {
            "referer": target_url.split("/download")[0],
            "hx-current-url": target_url.split("/download")[0],
            "hx-request": "true",
            "priority": "u=1, i",
        }
        try:
            response = session.get(target_url, headers=headers, allow_redirects=False)
            d_url = (
                response.headers.get("Hx-Redirect")
                or response.headers.get("location")
                or ""
            ).strip()
            if not d_url:
                if not folder:
                    raise DirectDownloadLinkException("ERROR: No download link found")
                return None
            return d_url
        except DirectDownloadLinkException:
            raise
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {str(e)}") from e

    with create_scraper() as session:
        page = session.get(url, timeout=15)
        if page.status_code == 403 and (
            page.headers.get("cf-mitigated") == "challenge"
            or "challenges.cloudflare.com" in page.text
        ):
            raise DirectDownloadLinkException(
                "ERROR: Buzzheavier requiere verificación anti-bot de Cloudflare "
                "desde este servidor; abre el enlace en tu navegador o usa AllDebrid/Debrid-Link."
            )
        tree = HTML(page.text)
        if link := tree.xpath("//a[contains(@hx-get, 'download')]/@hx-get"):
            hx_target = link[0].strip()
            if not hx_target.startswith("http"):
                hx_target = f"{host}{hx_target}"
            resolved = _bhscraper(session, hx_target)
            if resolved.rstrip("/") == url.rstrip("/"):
                raise DirectDownloadLinkException(
                    "ERROR: Buzzheavier bloqueó la extracción directa; abre el enlace en tu navegador."
                )
            return resolved
        if folders := tree.xpath("//tbody[@id='tbody']/tr"):
            details = {"contents": [], "title": "", "total_size": 0}
            for data in folders:
                try:
                    filename = data.xpath(".//a")[0].text.strip()
                    _id = data.xpath(".//a")[0].attrib.get("href", "").strip()
                    size = data.xpath(".//td[@class='text-center']/text()")[0].strip()
                    item_url = _bhscraper(session, f"{host}{_id}", True)
                    if not item_url:
                        continue
                    details["contents"].append(
                        {"path": "", "filename": filename, "url": item_url}
                    )
                    details["total_size"] += speed_string_to_bytes(size)
                except Exception:
                    continue
            if titles := tree.xpath("//span/text()"):
                details["title"] = titles[0].strip()
            if not details["contents"]:
                raise DirectDownloadLinkException("ERROR: No download link found")
            return details
        raise DirectDownloadLinkException("ERROR: No download link found")


def pixeldrain(url: str):
    try:
        code = url.rstrip("/").split("/")[-1].split("?", 1)[0]
        try:
            response = get("https://cdn.pixeldrain.eu.cc/", allow_redirects=True, timeout=10)
            if response.status_code < 400 and response.url:
                return response.url.rstrip("/") + "/" + code
        except Exception:
            pass
        return f"https://pixeldrain.com/api/file/{code}?download"
    except Exception as e:
        raise DirectDownloadLinkException("ERROR: Direct link not found") from e


def sourceforge(url: str):
    if not url.rstrip("/").endswith("/download"):
        url = f"{url.rstrip('/')}/download"
    with create_scraper() as session:
        res = session.get(
            url, headers={"Referer": url.rsplit("/", 2)[0] + "/"}, timeout=20
        )
        meta = [
            x
            for x in HTML(res.text).xpath("//meta[@http-equiv]/@content")
            if "url=http" in x
        ]
        if not meta:
            raise DirectDownloadLinkException("ERROR: File Not Found")
        res = session.get(
            meta[0].split("url=", 1)[1],
            headers={"Referer": url},
            allow_redirects=False,
            timeout=20,
        )
    if not (durl := res.headers.get("location", "")):
        raise DirectDownloadLinkException("ERROR: File Not Found")
    return durl


def _hubcloud_links(session, url: str):
    try:
        tree = HTML(session.get(url, timeout=20).text)
        if gen := tree.xpath("//a[@id='download']/@href"):
            tree = HTML(session.get(gen[0], timeout=20).text)
        return [
            h
            for h in tree.xpath("//a[contains(@class, 'btn-lg')]/@href")
            if h.startswith("http") and "vdplay" not in h
        ]
    except Exception:
        return []


def _first_alive(session, links):
    fallback = ""
    for durl in links:
        try:
            if "bzzhr.co" in durl or "bzzhr.to" in durl:
                return buzzheavier(durl)
            res = session.head(durl, timeout=15, allow_redirects=True)
            if inner := parse_qs(urlparse(res.url).query).get("link"):
                durl = inner[0]
                res = session.head(durl, timeout=15, allow_redirects=True)
            if res.status_code < 400 and "text/html" not in res.headers.get(
                "content-type", ""
            ):
                return durl
            fallback = fallback or durl
        except Exception:
            continue
    return fallback


def hubcloud(url: str):
    with create_scraper() as session:
        if durl := _first_alive(session, _hubcloud_links(session, url)):
            return durl
    raise DirectDownloadLinkException("ERROR: File Not Found or Expired")


def hubdrive(url: str):
    parsed = urlparse(url)
    file_id = parsed.path.rstrip("/").rsplit("/", 1)[-1]
    host = f"{parsed.scheme}://{parsed.netloc}"
    links = []
    with create_scraper() as session:
        tree = HTML(session.get(url, timeout=20).text)
        if "/packs/" in url:
            details = {
                "contents": [],
                "title": (tree.xpath("//title/text()") or [""])[0]
                .split("|")[-1]
                .strip(),
                "total_size": 0,
            }
            for row in tree.xpath("//div[contains(@class, 'pack-clean-file')]"):
                name = row.xpath(".//div[contains(@class, 'pack-clean-title')]/text()")
                size = row.xpath(".//div[contains(@class, 'pack-clean-size')]/text()")
                item = row.xpath(".//a[contains(@class, 'pack-clean-link')]/@href")
                if not name or not item:
                    continue
                details["contents"].append(
                    {
                        "path": "",
                        "filename": name[0].strip(),
                        "url": hubdrive(f"{host}{item[0]}"),
                    }
                )
                details["total_size"] += speed_string_to_bytes(
                    size[0].strip() if size else "0b"
                )
            if not details["contents"]:
                raise DirectDownloadLinkException("ERROR: No files found in pack")
            return details
        try:
            res = session.post(
                f"{host}/ajax.php?ajax=direct-download",
                data={"id": file_id},
                headers={"X-Requested-With": "XMLHttpRequest", "Referer": url},
                timeout=20,
            )
            if gd := res.json().get("data", {}).get("gd"):
                links.append(gd)
        except Exception:
            pass
        if mirror := tree.xpath("//a[contains(@href, 'hubcloud')]/@href"):
            links += _hubcloud_links(session, mirror[0])
        if durl := _first_alive(session, links):
            return durl
    raise DirectDownloadLinkException("ERROR: File Not Found or Expired")


def gdflix(url: str):
    with create_scraper() as session:
        res = session.get(url, timeout=20)
        tree = HTML(res.text)
        if "/pack/" in url:
            host = f"https://{urlparse(res.url).netloc}"
            details = {
                "contents": [],
                "title": (tree.xpath("//title/text()") or [""])[0]
                .split("|")[-1]
                .strip(),
                "total_size": 0,
            }
            for link in tree.xpath("//a[starts-with(@href, '/file/')]"):
                name, _, size = " ".join(link.itertext()).strip().rpartition("[")
                details["contents"].append(
                    {
                        "path": "",
                        "filename": name.strip(),
                        "url": gdflix(f"{host}{link.attrib['href']}"),
                    }
                )
                details["total_size"] += speed_string_to_bytes(size.strip("] "))
            if not details["contents"]:
                raise DirectDownloadLinkException("ERROR: No files found in pack")
            return details
        if not (instant := tree.xpath("//a[contains(@href, 'instant')]/@href")):
            raise DirectDownloadLinkException("ERROR: Instant DL link not found")
        res = session.get(instant[0], allow_redirects=False, timeout=20)
        if not (loc := res.headers.get("location", "").strip()):
            raise DirectDownloadLinkException("ERROR: File Not Found or Expired")
        if durl := parse_qs(urlparse(loc).query).get("url"):
            return durl[0]
        return loc


def instagram(link: str) -> str:
    api_url = Config.INSTADL_API or "https://instagramcdn.vercel.app"
    full_url = f"{api_url}/api/video?postUrl={quote(link)}"
    try:
        response = get(full_url, timeout=20)
        response.raise_for_status()
        data = response.json()
        if (
            data.get("status") == "success"
            and "data" in data
            and "videoUrl" in data["data"]
        ):
            return data["data"]["videoUrl"]
        raise DirectDownloadLinkException("ERROR: Failed to retrieve video URL.")
    except DirectDownloadLinkException:
        raise
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {e}") from e
