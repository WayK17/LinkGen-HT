"""NESS Link — Modular direct download link extraction engine."""

from .exceptions import DirectDownloadLinkException
from .router import direct_link_generator

__all__ = ["DirectDownloadLinkException", "direct_link_generator"]
