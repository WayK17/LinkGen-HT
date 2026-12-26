"""Native TeraBox share/list + CDN redirect extractor."""

from os import environ
from re import search
from urllib.parse import parse_qs, urlparse

from requests import Session

from ..exceptions import DirectDownloadLinkException


def terabox(url: str):
    """Extract direct CDN download URLs from TeraBox using its native share/list API."""
    if "/file/" in url:
        return url

    ndus = (environ.get("TERABOX_NDUS") or environ.get("TERABOX_COOKIE") or "").strip()
    if ndus.startswith("ndus="):
        ndus = ndus[5:]

    tb_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
    }

    with Session() as session:
        session.headers.update(tb_headers)
        if ndus:
            for d in (".1024tera.com", ".terabox.app", ".terabox.com"):
                session.cookies.set("ndus", ndus, domain=d)

        try:
            page_resp = session.get(url, timeout=20, allow_redirects=True)
            page_resp.raise_for_status()
        except Exception as e:
            raise DirectDownloadLinkException(
                f"ERROR: No se pudo conectar con TeraBox ({e.__class__.__name__})"
            ) from e

        parsed = urlparse(page_resp.url)
        domain = parsed.netloc or "www.1024tera.com"
        surl = parse_qs(parsed.query).get("surl", [""])[0]
        if not surl and "/s/" in urlparse(url).path:
            surl = urlparse(url).path.split("/s/")[1].split("/")[0].split("?")[0]
            if surl.startswith("1"):
                surl = surl[1:]

        if not surl:
            raise DirectDownloadLinkException(
                "ERROR: Enlace de TeraBox inválido (sin surl)."
            )

        m_js = search(r'fn%28%22([A-F0-9]+)%22%29', page_resp.text) or search(
            r'"jsToken"\s*:\s*"([A-F0-9]+)"', page_resp.text
        )
        if not m_js:
            raise DirectDownloadLinkException(
                "ERROR: TeraBox no devolvió jsToken (enlace inválido o verificación requerida)."
            )
        js_token = m_js.group(1)

        api_host = "dm.terabox.app" if ndus else domain
        list_headers = {
            "Referer": f"https://{api_host}/sharing/link?surl={surl}",
            "X-Requested-With": "XMLHttpRequest",
            "Origin": f"https://{api_host}",
        }
        if ndus:
            list_headers["Cookie"] = f"ndus={ndus}"

        def _fetch_list(dir_path=""):
            params = {
                "app_id": "250528",
                "web": "1",
                "channel": "dubox",
                "clienttype": "0",
                "jsToken": js_token,
                "shorturl": surl,
                "root": "0" if dir_path else "1",
            }
            if dir_path:
                params["dir"] = dir_path
            try:
                r = session.get(
                    f"https://{api_host}/share/list",
                    params=params,
                    headers=list_headers,
                    timeout=20,
                )
                return r.json()
            except Exception as e:
                raise DirectDownloadLinkException(
                    f"ERROR: Fallo al consultar la lista de TeraBox ({e.__class__.__name__})"
                ) from e

        data = _fetch_list()
        if data.get("errno") != 0:
            raise DirectDownloadLinkException(
                f"ERROR: TeraBox devolvió error {data.get('errno')} ({data.get('errmsg', 'desconocido')})."
            )

        raw_files = data.get("list") or []
        if not raw_files:
            raise DirectDownloadLinkException(
                "ERROR: No se encontraron archivos en este enlace de TeraBox."
            )

        if len(raw_files) == 1 and str(raw_files[0].get("isdir")) == "1":
            sub = _fetch_list(raw_files[0].get("path", ""))
            if sub.get("errno") == 0 and sub.get("list"):
                raw_files = sub["list"]

        def _resolve_fast_cdn(dlink):
            if not dlink:
                return ""
            try:
                h = session.head(
                    dlink, headers=list_headers, allow_redirects=False, timeout=15
                )
                loc = h.headers.get("Location")
                if loc and loc.startswith("http"):
                    return loc
            except Exception:
                pass
            return dlink

        details = {"contents": [], "title": "", "total_size": 0, "header": ""}
        for item in raw_files:
            if str(item.get("isdir")) == "1":
                continue
            fname = item.get("server_filename") or "archivo_terabox"
            dlink = _resolve_fast_cdn(item.get("dlink", ""))
            details["total_size"] += int(item.get("size") or 0)
            details["contents"].append(
                {"path": item.get("path", ""), "filename": fname, "url": dlink}
            )

        if not details["contents"]:
            raise DirectDownloadLinkException(
                "ERROR: No hay archivos descargables en este enlace de TeraBox."
            )

        if not any(c["url"] for c in details["contents"]):
            first_name = details["contents"][0]["filename"]
            raise DirectDownloadLinkException(
                f"ERROR: Archivo encontrado ({first_name}), pero TeraBox requiere configurar la variable de entorno TERABOX_NDUS (cookie 'ndus' de una cuenta de TeraBox) para generar enlaces directos rápidos."
            )

        details["title"] = details["contents"][0]["filename"]
        if len(details["contents"]) == 1:
            return {
                "url": details["contents"][0]["url"],
                "filename": details["contents"][0]["filename"],
            }
        return details
