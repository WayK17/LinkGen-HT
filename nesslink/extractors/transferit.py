"""Transfer.it plaintext direct download extractor (MEGA cs API)."""

from base64 import b64decode
from re import search
from urllib.parse import quote

from requests import Session

from ..config import USER_AGENT
from ..exceptions import DirectDownloadLinkException


def transferit(url: str):
    """Extract plaintext direct download URL(s) from Transfer.it."""
    if "::" in url:
        _password = url.split("::")[-1]
        url = url.split("::")[-2]
    else:
        _password = ""

    m = search(r"transfer\.it/t/([A-Za-z0-9_-]+)", url)
    if not m:
        raise DirectDownloadLinkException("ERROR: Enlace de Transfer.it inválido.")
    xh = m.group(1)

    api_base = "https://g.api.mega.co.nz/cs"
    headers = {
        "User-Agent": USER_AGENT,
        "Referer": "https://transfer.it/",
        "Origin": "https://transfer.it",
        "Content-Type": "text/plain;charset=UTF-8",
    }

    def _b64url_decode(val):
        if not val or not isinstance(val, str):
            return ""
        pad = "=" * (-len(val) % 4)
        try:
            return b64decode(val.replace("-", "+").replace("_", "/") + pad).decode(
                "utf-8", errors="replace"
            )
        except Exception:
            return ""

    def _mega_error_msg(code):
        errors = {
            -2: "Argumento inválido en la solicitud a Transfer.it.",
            -9: "Transferencia no encontrada o expirada.",
            -11: "Acceso denegado (puede requerir contraseña).",
            -16: "Transferencia bloqueada o no disponible.",
            -18: "Transfer.it temporalmente no disponible, intenta de nuevo.",
        }
        return errors.get(code, f"Transfer.it devolvió código de error {code}.")

    with Session() as session:
        session.headers.update(headers)
        req_id = 1

        def _cs_call(payload, extra_params=None):
            nonlocal req_id
            params = {"id": req_id, "v": 3, "domain": "transferit", "bc": 1}
            if extra_params:
                params.update(extra_params)
            req_id += 1
            try:
                resp = session.post(api_base, params=params, json=payload, timeout=20)
                resp.raise_for_status()
                data = resp.json()
            except Exception as e:
                raise DirectDownloadLinkException(
                    f"ERROR: Fallo al contactar Transfer.it ({e.__class__.__name__})"
                ) from e
            if isinstance(data, int):
                raise DirectDownloadLinkException(f"ERROR: {_mega_error_msg(data)}")
            if not isinstance(data, list) or not data:
                raise DirectDownloadLinkException("ERROR: Respuesta vacía de Transfer.it.")
            first = data[0]
            if isinstance(first, int):
                raise DirectDownloadLinkException(f"ERROR: {_mega_error_msg(first)}")
            return first

        xi_req = {"a": "xi", "xh": xh}
        if _password:
            xi_req["pw"] = _password
        info = _cs_call([xi_req])
        title = _b64url_decode(info.get("t", "")) or xh

        x_params = {"x": xh}
        if _password:
            x_params["pw"] = _password
        tree = _cs_call([{"a": "f", "c": 1, "r": 1}], extra_params=x_params)
        nodes = tree.get("f", [])
        file_nodes = [n for n in nodes if n.get("t") == 0 and n.get("h")]
        if not file_nodes:
            raise DirectDownloadLinkException(
                "ERROR: No se encontraron archivos descargables en esta transferencia."
            )

        def _get_direct_url(node_handle, filename):
            res = _cs_call(
                [{"a": "g", "n": node_handle, "pt": 1, "g": 1, "ssl": 2}],
                extra_params=x_params,
            )
            dl_url = res.get("g")
            if not isinstance(dl_url, str) or not dl_url.startswith("http"):
                err = res.get("e")
                if isinstance(err, int):
                    raise DirectDownloadLinkException(f"ERROR: {_mega_error_msg(err)}")
                raise DirectDownloadLinkException(
                    "ERROR: No se pudo obtener el enlace directo de Transfer.it."
                )
            if filename:
                dl_url = f"{dl_url}/{quote(filename)}"
            return dl_url

        if len(file_nodes) == 1:
            direct_url = _get_direct_url(file_nodes[0]["h"], title)
            return {"url": direct_url, "filename": title}

        details = {"contents": [], "title": title, "total_size": 0, "header": ""}
        for idx, node in enumerate(file_nodes, start=1):
            fname = f"{title}_{idx}" if title else node["h"]
            direct_url = _get_direct_url(node["h"], fname)
            details["total_size"] += node.get("s", 0) or 0
            details["contents"].append(
                {"filename": fname, "path": title, "url": direct_url}
            )
        return details
