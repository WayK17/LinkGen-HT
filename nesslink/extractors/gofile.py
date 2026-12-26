"""GoFile extractor with dynamic X-Website-Token calculation."""

from functools import lru_cache
from hashlib import sha256
from os import path as ospath
from re import search, sub
from time import time

from requests import Session, get

from ..config import PASSWORD_ERROR_MESSAGE, USER_AGENT
from ..exceptions import DirectDownloadLinkException


@lru_cache(1)
def _gofile_salt(_slot):
    try:
        js = get("https://gofile.io/js/wt.obf.js", timeout=15).text
        js = sub(r"\\x([0-9a-f]{2})", lambda m: chr(int(m[1], 16)), js)
        if salt := search(r"'([0-9a-f]{14})'", js[js.index("generateWT") :]):
            return salt[1]
    except Exception:
        pass
    return "12af056dacea0b"


def gofile(url: str):
    try:
        if "::" in url:
            _password = sha256(url.split("::")[-1].encode("utf-8")).hexdigest()
            url = url.split("::")[-2]
        else:
            _password = ""
        _id = url.rstrip("/").split("/")[-1]
    except Exception as e:
        raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}")

    def __add_content_item(node, folder_path, details):
        if not folder_path:
            folder_path = details["title"]
        size = node.get("size", 0)
        if isinstance(size, str) and size.isdigit():
            size = float(size)
        details["total_size"] += size or 0
        details["contents"].append(
            {
                "path": ospath.join(folder_path),
                "filename": node["name"],
                "url": node["link"],
            }
        )
        return folder_path

    def __get_token(session):
        headers = {
            "User-Agent": USER_AGENT,
            "Accept-Encoding": "gzip, deflate, br",
            "Accept": "*/*",
            "Connection": "keep-alive",
        }
        __res = session.post(
            "https://api.gofile.io/accounts", headers=headers, timeout=15
        ).json()
        if __res.get("status") != "ok":
            raise DirectDownloadLinkException("ERROR: Failed to get token.")
        return __res["data"]["token"]

    def __fetch_links(session, content_id, folder_path=""):
        _url = f"https://api.gofile.io/contents/{content_id}?cache=true"
        time_slot = int(time()) // 14400
        raw = f"{USER_AGENT}::en-US::{token}::{time_slot}::{_gofile_salt(time_slot)}"
        wt = sha256(raw.encode()).hexdigest()
        headers = {
            "User-Agent": USER_AGENT,
            "Accept-Encoding": "gzip, deflate, br",
            "Accept": "*/*",
            "Connection": "keep-alive",
            "Authorization": f"Bearer {token}",
            "X-Website-Token": wt,
            "X-BL": "en-US",
        }
        if _password:
            _url += f"&password={_password}"
        try:
            _json = session.get(_url, headers=headers, timeout=15).json()
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}")

        status = _json.get("status", "")
        if "error-passwordRequired" in status:
            raise DirectDownloadLinkException(
                f"ERROR:\n{PASSWORD_ERROR_MESSAGE.format(url)}"
            )
        if "error-passwordWrong" in status:
            raise DirectDownloadLinkException("ERROR: This password is wrong !")
        if "error-notFound" in status:
            raise DirectDownloadLinkException("ERROR: File not found on gofile's server")
        if "error-notPublic" in status:
            raise DirectDownloadLinkException("ERROR: This folder is not public")

        data = _json["data"]
        if not details["title"]:
            details["title"] = data["name"] if data["type"] == "folder" else content_id

        if "children" not in data:
            __add_content_item(data, folder_path, details)
            return

        for content in data["children"].values():
            if content["type"] == "folder":
                if not content.get("public", True):
                    continue
                base = folder_path if folder_path else details["title"]
                __fetch_links(session, content["id"], ospath.join(base, content["name"]))
            else:
                folder_path = __add_content_item(content, folder_path, details)

    details = {"contents": [], "title": "", "total_size": 0}
    with Session() as session:
        try:
            token = __get_token(session)
        except Exception as e:
            raise DirectDownloadLinkException(f"ERROR: {e.__class__.__name__}")
        details["header"] = [f"Cookie: accountToken={token}"]
        try:
            __fetch_links(session, _id)
        except Exception as e:
            raise DirectDownloadLinkException(e)

    if len(details["contents"]) == 1:
        return {
            "url": details["contents"][0]["url"],
            "filename": details["contents"][0]["filename"],
            "header": details["header"],
        }
    return details
