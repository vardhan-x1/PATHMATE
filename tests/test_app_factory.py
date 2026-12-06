"""Tests for application factory, public pages, and error handling."""

from __future__ import annotations

from app.models.career import Career
from app.models.college import College
from app.models.scholarship import Scholarship
from app.models.sector import Sector


def test_health_and_index_page(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "ok"

    index = client.get("/")
    assert index.status_code == 200
    html = index.data.decode("utf-8")
    assert "Not all paths are written. Some are discovered." in html
    assert "PATHMATE" in html
    assert "pathmate.help@gmail.com" in html
    assert "/login" in html


def test_faq_and_404(client):
    faq = client.get("/faq")
    assert faq.status_code == 200
    html = faq.data.decode("utf-8")
    assert "pathmate.help@gmail.com" in html
    assert "Orbit AI" in html
    assert 'id="faq-search-input"' in html
    for q_num in range(1, 27):
        assert f"Q{q_num}" in html
    for heading in (
        "1. GENERAL",
        "2. AI &amp; ORBIT AI",
        "3. CAREER GUIDANCE",
        "4. COLLEGES &amp; SCHOLARSHIPS",
        "5. ACCOUNT &amp; PRIVACY",
        "6. SUPPORT &amp; PLATFORM",
    ):
        assert heading in html

    privacy = client.get("/privacy")
    assert privacy.status_code == 200
    assert b"Privacy Policy" in privacy.data

    missing = client.get("/this-route-does-not-exist")
    assert missing.status_code == 404


def test_seed_counts_present(app):
    with app.app_context():
        assert Sector.query.count() == 15
        assert Career.query.count() >= 200
        colleges = College.query.all()
        assert len(colleges) >= 150
        assert len({c.name for c in colleges}) == len(colleges)
        assert len({c.slug for c in colleges}) == len(colleges)
        scholarships = Scholarship.query.all()
        assert len(scholarships) >= 70
        assert len({s.name for s in scholarships}) == len(scholarships)
        assert len({s.slug for s in scholarships}) == len(scholarships)


def test_opening_animation_scoped_to_index_and_dashboard(app, client):
    from tests.conftest import create_user, login_user_client

    # Public landing page includes direct body opening overlay + init script
    landing_html = client.get("/").data.decode("utf-8")
    assert 'id="pm-opening-overlay"' in landing_html
    assert "opening-init.js" in landing_html
    assert landing_html.index('id="pm-opening-overlay"') < landing_html.index('<main id="main-content">')

    # Login, register, and FAQ pages do NOT include the opening animation
    for path in ("/login", "/register", "/faq"):
        html = client.get(path).data.decode("utf-8")
        assert 'id="pm-opening-overlay"' not in html
        assert "opening-init.js" not in html

    # Authenticated dashboard includes direct body opening overlay + init script
    with app.app_context():
        create_user("AnimStudent", "anim@example.com", "Password123!")
    login_user_client(client, "anim@example.com", "Password123!")

    dash_html = client.get("/dashboard").data.decode("utf-8")
    assert 'id="pm-opening-overlay"' in dash_html
    assert "opening-init.js" in dash_html
    assert dash_html.index('id="pm-opening-overlay"') < dash_html.index('<main id="main-content">')

    # Other authenticated pages do NOT include the opening animation
    for path in ("/explore", "/colleges", "/scholarships", "/orbit-ai", "/profile"):
        html = client.get(path).data.decode("utf-8")
        assert 'id="pm-opening-overlay"' not in html
        assert "opening-init.js" not in html


def test_new_favicons_linked_and_served(app, client):
    from tests.conftest import create_user, login_user_client

    for asset in ("/static/pathmate-favicon.ico", "/static/pathmate-favicon-512.png"):
        res = client.get(asset)
        assert res.status_code == 200
        assert len(res.data) > 0

    for path in ("/", "/login", "/register"):
        html = client.get(path).data.decode("utf-8")
        assert "/static/pathmate-favicon.ico" in html
        assert "/static/pathmate-favicon-512.png" in html
        assert "favicon.svg" not in html

    with app.app_context():
        create_user("FaviconUser", "favicon@example.com", "Password123!")
    login_user_client(client, "favicon@example.com", "Password123!")

    for path in ("/dashboard", "/orbit-ai"):
        html = client.get(path).data.decode("utf-8")
        assert "/static/pathmate-favicon.ico" in html
        assert "/static/pathmate-favicon-512.png" in html
        assert "favicon.svg" not in html


def test_shared_navbar_structure_across_states(app, client):
    from tests.conftest import create_user, login_user_client

    # Public / logged-out state
    for path in ("/", "/login"):
        html = client.get(path).data.decode("utf-8")
        assert 'class="brand"' in html
        assert 'class="navbar-nav"' not in html
        assert "nav-login-btn" in html
        assert 'id="mobile-nav-drawer"' not in html

    # Logged-in states (dashboard, subpages, profile)
    with app.app_context():
        create_user("NavStudent", "nav@example.com", "Password123!")
    login_user_client(client, "nav@example.com", "Password123!")

    dash = client.get("/dashboard").data.decode("utf-8")
    assert 'aria-label="Dashboard sections"' in dash
    assert 'id="mobile-nav-drawer"' in dash
    assert 'class="avatar-btn' in dash

    for path in ("/explore", "/colleges", "/scholarships", "/orbit-ai", "/profile"):
        html = client.get(path).data.decode("utf-8")
        assert 'class="navbar-nav"' in html
        assert 'id="mobile-nav-drawer"' in html
        assert "Dashboard</a>" in html
        assert "Orbit AI</a>" in html


def test_database_url_normalization_and_engine_options(monkeypatch):
    from app.config import build_engine_options, normalize_database_url

    # Empty DATABASE_URL falls back cleanly to local SQLite
    monkeypatch.delenv("DATABASE_URL", raising=False)
    sqlite_uri = normalize_database_url("")
    assert sqlite_uri.startswith("sqlite:///")
    assert sqlite_uri.endswith("instance/pathmate.db")
    assert build_engine_options(sqlite_uri) == {}

    # Neon postgres:// and postgresql:// URIs normalize to psycopg3 + pooling + SSL
    neon_legacy = normalize_database_url(
        "'postgres://user:secret@ep-demo-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require'"
    )
    assert neon_legacy == (
        "postgresql+psycopg://user:secret@ep-demo-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require"
    )
    opts_with_ssl = build_engine_options(neon_legacy)
    assert opts_with_ssl["pool_pre_ping"] is True
    assert opts_with_ssl["pool_recycle"] == 300
    assert "connect_args" not in opts_with_ssl

    neon_no_ssl = normalize_database_url(
        "postgresql://user:secret@ep-demo.us-east-2.aws.neon.tech/neondb"
    )
    assert neon_no_ssl.startswith("postgresql+psycopg://")
    opts_auto_ssl = build_engine_options(neon_no_ssl)
    assert opts_auto_ssl["pool_pre_ping"] is True
    assert opts_auto_ssl["pool_recycle"] == 300
    assert opts_auto_ssl["connect_args"] == {"sslmode": "require"}


def test_global_custom_select_modal_rendered_on_all_pages(app, client):
    from tests.conftest import create_user, login_user_client

    with app.app_context():
        create_user("SelectStudent", "select@example.com", "Password123!")
    login_user_client(client, "select@example.com", "Password123!")

    pages_with_selects = (
        "/colleges",
        "/scholarships",
        "/interests",
        "/sectors/computer-science-it",
        "/profile",
    )
    for path in pages_with_selects:
        html = client.get(path).data.decode("utf-8")
        assert 'id="custom-select-modal"' in html
        assert "custom-select.js" in html
        assert '<select ' in html
