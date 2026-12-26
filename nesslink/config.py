"""Centralized configuration and shared utilities for NESS Link."""

from os import environ
from re import match

PASSWORD_ERROR_MESSAGE = (
    "Este enlace está protegido por contraseña. Por favor, usa el formato: {0}::contraseña"
)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0"
)


class Config:
    FILELION_API = environ.get("FILELION_API", "")
    STREAMWISH_API = environ.get("STREAMWISH_API", "")
    DEBRID_LINK_API = environ.get("DEBRID_LINK_API", "")
    ALLDEBRID_API_KEY = environ.get("ALLDEBRID_API_KEY", "")
    ALLDEBRID_TIMEOUT = int(environ.get("ALLDEBRID_TIMEOUT", "120"))
    INSTADL_API = environ.get("INSTADL_API", "")
    TERABOX_NDUS = environ.get("TERABOX_NDUS", "") or environ.get("TERABOX_COOKIE", "")
    YTDLP_COOKIES_FILE = environ.get("YTDLP_COOKIES_FILE", "")


def speed_string_to_bytes(size_string):
    s = str(size_string).lower()
    if "kb" in s:
        return float(s.replace("kb", "").strip()) * 1024
    if "mb" in s:
        return float(s.replace("mb", "").strip()) * 1024 * 1024
    if "gb" in s:
        return float(s.replace("gb", "").strip()) * 1024 * 1024 * 1024
    if "tb" in s:
        return float(s.replace("tb", "").strip()) * 1024 * 1024 * 1024 * 1024
    return 0


def is_share_link(link: str) -> bool:
    return bool(
        match(
            r"https?:\/\/.+\.gdtot\.\S+|https?:\/\/(filepress|filebee|appdrive|driveapp|gdflix|driveseed|driveace|drivepro)\.\S+",
            link,
        )
    )
