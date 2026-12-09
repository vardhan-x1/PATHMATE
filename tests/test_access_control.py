"""Tests for route protection, CSRF enforcement, and cross-user privacy isolation."""

from __future__ import annotations

from app.extensions import db
from app.models.career import Career
from app.models.orbit import OrbitConversation
from app.models.saved_items import SavedCareer
from tests.conftest import create_user, login_user_client


def test_protected_routes_require_login(client):
    protected_pages = [
        "/dashboard",
        "/interests",
        "/explore",
        "/sectors/computer-science-it",
        "/colleges",
        "/scholarships",
        "/orbit-ai",
        "/account-settings",
        "/saved",
    ]
    for path in protected_pages:
        resp = client.get(path, follow_redirects=False)
        assert resp.status_code == 302, f"Expected redirect for {path}"
        assert "/login" in resp.headers["Location"]

    api_resp = client.get("/api/colleges/search")
    assert api_resp.status_code == 401


def test_csrf_protection_enforced(app, client):
    with app.app_context():
        create_user()
    login_user_client(client)

    resp = client.post(
        "/api/interests/evaluate",
        json={"education_level": "Diploma / Polytechnic"},
    )
    assert resp.status_code == 400


def test_cross_user_isolation(app, client):
    with app.app_context():
        user_a = create_user("UserA", "usera@example.com", "Password123!")
        user_b = create_user("UserB", "userb@example.com", "Password123!")
        career = Career.query.first()
        db.session.add(SavedCareer(user_id=user_a.id, career_id=career.id))
        conv = OrbitConversation(user_id=user_a.id, title="User A Secret")
        db.session.add(conv)
        db.session.commit()
        career_id = career.id
        conv_id = conv.id

    csrf_b = login_user_client(client, "userb@example.com", "Password123!")

    # User B cannot delete User A's saved career
    del_resp = client.delete(
        f"/api/profile/saved/career/{career_id}",
        headers={"X-CSRFToken": csrf_b},
    )
    assert del_resp.status_code == 404

    # User B cannot view User A's Orbit conversation
    conv_resp = client.get(f"/api/orbit-ai/conversations/{conv_id}")
    assert conv_resp.status_code == 404
