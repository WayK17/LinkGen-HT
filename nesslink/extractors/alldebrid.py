"""AllDebrid v4 extractor (file hosters + magnet resolution)."""

from time import sleep, time
from urllib.parse import urlparse

from requests import Session

from ..config import Config, USER_AGENT
from ..exceptions import DirectDownloadLinkException

FRIENDLY_ERRORS = {
    "AUTH_BAD_APIKEY": "ALLDEBRID_API_KEY inválida.",
    "AUTH_BLOCKED": "La cuenta de AllDebrid está bloqueada.",
    "AUTH_USER_BANNED": "La cuenta de AllDebrid está suspendida.",
    "LINK_HOST_NOT_SUPPORTED": "Servidor no soportado por AllDebrid.",
    "LINK_HOST_LIMIT_REACHED": "Límite diario de AllDebrid alcanzado para este servidor.",
    "LINK_HOST_UNAVAILABLE": "Servidor temporalmente no disponible en AllDebrid.",
    "LINK_DOWN": "El archivo ya no está disponible.",
    "LINK_PASS_PROTECTED": "Enlace protegido con contraseña.",
    "LINK_TEMPORARY_UNAVAILABLE": "Enlace temporalmente no disponible.",
    "LINK_NOT_SUPPORTED": "Enlace no soportado por AllDebrid.",
    "MAGNET_INVALID_URI": "Enlace magnet inválido.",
    "MAGNET_TOO_MANY_ACTIVE": "Demasiados magnets activos en AllDebrid.",
}


def _call(session, method, endpoint, params=None, data=None):
    api_key = (Config.ALLDEBRID_API_KEY or "").strip()
    if not api_key:
        raise DirectDownloadLinkException("ERROR: ALLDEBRID_API_KEY no configurada.")
    req_params = {"agent": "nesslink", "apikey": api_key}
    if params:
        req_params.update(params)
    try:
        resp = session.request(method, endpoint, params=req_params, data=data, timeout=30)
        resp.raise_for_status()
        payload = resp.json()
    except Exception as e:
        raise DirectDownloadLinkException(
            f"ERROR: Fallo de red con AllDebrid ({e.__class__.__name__})"
        ) from e
    if not isinstance(payload, dict) or payload.get("status") != "success":
        err = (payload.get("error") or {}) if isinstance(payload, dict) else {}
        code = (err.get("code") or "UNKNOWN").strip()
        msg = FRIENDLY_ERRORS.get(code, err.get("message") or code)
        raise DirectDownloadLinkException(f"ERROR: AllDebrid — {msg}")
    return payload.get("data") or {}


def alldebrid_resolve(link: str):
    """Unlock a filehost URL or resolve a magnet URI via AllDebrid."""
    with Session() as session:
        session.headers.update({"User-Agent": USER_AGENT})

        if link.lower().startswith("magnet:"):
            return _resolve_magnet(session, link)

        data = _call(
            session,
            "GET",
            "https://api.alldebrid.com/v4/link/unlock",
            params={"link": link},
        )
        direct = data.get("link")
        filename = (
            data.get("filename")
            or urlparse(link).path.rstrip("/").rsplit("/", 1)[-1]
            or "archivo"
        )
        if isinstance(direct, str) and direct:
            return {"url": direct, "filename": filename}

        streams = data.get("streams") or []
        contents = []
        total_size = 0
        for s in streams:
            s_url = s.get("link") or s.get("url")
            if s_url:
                sz = int(s.get("filesize") or 0)
                total_size += sz
                contents.append(
                    {
                        "filename": s.get("filename")
                        or f"{filename} ({s.get('quality', 'stream')})",
                        "path": "",
                        "url": s_url,
                    }
                )
        if contents:
            return {
                "contents": contents,
                "title": filename,
                "total_size": total_size,
                "header": "",
            }
        raise DirectDownloadLinkException("ERROR: AllDebrid no devolvió un enlace válido.")


def _resolve_magnet(session, magnet: str):
    up = _call(
        session,
        "POST",
        "https://api.alldebrid.com/v4/magnet/upload",
        data=[("magnets[]", magnet)],
    )
    magnets = up.get("magnets") or []
    if not magnets or "error" in magnets[0]:
        raise DirectDownloadLinkException("ERROR: AllDebrid no pudo procesar el magnet.")
    magnet_id = magnets[0].get("id")
    name = magnets[0].get("name") or "torrent"
    deadline = time() + max(10, Config.ALLDEBRID_TIMEOUT)

    while True:
        st = _call(
            session,
            "POST",
            "https://api.alldebrid.com/v4.1/magnet/status",
            data=[("id", str(magnet_id))],
        ).get("magnets")
        if isinstance(st, list):
            st = st[0] if st else {}
        code = int((st or {}).get("statusCode", 0) or 0)
        if code == 4:
            break
        if code >= 5:
            raise DirectDownloadLinkException(
                f"ERROR: AllDebrid magnet falló (código {code})."
            )
        if time() >= deadline:
            raise DirectDownloadLinkException(
                "ERROR: Tiempo de espera agotado esperando a que AllDebrid descargue el magnet."
            )
        sleep(3)

    files_data = _call(
        session,
        "POST",
        "https://api.alldebrid.com/v4/magnet/files",
        data=[("id[]", str(magnet_id))],
    ).get("magnets") or []
    raw_nodes = (files_data[0].get("files") or []) if files_data else []

    flat = []

    def _walk(nodes, prefix=""):
        for node in nodes:
            if not isinstance(node, dict):
                continue
            if isinstance(node.get("e"), list):
                _walk(node["e"], f"{prefix}{node.get('n', '')}/")
            elif node.get("l"):
                flat.append(
                    {
                        "filename": node.get("n", "archivo"),
                        "path": prefix.strip("/"),
                        "size": int(node.get("s") or 0),
                        "ad_link": node["l"],
                    }
                )

    _walk(raw_nodes)

    details = {"contents": [], "title": name, "total_size": 0, "header": ""}
    for entry in flat:
        unlocked = _call(
            session,
            "POST",
            "https://api.alldebrid.com/v4/link/unlock",
            data=[("link", entry["ad_link"])],
        )
        if unlocked.get("link"):
            details["contents"].append(
                {
                    "filename": unlocked.get("filename") or entry["filename"],
                    "path": entry["path"],
                    "url": unlocked["link"],
                }
            )
            details["total_size"] += int(unlocked.get("filesize") or entry["size"] or 0)

    if not details["contents"]:
        raise DirectDownloadLinkException(
            "ERROR: AllDebrid no devolvió archivos descargables."
        )
    if len(details["contents"]) == 1:
        return {
            "url": details["contents"][0]["url"],
            "filename": details["contents"][0]["filename"],
        }
    return details
