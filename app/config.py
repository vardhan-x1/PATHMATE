"""Application configuration classes for PATHMATE."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

_POSTGRES_PREFIXES = (
    "postgresql://",
    "postgresql+psycopg://",
    "postgresql+psycopg2://",
)


def normalize_database_url(raw_url: str | None = None) -> str:
    """Resolve DATABASE_URL for Neon/PostgreSQL with SQLite fallback when unset."""
    value = (
        raw_url if raw_url is not None else (os.environ.get("DATABASE_URL") or "")
    ).strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1].strip()

    if value:
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+psycopg://", 1)
        if value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    instance_dir = BASE_DIR / "instance"
    instance_dir.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{instance_dir / 'pathmate.db'}"


def is_postgres_uri(uri: str) -> bool:
    """Return True when the SQLAlchemy URI targets PostgreSQL."""
    return (uri or "").startswith(_POSTGRES_PREFIXES)


def build_engine_options(database_uri: str) -> dict:
    """Build SQLAlchemy engine options tailored for Neon/PostgreSQL vs SQLite."""
    if not is_postgres_uri(database_uri):
        return {}

    options: dict = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
        "pool_size": 5,
        "max_overflow": 10,
        "pool_timeout": 10,
    }
    parsed = urlparse(database_uri)
    query_params = parse_qs(parsed.query)
    host = (parsed.hostname or "").strip().lower()
    if "sslmode" not in query_params and host not in {"localhost", "127.0.0.1", "::1"}:
        options["connect_args"] = {"sslmode": "require"}
    return options


class BaseConfig:
    """Shared baseline configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY") or "pathmate-dev-secret-change-me"
    SQLALCHEMY_DATABASE_URI = normalize_database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = build_engine_options(SQLALCHEMY_DATABASE_URI)

    # Static & cookie configuration
    SEND_FILE_MAX_AGE_DEFAULT = 86400
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    WTF_CSRF_TIME_LIMIT = 3600
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 2 MB

    # Rate limiting
    RATELIMIT_ENABLED = True

    # Brevo Transactional Email API
    BREVO_API_KEY = (os.environ.get("BREVO_API_KEY") or "").strip()
    BREVO_SENDER_EMAIL = (
        os.environ.get("BREVO_SENDER_EMAIL") or "pathmate.help@gmail.com"
    ).strip()
    BREVO_SENDER_NAME = (os.environ.get("BREVO_SENDER_NAME") or "PATHMATE").strip()

    # Orbit AI External API
    ORBIT_AI_PROVIDER = (os.environ.get("ORBIT_AI_PROVIDER") or "gemini").strip().lower()
    ORBIT_AI_API_KEY = (os.environ.get("ORBIT_AI_API_KEY") or "").strip()
    ORBIT_AI_MODEL = (os.environ.get("ORBIT_AI_MODEL") or "gemini-3.5-flash-lite").strip()
    ORBIT_AI_BASE_URL = (os.environ.get("ORBIT_AI_BASE_URL") or "").strip()

    # Application constants
    SUPPORT_EMAIL = "pathmate.help@gmail.com"
    APP_BASE_URL = (os.environ.get("APP_BASE_URL") or "").strip().rstrip("/")
    OTP_EXPIRY_MINUTES = 10
    OTP_RESEND_COOLDOWN_SECONDS = 60
    OTP_MAX_ATTEMPTS = 5
    PASSWORD_RESET_EXPIRY_MINUTES = 20


class DevelopmentConfig(BaseConfig):
    """Local development configuration."""

    DEBUG = True


class TestingConfig(BaseConfig):
    """Isolated automated testing configuration."""

    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    RATELIMIT_ENABLED = False
    WTF_CSRF_ENABLED = True
    SECRET_KEY = "test-secret-key-isolated"
    BREVO_API_KEY = ""
    ORBIT_AI_API_KEY = ""
    ORBIT_AI_PROVIDER = "gemini"
    ORBIT_AI_MODEL = "gemini-3.5-flash-lite"
    ORBIT_AI_BASE_URL = ""


class ProductionConfig(BaseConfig):
    """Production hardened configuration."""

    DEBUG = False
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True
    PREFERRED_URL_SCHEME = "https"


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
