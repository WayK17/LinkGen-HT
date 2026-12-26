"""Custom exceptions for NESS Link extractors."""


class DirectDownloadLinkException(Exception):
    """Raised when an extractor cannot resolve a direct download URL."""
