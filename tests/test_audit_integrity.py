"""Website-wide icon uniqueness, all-sector rendering, and edge-case integrity tests."""

from __future__ import annotations

import re
from pathlib import Path

from app.icons import INTEREST_OPTION_ICONS, _ICON_PATHS
from app.models.sector import Sector
from app.services.interest_matching import QUESTIONNAIRE_OPTIONS
from tests.conftest import create_user, login_user_client


def test_all_template_and_seed_icons_exist_and_sector_icons_unique(app):
    """Every referenced icon must exist in _ICON_PATHS, and all 15 sectors + options must have unique icons."""
    templates_dir = Path(__file__).resolve().parent.parent / "app" / "templates"
    pattern = re.compile(r"icon\(\s*'([a-z0-9-]+)'")
    for tpl in templates_dir.rglob("*.html"):
        text = tpl.read_text(encoding="utf-8")
        for icon_name in pattern.findall(text):
            assert icon_name in _ICON_PATHS, f"Missing icon '{icon_name}' referenced in {tpl}"

    with app.app_context():
        sectors = Sector.query.all()
        sector_icons = [s.icon for s in sectors]
        assert len(sector_icons) == 15
        assert len(set(sector_icons)) == 15, "Each sector must have a unique SVG icon"
        for ico in sector_icons:
            assert ico in _ICON_PATHS

    interest_icons = [INTEREST_OPTION_ICONS[i] for i in QUESTIONNAIRE_OPTIONS["interests"]]
    assert len(set(interest_icons)) == len(QUESTIONNAIRE_OPTIONS["interests"])
    assert not (set(sector_icons) & set(interest_icons)), "Sector icons and questionnaire option icons must be distinct"


def test_all_10_sector_pages_render_and_edge_inputs_safe(app, client):
    with app.app_context():
        create_user()
        slugs = [s.slug for s in Sector.query.all()]

    csrf = login_user_client(client)

    for slug in slugs:
        resp = client.get(f"/sectors/{slug}")
        assert resp.status_code == 200

    # Safe handling of non-numeric conversation_id on clear
    bad_clear = client.post(
        "/api/orbit-ai/clear",
        json={"conversation_id": "not-an-int"},
        headers={"X-CSRFToken": csrf},
    )
    assert bad_clear.status_code == 400

    # Safe handling of malformed income_range / percentage on scholarship matcher
    bad_sch = client.post(
        "/api/scholarships/match",
        json={"income_range": "invalid", "percentage": "abc"},
        headers={"X-CSRFToken": csrf},
    )
    assert bad_sch.status_code == 200
    assert bad_sch.get_json()["ok"] is True


def test_security_hardening_and_no_ui_warnings(app, client):
    import pytest
    from app import create_app
    from app.extensions import limiter

    # 1. Production environment rejects default insecure SECRET_KEY
    old_secret = app.config.get("SECRET_KEY")
    import os
    prev_env_secret = os.environ.pop("SECRET_KEY", None)
    try:
        from app.config import ProductionConfig
        orig_prod_secret = ProductionConfig.SECRET_KEY
        ProductionConfig.SECRET_KEY = "pathmate-dev-secret-change-me"
        with pytest.raises(RuntimeError, match="SECRET_KEY"):
            create_app("production")
    finally:
        ProductionConfig.SECRET_KEY = orig_prod_secret
        if prev_env_secret is not None:
            os.environ["SECRET_KEY"] = prev_env_secret

    # 2. No warning banners or Sample/Unverified badges rendered in UI pages
    for public_path in ("/", "/login", "/register", "/forgot-password", "/documentation", "/privacy"):
        pub_page = client.get(public_path)
        assert pub_page.status_code == 200
        pub_html = pub_page.data.decode("utf-8")
        assert "disclaimer-box" not in pub_html
        assert "Informational Guidance Notice" not in pub_html
        assert "Sample / Unverified Data" not in pub_html
        assert "badge-warning" not in pub_html
        assert 'href="/faq"' not in pub_html
        assert 'href="/documentation"' in pub_html

    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    for path in (
        "/dashboard",
        "/documentation",
        "/explore",
        "/sectors/computer-science-it",
        "/colleges",
        "/scholarships",
        "/interests",
        "/account-settings",
        "/saved",
        "/orbit-ai",
    ):
        page = client.get(path)
        assert page.status_code == 200
        html = page.data.decode("utf-8")
        assert "disclaimer-box" not in html
        assert "Informational Guidance Notice" not in html
        assert "Sample / Unverified Data" not in html
        assert "badge-warning" not in html
        assert 'href="/faq"' not in html
        assert 'href="/documentation"' in html

    # 3. Non-dict JSON payloads never trigger 500 Internal Server Error
    for endpoint in (
        "/api/interests/evaluate",
        "/api/scholarships/match",
        "/api/orbit-ai/message",
        "/api/profile/email/send-otp",
        "/api/orbit-ai/clear",
    ):
        resp = client.post(endpoint, json=["unexpected", "list"], headers={"X-CSRFToken": csrf})
        assert resp.status_code < 500, f"Endpoint {endpoint} returned 500 on list JSON"

    # 4. Oversized profile strings safely bounded
    upd = client.post(
        "/profile/update",
        data={
            "csrf_token": csrf,
            "username": "AaravBounded",
            "education_level": "X" * 200,
            "current_course": "Y" * 300,
            "state": "Z" * 200,
            "city": "W" * 200,
            "bio": "B" * 800,
        },
        follow_redirects=True,
    )
    assert upd.status_code == 200

    # 5. Open redirect with backslash rejected on login
    client.post("/logout", data={"csrf_token": csrf}, follow_redirects=False)
    from tests.conftest import extract_csrf_token
    login_csrf = extract_csrf_token(client.get("/login").data)
    redir_resp = client.post(
        "/login",
        data={"csrf_token": login_csrf, "email": "aarav@example.com", "password": "Password123!", "next": "/\\evil.com"},
        follow_redirects=False,
    )
    assert redir_resp.status_code == 302
    assert redir_resp.headers["Location"].endswith("/dashboard")

    # 6. Login rate limiting works when enabled
    client.post("/logout", data={"csrf_token": extract_csrf_token(client.get("/dashboard").data)}, follow_redirects=False)
    app.config["RATELIMIT_ENABLED"] = True
    limiter.reset()
    try:
        fresh_csrf = extract_csrf_token(client.get("/login").data)
        for _ in range(10):
            r = client.post(
                "/login",
                data={"csrf_token": fresh_csrf, "email": "aarav@example.com", "password": "WrongPassword1"},
            )
            assert r.status_code == 401
        blocked = client.post(
            "/login",
            data={"csrf_token": fresh_csrf, "email": "aarav@example.com", "password": "WrongPassword1"},
        )
        assert blocked.status_code == 429
    finally:
        app.config["RATELIMIT_ENABLED"] = False
        limiter.reset()
