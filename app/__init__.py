"""Flask application factory for PATHMATE."""

from __future__ import annotations

import gzip
import os
from datetime import datetime, timezone

from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_login import current_user
from flask_wtf.csrf import CSRFError
from werkzeug.middleware.proxy_fix import ProxyFix

from app.config import CONFIG_MAP, build_engine_options, normalize_database_url
from app.extensions import csrf, db, login_manager, migrate
from app.icons import INTEREST_OPTION_ICONS, render_icon


def format_inr(amount: int | float | None) -> str:
    """Format an integer amount in Indian Rupee numbering (e.g. 1,25,000)."""
    if amount is None:
        return "Varies"
    value = int(round(amount))
    if value == 0:
        return "₹0"
    sign = "-" if value < 0 else ""
    s = str(abs(value))
    if len(s) <= 3:
        return f"{sign}₹{s}"
    last_three = s[-3:]
    rest = s[:-3]
    groups = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    formatted = ",".join(reversed(groups)) + "," + last_three
    return f"{sign}₹{formatted}"


def format_inr_lpa(amount: int | float | None) -> str:
    """Format annual salary in LPA (Lakhs Per Annum) for readability."""
    if amount is None:
        return "N/A"
    lakhs = float(amount) / 100_000.0
    if lakhs >= 10:
        return f"₹{lakhs:.1f} LPA".replace(".0 ", " ")
    return f"₹{lakhs:.1f} LPA"


