"""Flask extensions and lightweight sliding-window rate limiter."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from functools import wraps
from typing import Callable

from flask import current_app, jsonify, render_template, request
from flask_login import LoginManager, current_user
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import MetaData, event
from sqlalchemy.engine import Engine

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

db = SQLAlchemy(metadata=MetaData(naming_convention=NAMING_CONVENTION))
migrate = Migrate()
login_manager = LoginManager()
csrf = CSRFProtect()


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record) -> None:
    """Ensure SQLite connections enforce foreign keys and ON DELETE CASCADE."""
    if type(dbapi_connection).__module__.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

login_manager.login_view = "auth.login"
login_manager.login_message = "Please sign in to access this page."
login_manager.login_message_category = "info"


class SlidingWindowLimiter:
    """Thread-safe in-memory sliding-window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._ops = 0

    def reset(self) -> None:
        """Clear all recorded rate-limit buckets (useful in tests)."""
        with self._lock:
            self._buckets.clear()
            self._ops = 0

    def _prune_stale_buckets(self, now: float) -> None:
        stale_keys = [
            k for k, dq in self._buckets.items() if not dq or (now - dq[-1]) > 3600
        ]
        for k in stale_keys:
            del self._buckets[k]

    def is_allowed(self, key: str, max_requests: int, window_seconds: int) -> tuple[bool, int]:
        """Check and record a hit. Returns (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            self._ops += 1
            if self._ops % 256 == 0:
                self._prune_stale_buckets(now)
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                return False, retry_after
            bucket.append(now)
            return True, 0

    def check_limit(
        self,
        key_prefix: str,
        max_requests: int,
        window_seconds: int,
    ):
        """Enforce rate limit inline and return a 429 response if exceeded, else None."""
        if not current_app.config.get("RATELIMIT_ENABLED", True):
            return None

        identity = (
            f"user:{current_user.get_id()}"
            if current_user.is_authenticated
            else f"ip:{request.remote_addr or 'unknown'}"
        )
        bucket_key = f"{key_prefix}:{identity}"
        allowed, retry_after = self.is_allowed(bucket_key, max_requests, window_seconds)
        if allowed:
            return None

        wants_json = (
            request.is_json
            or request.path.startswith("/api/")
            or "application/json" in request.headers.get("Accept", "")
        )
        if wants_json:
            response = jsonify(
                {
                    "ok": False,
                    "error": f"Too many requests. Please wait {retry_after} seconds and try again.",
                    "retry_after": retry_after,
                }
            )
            response.status_code = 429
            response.headers["Retry-After"] = str(retry_after)
            return response
        return (
            render_template(
                "errors/429.html",
                retry_after=retry_after,
            ),
            429,
        )

    def limit(
        self,
        max_requests: int,
        window_seconds: int,
        key_prefix: str = "global",
    ) -> Callable:
        """Decorator enforcing per-user/IP rate limits on a Flask route."""

        def decorator(func: Callable) -> Callable:
            @wraps(func)
            def wrapper(*args, **kwargs):
                blocked = self.check_limit(key_prefix, max_requests, window_seconds)
                if blocked is not None:
                    return blocked
                return func(*args, **kwargs)

            return wrapper

        return decorator


def get_json_dict() -> dict:
    """Safely parse request JSON body as a dictionary, returning {} for non-dict payloads."""
    raw = request.get_json(silent=True)
    return raw if isinstance(raw, dict) else {}


def clean_str(value: object, max_length: int | None = None) -> str:
    """Coerce a scalar request value to a trimmed string without throwing on non-strings."""
    if not isinstance(value, str):
        return ""
    cleaned = value.replace("\x00", "").strip()
    return cleaned[:max_length] if max_length is not None else cleaned


limiter = SlidingWindowLimiter()
