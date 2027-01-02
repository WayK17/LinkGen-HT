"""Transfer.it plaintext direct download extractor (MEGA cs API + real filename decryption)."""

import json
from base64 import b64decode
from re import search
from urllib.parse import quote

from requests import Session

from ..config import USER_AGENT
from ..exceptions import DirectDownloadLinkException

# Standard AES S-box & inverse S-box for zero-dependency AES-128-CBC attribute decryption
_SBOX = (
    0x63, 0x7C, 0x77, 0x7B, 0xF2, 0x6B, 0x6F, 0xC5, 0x30, 0x01, 0x67, 0x2B, 0xFE, 0xD7, 0xAB, 0x76,
    0xCA, 0x82, 0xC9, 0x7D, 0xFA, 0x59, 0x47, 0xF0, 0xAD, 0xD4, 0xA2, 0xAF, 0x9C, 0xA4, 0x72, 0xC0,
    0xB7, 0xFD, 0x93, 0x26, 0x36, 0x3F, 0xF7, 0xCC, 0x34, 0xA5, 0xE5, 0xF1, 0x71, 0xD8, 0x31, 0x15,
    0x04, 0xC7, 0x23, 0xC3, 0x18, 0x96, 0x05, 0x9A, 0x07, 0x12, 0x80, 0xE2, 0xEB, 0x27, 0xB2, 0x75,
    0x09, 0x83, 0x2C, 0x1A, 0x1B, 0x6E, 0x5A, 0xA0, 0x52, 0x3B, 0xD6, 0xB3, 0x29, 0xE3, 0x2F, 0x84,
    0x53, 0xD1, 0x00, 0xED, 0x20, 0xFC, 0xB1, 0x5B, 0x6A, 0xCB, 0xBE, 0x39, 0x4A, 0x4C, 0x58, 0xCF,
    0xD0, 0xEF, 0xAA, 0xFB, 0x43, 0x4D, 0x33, 0x85, 0x45, 0xF9, 0x02, 0x7F, 0x50, 0x3C, 0x9F, 0xA8,
    0x51, 0xA3, 0x40, 0x8F, 0x92, 0x9D, 0x38, 0xF5, 0xBC, 0xB6, 0xDA, 0x21, 0x10, 0xFF, 0xF3, 0xD2,
    0xCD, 0x0C, 0x13, 0xEC, 0x5F, 0x97, 0x44, 0x17, 0xC4, 0xA7, 0x7E, 0x3D, 0x64, 0x5D, 0x19, 0x73,
    0x60, 0x81, 0x4F, 0xDC, 0x22, 0x2A, 0x90, 0x88, 0x46, 0xEE, 0xB8, 0x14, 0xDE, 0x5E, 0x0B, 0xDB,
    0xE0, 0x32, 0x3A, 0x0A, 0x49, 0x06, 0x24, 0x5C, 0xC2, 0xD3, 0xAC, 0x62, 0x91, 0x95, 0xE4, 0x79,
    0xE7, 0xC8, 0x37, 0x6D, 0x8D, 0xD5, 0x4E, 0xA9, 0x6C, 0x56, 0xF4, 0xEA, 0x65, 0x7A, 0xAE, 0x08,
    0xBA, 0x78, 0x25, 0x2E, 0x1C, 0xA6, 0xB4, 0xC6, 0xE8, 0xDD, 0x74, 0x1F, 0x4B, 0xBD, 0x8B, 0x8A,
    0x70, 0x3E, 0xB5, 0x66, 0x48, 0x03, 0xF6, 0x0E, 0x61, 0x35, 0x57, 0xB9, 0x86, 0xC1, 0x1D, 0x9E,
    0xE1, 0xF8, 0x98, 0x11, 0x69, 0xD9, 0x8E, 0x94, 0x9B, 0x1E, 0x87, 0xE9, 0xCE, 0x55, 0x28, 0xDF,
    0x8C, 0xA1, 0x89, 0x0D, 0xBF, 0xE6, 0x42, 0x68, 0x41, 0x99, 0x2D, 0x0F, 0xB0, 0x54, 0xBB, 0x16,
)
_INV_SBOX = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i
_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36)


def _gmul(a: int, b: int) -> int:
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p


def _expand_key_128(key: bytes) -> list[list[int]]:
    rk = [list(key)]
    for r in range(10):
        prev = rk[-1]
        t = [_SBOX[prev[13]] ^ _RCON[r], _SBOX[prev[14]], _SBOX[prev[15]], _SBOX[prev[12]]]
        w0 = [prev[i] ^ t[i] for i in range(4)]
        w1 = [prev[4 + i] ^ w0[i] for i in range(4)]
        w2 = [prev[8 + i] ^ w1[i] for i in range(4)]
        w3 = [prev[12 + i] ^ w2[i] for i in range(4)]
        rk.append(w0 + w1 + w2 + w3)
    return rk