def _wants_json_response() -> bool:
    return (
        request.is_json
        or request.path.startswith("/api/")
        or "application/json" in request.headers.get("Accept", "")
    )


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the PATHMATE Flask application."""
    resolved_env = (
        config_name or os.environ.get("FLASK_ENV") or "development"
    ).strip().lower()
    config_cls = CONFIG_MAP.get(resolved_env, CONFIG_MAP["development"])

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_cls)
    if resolved_env == "production" and not app.config.get("TESTING"):
        secret = (app.config.get("SECRET_KEY") or "").strip()
        if not secret or secret == "pathmate-dev-secret-change-me":
            raise RuntimeError(
                "SECRET_KEY environment variable must be set to a strong unique value in production."
            )
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    if not app.config.get("TESTING"):
        resolved_uri = normalize_database_url()
        app.config["SQLALCHEMY_DATABASE_URI"] = resolved_uri
        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = build_engine_options(resolved_uri)
        app.config["BREVO_API_KEY"] = (
            os.environ.get("BREVO_API_KEY") or app.config.get("BREVO_API_KEY") or ""
        ).strip()
        app.config["BREVO_SENDER_EMAIL"] = (
            os.environ.get("BREVO_SENDER_EMAIL")
            or app.config.get("BREVO_SENDER_EMAIL")
            or "pathmate.help@gmail.com"
        ).strip()
        app.config["BREVO_SENDER_NAME"] = (
            os.environ.get("BREVO_SENDER_NAME")
            or app.config.get("BREVO_SENDER_NAME")
            or "PATHMATE"
        ).strip()
        app.config["ORBIT_AI_PROVIDER"] = (
            os.environ.get("ORBIT_AI_PROVIDER")
            or app.config.get("ORBIT_AI_PROVIDER")
            or "gemini"
        ).strip().lower()
        app.config["ORBIT_AI_API_KEY"] = (
            os.environ.get("ORBIT_AI_API_KEY")
            or app.config.get("ORBIT_AI_API_KEY")
            or ""
        ).strip()
        app.config["ORBIT_AI_MODEL"] = (
            os.environ.get("ORBIT_AI_MODEL")
            or app.config.get("ORBIT_AI_MODEL")
            or "gemini-3.5-flash-lite"
        ).strip()
        app.config["ORBIT_AI_BASE_URL"] = (
            os.environ.get("ORBIT_AI_BASE_URL")
            or app.config.get("ORBIT_AI_BASE_URL")
            or ""
        ).strip()

    # Ensure instance directory exists for SQLite file storage
    os.makedirs(app.instance_path, exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    from app import models  # noqa: F401 - register models with SQLAlchemy metadata

    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str):
        from sqlalchemy.orm import load_only
        from app.models.user import User

        user_cols = load_only(
            User.id,
            User.username,
            User.email,
            User.is_verified,
            User.session_version,
        )
        raw = str(user_id or "")
        if ":" in raw:
            uid_part, ver_part = raw.split(":", 1)
            try:
                user = User.query.options(user_cols).filter_by(id=int(uid_part)).first()
                expected_ver = int(ver_part)
            except (TypeError, ValueError):
                return None
            if user is None or (user.session_version or 1) != expected_ver:
                return None
            return user

        try:
            return User.query.options(user_cols).filter_by(id=int(raw)).first()
        except (TypeError, ValueError):
            return None

    @login_manager.unauthorized_handler
    def unauthorized():
        if _wants_json_response():
            return jsonify({"ok": False, "error": "Authentication required."}), 401
        return redirect(url_for("auth.login", next=request.path))

    # Register blueprints
    from app.routes import register_blueprints

    register_blueprints(app)

    # Jinja globals & filters
    from app.services.orbit_ai import render_markdown_safe

    app.jinja_env.trim_blocks = True
    app.jinja_env.lstrip_blocks = True
    app.jinja_env.filters["inr"] = format_inr
    app.jinja_env.filters["lpa"] = format_inr_lpa
    app.jinja_env.filters["markdown"] = render_markdown_safe
    app.jinja_env.globals["icon"] = render_icon
    app.jinja_env.globals["interest_option_icons"] = INTEREST_OPTION_ICONS

    @app.context_processor
    def inject_globals():
        return {
            "support_email": app.config.get("SUPPORT_EMAIL", "pathmate.help@gmail.com"),
            "current_year": max(2026, datetime.now(timezone.utc).year),
        }

    # Security, safe caching & gzip compression headers
    @app.after_request
    def apply_response_optimizations(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "img-src 'self' data:; "
            "font-src 'self' data: https://fonts.gstatic.com; "
            "connect-src 'self'; "
            "base-uri 'self'; "
            "form-action 'self'; "
            "object-src 'none'; "
            "frame-ancestors 'self';",
        )
        if resolved_env == "production":
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )

        # Caching policy: versioned static assets cached long-term; private/auth pages never cached cross-user
        if request.path.startswith("/static/"):
            if "v" in request.args:
                response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            elif resolved_env == "production":
                response.headers["Cache-Control"] = "public, max-age=86400"
        elif current_user.is_authenticated or request.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "private, no-cache, no-store")
            response.headers.add("Vary", "Cookie")

        # Gzip compress eligible responses when requested by client (excludes SSE streams & small payloads)
        accept_enc = request.headers.get("Accept-Encoding", "").lower()
        content_type = (response.content_type or "").lower()
        is_compressible = (
            response.status_code == 200
            and not response.direct_passthrough
            and "gzip" in accept_enc
            and "Content-Encoding" not in response.headers
            and "text/event-stream" not in content_type
            and (
                content_type.startswith("text/")
                or "application/json" in content_type
                or "javascript" in content_type
                or "image/svg+xml" in content_type
            )
        )
        if is_compressible:
            raw_body = response.get_data()
            if len(raw_body) > 1024:
                compressed = gzip.compress(raw_body, compresslevel=5)
                if len(compressed) < len(raw_body):
                    response.set_data(compressed)
                    response.headers["Content-Encoding"] = "gzip"
                    response.headers["Content-Length"] = str(len(compressed))
                    response.headers.add("Vary", "Accept-Encoding")
        return response

    # Error handlers
    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        if _wants_json_response():
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "Security token expired or invalid. Please refresh and try again.",
                    }
                ),
                400,
            )
        return (
            render_template(
                "errors/400.html",
                message="Your session security token expired or is invalid. Please reload the page and try again.",
            ),
            400,
        )

    @app.errorhandler(400)
    def handle_400(error):
        if _wants_json_response():
            return jsonify({"ok": False, "error": "Bad request."}), 400
        return render_template("errors/400.html"), 400

    @app.errorhandler(403)
    def handle_403(error):
        if _wants_json_response():
            return jsonify({"ok": False, "error": "Access forbidden."}), 403
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def handle_404(error):
        if _wants_json_response():
            return jsonify({"ok": False, "error": "Resource not found."}), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(429)
    def handle_429(error):
        if _wants_json_response():
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "Too many requests. Please slow down and try again shortly.",
                    }
                ),
                429,
            )
        return render_template("errors/429.html", retry_after=60), 429

    @app.errorhandler(500)
    def handle_500(error):
        db.session.rollback()
        if _wants_json_response():
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "An internal server error occurred. Please try again later.",
                    }
                ),
                500,
            )
        return render_template("errors/500.html"), 500

    # CLI commands
    @app.cli.command("seed")
    def seed_command():
        """Seed career sectors, careers, colleges, and scholarships idempotently."""
        from seed.seed_data import seed_all

        summary = seed_all()
        print("PATHMATE seed completed:", summary)

    return app
