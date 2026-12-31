"""Thread-safe in-memory TTL cache for extracted links (hashed keys, skips passwords)."""

import copy
import hashlib
import threading
import time
from collections import OrderedDict

DEFAULT_TTL_SECONDS = 300  # 5 minutes
MAX_CACHE_ENTRIES = 128

_LOCK = threading.Lock()
_STORE: OrderedDict[str, tuple[float, object]] = OrderedDict()


def _hash_key(url: str) -> str:
    normalized = (url or "").strip()
    if not normalized or "::" in normalized:
        return ""
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def get_cached(url: str):
    """Return a deep copy of the cached result if still valid, else None."""
    key = _hash_key(url)
    if not key:
        return None
    now = time.monotonic()
    with _LOCK:
        entry = _STORE.get(key)
        if not entry:
            return None
        expires_at, value = entry
        if now >= expires_at:
            _STORE.pop(key, None)
            return None
        _STORE.move_to_end(key)
        return copy.deepcopy(value)


def set_cached(url: str, value, ttl: int = DEFAULT_TTL_SECONDS) -> None:
    """Store a deep copy of `value` with TTL expiration (never caches password URLs)."""
    key = _hash_key(url)
    if not key or value is None:
        return
    expires_at = time.monotonic() + max(1, int(ttl))
    with _LOCK:
        _STORE[key] = (expires_at, copy.deepcopy(value))
        _STORE.move_to_end(key)
        while len(_STORE) > MAX_CACHE_ENTRIES:
            _STORE.popitem(last=False)


def clear_cache() -> None:
    """Remove all entries from the cache."""
    with _LOCK:
        _STORE.clear()
