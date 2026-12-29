"""MediaFire single-file and folder extractor."""

from base64 import b64decode
from os import path as ospath
from re import findall, search
from urllib.parse import urlparse

from cloudscraper import create_scraper
from lxml.etree import HTML
from requests import get as requests_get
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from ..config import PASSWORD_ERROR_MESSAGE
from ..exceptions import DirectDownloadLinkException


def fetch_mediafire_file_info(url: str) -> dict | None:
    """Fetch public file metadata via MediaFire's official API v1.5 (no Cloudflare challenge)."""
    m = search(r"mediafire\.com/(?:file|file_premium|download)/([a-zA-Z0-9]+)", url)
    if not m:
        return None
    quick_key = m.group(1)
    try:
        r = requests_get(
            f"https://www.mediafire.com/api/1.5/file/get_info.php?quick_key={quick_key}&response_format=json",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10,
        )
        if r.status_code != 200:
            return None
        info = (r.json().get("response") or {}).get("file_info") or {}
        if not info.get("filename"):
            return None
        size = 0
        try:
            size = int(info.get("size") or 0)
        except (ValueError, TypeError):
            pass
        return {
            "url": url,
            "filename": info["filename"],
            "size": size,
            "hash": info.get("hash") or "",
            "external_only": True,
            "notice": (
                "MediaFire activó verificación anti-bot (Cloudflare) desde este servidor. "
                "Abre el archivo directamente en tu navegador para descargarlo."
            ),
        }
    except Exception:
        return None


def extract_mediafire_from_html(html):
    """Extract (direct_url, filename) from a parsed lxml MediaFire HTML tree."""
    filename = ""
    if fn := html.xpath('//div[@class="dl-info"]//div[@class="filename"]/text()'):
        filename = fn[0].strip()
    elif fn := html.xpath('//div[@class="dl-btn-label"]/@title'):
        filename = fn[0].strip()

    for btn in html.xpath('//a[@id="downloadButton" or @aria-label="Download file"]'):
        scrambled = btn.attrib.get("data-scrambled-url", "").strip()
        if scrambled:
            try:
                pad = "=" * (-len(scrambled) % 4)
                decoded = (
                    b64decode(scrambled + pad).decode("utf-8", errors="ignore").strip()
                )
                if decoded.startswith(("http://", "https://", "//")):
                    return decoded, filename
            except Exception:
                pass
        href = btn.attrib.get("href", "").strip()
        if href and href != "#" and not href.startswith("javascript:"):
            return href, filename
    return None, filename


def mediafire(url: str, session=None):
    if "/folder/" in url:
        return mediafire_folder(url)
    if "::" in url:
        _password = url.split("::")[-1]
        url = url.split("::")[-2]
    else:
        _password = ""
    if final_link := findall(
        r"https?:\/\/download\d+\.mediafire\.com\/\S+\/\S+\/\S+", url
    ):
        return final_link[0]

    def _repair_download(repair_url, sess):
        try:
            html = HTML(sess.get(repair_url).text)
            if new_link := html.xpath('//a[@id="continue-btn"]/@href'):
                return mediafire(f"https://mediafire.com/{new_link[0]}")
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e

    if session is None:
        session = create_scraper()
        parsed_url = urlparse(url)
        url = f"{parsed_url.scheme}://{parsed_url.netloc}{parsed_url.path}"
    try:
        resp = session.get(url)
        if resp.status_code == 403 or (
            "Just a moment..." in resp.text and "action=check" in resp.url
        ):
            session.close()
            if meta := fetch_mediafire_file_info(url):
                return meta
            raise DirectDownloadLinkException(
                "ERROR: MediaFire solicitó verificación anti-bot (Cloudflare HTTP 403). Ábrelo directamente en tu navegador."
            )
        html = HTML(resp.text)
    except DirectDownloadLinkException:
        raise
    except Exception as e:
        session.close()
        raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
    if error := html.xpath('//p[@class="notranslate"]/text()'):
        session.close()
        raise DirectDownloadLinkException(f"ERROR: {error[0]}")
    if html.xpath("//div[@class='passwordPrompt']"):
        if not _password:
            session.close()
            raise DirectDownloadLinkException(
                f"ERROR: {PASSWORD_ERROR_MESSAGE}".format(url)
            )
        try:
            html = HTML(session.post(url, data={"downloadp": _password}).text)
        except Exception as e:
            session.close()
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}") from e
        if html.xpath("//div[@class='passwordPrompt']"):
            session.close()
            raise DirectDownloadLinkException("ERROR: Wrong password.")
    direct_url, filename = extract_mediafire_from_html(html)
    if not direct_url:
        if repair_link := html.xpath("//a[@class='retry']/@href"):
            return _repair_download(repair_link[0], session)
        session.close()
        raise DirectDownloadLinkException(
            "ERROR: No links found in this page Try Again"
        )
    if direct_url.startswith("//"):
        final_url = f"https://{direct_url[2:]}"
        if _password:
            final_url += f"::{_password}"
        return mediafire(final_url, session)
    session.close()
    if filename:
        return {"url": direct_url, "filename": filename}
    return direct_url