def _aes128_decrypt_block(block: bytes, rk: list[list[int]]) -> bytes:
    s = [block[i] ^ rk[10][i] for i in range(16)]
    for rnd in range(9, 0, -1):
        # InvShiftRows
        s = [
            s[0], s[13], s[10], s[7],
            s[4], s[1], s[14], s[11],
            s[8], s[5], s[2], s[15],
            s[12], s[9], s[6], s[3],
        ]
        # InvSubBytes + AddRoundKey
        k = rk[rnd]
        s = [_INV_SBOX[s[i]] ^ k[i] for i in range(16)]
        # InvMixColumns
        out = [0] * 16
        for c in range(0, 16, 4):
            a0, a1, a2, a3 = s[c], s[c + 1], s[c + 2], s[c + 3]
            out[c] = _gmul(a0, 14) ^ _gmul(a1, 11) ^ _gmul(a2, 13) ^ _gmul(a3, 9)
            out[c + 1] = _gmul(a0, 9) ^ _gmul(a1, 14) ^ _gmul(a2, 11) ^ _gmul(a3, 13)
            out[c + 2] = _gmul(a0, 13) ^ _gmul(a1, 9) ^ _gmul(a2, 14) ^ _gmul(a3, 11)
            out[c + 3] = _gmul(a0, 11) ^ _gmul(a1, 13) ^ _gmul(a2, 9) ^ _gmul(a3, 14)
        s = out
    # Final round
    s = [
        s[0], s[13], s[10], s[7],
        s[4], s[1], s[14], s[11],
        s[8], s[5], s[2], s[15],
        s[12], s[9], s[6], s[3],
    ]
    k0 = rk[0]
    return bytes(_INV_SBOX[s[i]] ^ k0[i] for i in range(16))


def _aes128_cbc_decrypt(data: bytes, key: bytes) -> bytes:
    rk = _expand_key_128(key)
    prev = bytes(16)
    out = bytearray()
    for off in range(0, len(data) - (len(data) % 16), 16):
        blk = data[off : off + 16]
        dec = _aes128_decrypt_block(blk, rk)
        out.extend(dec[i] ^ prev[i] for i in range(16))
        prev = blk
    return bytes(out)


def _b64url_bytes(val: str) -> bytes:
    if not val or not isinstance(val, str):
        return b""
    pad = "=" * (-len(val) % 4)
    try:
        return b64decode(val.replace("-", "+").replace("_", "/") + pad)
    except Exception:
        return b""


def decrypt_mega_attr(attr_b64: str, key_b64: str) -> dict:
    """Decrypt a Transfer.it/MEGA node `a` attribute using its plaintext `k` node key."""
    a_raw = _b64url_bytes(attr_b64)
    k_raw = _b64url_bytes(key_b64)
    if len(a_raw) < 16 or len(k_raw) < 16:
        return {}
    if len(k_raw) >= 32:
        aes_key = bytes(k_raw[i] ^ k_raw[i + 16] for i in range(16))
    else:
        aes_key = k_raw[:16]
    try:
        dec = _aes128_cbc_decrypt(a_raw, aes_key).rstrip(b"\x00")
        if dec.startswith(b"MEGA"):
            return json.loads(dec[4:].decode("utf-8", errors="replace"))
    except Exception:
        pass
    return {}


def transferit(url: str):
    """Extract plaintext direct download URL(s) from Transfer.it preserving real filenames."""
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
        return _b64url_bytes(val).decode("utf-8", errors="replace")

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

        def _node_filename(node, fallback_name):
            attr = decrypt_mega_attr(node.get("a", ""), node.get("k", ""))
            real_name = (attr.get("n") or "").strip()
            return real_name or fallback_name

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
            fname = _node_filename(file_nodes[0], title)
            direct_url = _get_direct_url(file_nodes[0]["h"], fname)
            res = {"url": direct_url, "filename": fname}
            if isinstance(file_nodes[0].get("s"), int) and file_nodes[0]["s"] > 0:
                res["size"] = file_nodes[0]["s"]
            return res

        details = {"contents": [], "title": title, "total_size": 0, "header": ""}
        for idx, node in enumerate(file_nodes, start=1):
            fname = _node_filename(node, f"{title}_{idx}")
            dl_url = _get_direct_url(node["h"], fname)
            details["contents"].append(
                {"filename": fname, "path": title, "url": dl_url}
            )
            details["total_size"] += node.get("s", 0) or 0
        return details
