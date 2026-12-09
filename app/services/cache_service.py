"""Safe app-scoped TTL cache strictly for public, immutable reference data.

NEVER store user accounts, profiles, saved items, OTPs, or session state here.
Only public catalog counts, sector/career metadata, and public college/scholarship
reference lists are cached, scoped per Flask application instance with explicit
invalidation on seed updates.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import Any

from flask import current_app, has_app_context

_LOCK = threading.RLock()
DEFAULT_TTL_SECONDS = 300.0
_EXT_KEY = "pathmate_reference_cache"


def _get_store() -> dict[str, tuple[float, Any]] | None:
    if not has_app_context():
        return None
    store = current_app.extensions.get(_EXT_KEY)
    if store is None:
        store = {}
        current_app.extensions[_EXT_KEY] = store
    return store


def get_or_set(key: str, loader: Callable[[], Any], ttl: float = DEFAULT_TTL_SECONDS) -> Any:
    """Return cached public reference value for this app or compute and store it cleanly."""
    store = _get_store()
    if store is None:
        return loader()

    now = time.monotonic()
    with _LOCK:
        entry = store.get(key)
        if entry is not None:
            expires_at, value = entry
            if now < expires_at:
                return value

    value = loader()
    with _LOCK:
        store[key] = (time.monotonic() + ttl, value)
    return value


def invalidate_reference_cache(prefix: str | None = None) -> None:
    """Clear public reference cache entries for the active app."""
    store = _get_store()
    if store is None:
        return
    with _LOCK:
        if prefix is None:
            store.clear()
        else:
            for k in list(store.keys()):
                if k.startswith(prefix):
                    store.pop(k, None)
