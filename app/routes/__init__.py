"""Blueprint registration for PATHMATE."""

from __future__ import annotations

from flask import Flask


def register_blueprints(app: Flask) -> None:
    """Import and register all domain blueprints."""
    from app.routes.auth import auth_bp
    from app.routes.colleges import colleges_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.explore import explore_bp
    from app.routes.faq import faq_bp
    from app.routes.interests import interests_bp
    from app.routes.main import main_bp
    from app.routes.orbit_ai import orbit_ai_bp
    from app.routes.profile import profile_bp
    from app.routes.scholarships import scholarships_bp

    for bp in (
        main_bp,
        auth_bp,
        dashboard_bp,
        profile_bp,
        interests_bp,
        explore_bp,
        colleges_bp,
        scholarships_bp,
        orbit_ai_bp,
        faq_bp,
    ):
        app.register_blueprint(bp)