def mediafire_folder(url: str):
    if "::" in url:
        _password = url.split("::")[-1]
        url = url.split("::")[-2]
    else:
        _password = ""
    try:
        raw = url.split("/", 4)[-1]
        folderkey = raw.split("/", 1)[0].split(",")
    except Exception:
        raise DirectDownloadLinkException("ERROR: Could not parse ")
    if len(folderkey) == 1:
        folderkey = folderkey[0]
    details = {"contents": [], "title": "", "total_size": 0, "header": ""}

    session = create_scraper()
    adapter = HTTPAdapter(
        max_retries=Retry(total=10, read=10, connect=10, backoff_factor=0.3)
    )
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session = create_scraper(
        browser={"browser": "firefox", "platform": "windows", "mobile": False},
        delay=10,
        sess=session,
    )
    folder_infos = []

    def __get_info(fk):
        try:
            if isinstance(fk, list):
                fk = ",".join(fk)
            _json = session.post(
                "https://www.mediafire.com/api/1.5/folder/get_info.php",
                data={
                    "recursive": "yes",
                    "folder_key": fk,
                    "response_format": "json",
                },
            ).json()
        except Exception as e:
            raise DirectDownloadLinkException(
                f"ERROR: {e.__class__.__name__} While getting info"
            )
        _res = _json["response"]
        if "folder_infos" in _res:
            folder_infos.extend(_res["folder_infos"])
        elif "folder_info" in _res:
            folder_infos.append(_res["folder_info"])
        elif "message" in _res:
            raise DirectDownloadLinkException(f"ERROR: {_res['message']}")
        else:
            raise DirectDownloadLinkException("ERROR: something went wrong!")

    try:
        __get_info(folderkey)
    except Exception as e:
        raise DirectDownloadLinkException(e)

    details["title"] = folder_infos[0]["name"]

    def __scraper(file_url):
        s = create_scraper()
        parsed_url = urlparse(file_url)
        file_url = f"{parsed_url.scheme}://{parsed_url.netloc}{parsed_url.path}"

        def __repair_download(rurl):
            try:
                html = HTML(s.get(rurl).text)
                if new_link := html.xpath('//a[@id="continue-btn"]/@href'):
                    return __scraper(f"https://mediafire.com/{new_link[0]}")
            except Exception:
                return None

        try:
            html = HTML(s.get(file_url).text)
        except Exception:
            return None
        if html.xpath("//div[@class='passwordPrompt']"):
            if not _password:
                raise DirectDownloadLinkException(
                    f"ERROR: {PASSWORD_ERROR_MESSAGE}".format(file_url)
                )
            try:
                html = HTML(s.post(file_url, data={"downloadp": _password}).text)
            except Exception:
                return None
            if html.xpath("//div[@class='passwordPrompt']"):
                return None
        direct_url, _ = extract_mediafire_from_html(html)
        if direct_url:
            if direct_url.startswith("//"):
                return __scraper(f"https:{direct_url}")
            return direct_url
        if repair_link := html.xpath("//a[@class='retry']/@href"):
            return __repair_download(repair_link[0])

    def __get_content(fk, folder_path="", content_type="folders"):
        try:
            _json = session.get(
                "https://www.mediafire.com/api/1.5/folder/get_content.php",
                params={
                    "content_type": content_type,
                    "folder_key": fk,
                    "response_format": "json",
                },
            ).json()
        except Exception as e:
            raise DirectDownloadLinkException(
                f"ERROR: {e.__class__.__name__} While getting content"
            )
        _res = _json["response"]
        if "message" in _res:
            raise DirectDownloadLinkException(f"ERROR: {_res['message']}")
        _folder_content = _res["folder_content"]
        if content_type == "folders":
            for folder in _folder_content["folders"]:
                new_path = (
                    ospath.join(folder_path, folder["name"])
                    if folder_path
                    else ospath.join(folder["name"])
                )
                __get_content(folder["folderkey"], new_path)
            __get_content(fk, folder_path, "files")
        else:
            for file in _folder_content["files"]:
                if not (_url := __scraper(file["links"]["normal_download"])):
                    continue
                if not folder_path:
                    folder_path = details["title"]
                size = file.get("size", 0)
                if isinstance(size, str) and size.isdigit():
                    size = float(size)
                details["total_size"] += size or 0
                details["contents"].append(
                    {
                        "filename": file["filename"],
                        "path": ospath.join(folder_path),
                        "url": _url,
                    }
                )

    try:
        for folder in folder_infos:
            __get_content(folder["folderkey"], folder["name"])
    except Exception as e:
        raise DirectDownloadLinkException(e)
    finally:
        session.close()
    if len(details["contents"]) == 1:
        return {
            "url": details["contents"][0]["url"],
            "filename": details["contents"][0]["filename"],
        }
    return details
