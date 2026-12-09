"""Tests for profile editing, password change, verified email change, and saved items."""

from __future__ import annotations

import re
from unittest.mock import MagicMock

from app.models.career import Career
from app.models.college import College
from app.models.scholarship import Scholarship
from app.models.user import User
from tests.conftest import create_user, login_user_client


def test_profile_update_and_password_change(app, client):
    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    # Update profile details
    upd = client.post(
        "/profile/update",
        data={
            "csrf_token": csrf,
            "username": "AaravK",
            "education_level": "Diploma / Polytechnic",
            "current_course": "Diploma in CSE",
            "state": "Telangana",
            "city": "Hyderabad",
            "interests": ["Computers", "Technology"],
            "bio": "Aspiring cloud security engineer.",
        },
        follow_redirects=True,
    )
    assert upd.status_code == 200
    assert b"AaravK" in upd.data
    assert b"Diploma in CSE" in upd.data

    # Wrong current password rejected
    bad_pw = client.post(
        "/profile/password",
        data={
            "csrf_token": csrf,
            "current_password": "WrongPassword",
            "new_password": "NewPassword999",
            "confirm_password": "NewPassword999",
        },
        follow_redirects=True,
    )
    assert b"incorrect" in bad_pw.data.lower()

    # Valid password change succeeds
    ok_pw = client.post(
        "/profile/password",
        data={
            "csrf_token": csrf,
            "current_password": "Password123!",
            "new_password": "NewPassword999",
            "confirm_password": "NewPassword999",
        },
        follow_redirects=True,
    )
    assert b"Password updated" in ok_pw.data

    with app.app_context():
        u = User.query.filter_by(email="aarav@example.com").first()
        assert u.check_password("NewPassword999")


def test_verified_email_change_flow(app, client, monkeypatch):
    app.config["BREVO_API_KEY"] = "test-brevo-key"
    captured = []

    def fake_post(url, json=None, headers=None, timeout=10):
        captured.append(json)
        m = MagicMock()
        m.status_code = 201
        return m

    monkeypatch.setattr("app.services.email_service.requests.post", fake_post)

    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    send = client.post(
        "/api/profile/email/send-otp",
        json={"new_email": "new.aarav@example.com"},
        headers={"X-CSRFToken": csrf},
    )
    assert send.status_code == 200
    otp = re.search(r"(\d{6})", captured[0]["textContent"]).group(1)

    verify = client.post(
        "/api/profile/email/verify",
        json={"new_email": "new.aarav@example.com", "otp": otp},
        headers={"X-CSRFToken": csrf},
    )
    assert verify.status_code == 200
    assert verify.get_json()["email"] == "new.aarav@example.com"


def test_save_and_remove_bookmarks(app, client):
    with app.app_context():
        create_user()
        career_id = Career.query.first().id
        college_id = College.query.first().id
        scholarship_id = Scholarship.query.first().id

    csrf = login_user_client(client)

    career_save = client.post(f"/api/careers/{career_id}/save", headers={"X-CSRFToken": csrf}).get_json()
    college_save = client.post(f"/api/colleges/{college_id}/save", headers={"X-CSRFToken": csrf}).get_json()
    sch_save = client.post(f"/api/scholarships/{scholarship_id}/save", headers={"X-CSRFToken": csrf}).get_json()
    assert career_save["saved"] is True and career_save["message"] == "Career saved successfully"
    assert college_save["saved"] is True and college_save["message"] == "College saved successfully"
    assert sch_save["saved"] is True and sch_save["message"] == "Scholarship saved successfully"

    assert client.get("/profile").status_code == 404

    acc = client.get("/account-settings")
    assert acc.status_code == 200
    assert b"Account Details" in acc.data
    assert b"Appearance &amp; Theme Preferences" in acc.data
    assert b"Account Security &amp; Password" in acc.data

    saved_page = client.get("/saved")
    assert saved_page.status_code == 200
    assert b"Saved Information" in saved_page.data
    assert b'data-saved-count="colleges">1</span>' in saved_page.data
    assert b'data-saved-count="scholarships">1</span>' in saved_page.data
    assert b'data-saved-count="careers">1</span>' in saved_page.data

    # Toggle unsave via bookmark endpoints returns unified message
    col_unsave = client.post(f"/api/colleges/{college_id}/save", headers={"X-CSRFToken": csrf}).get_json()
    assert col_unsave["saved"] is False and col_unsave["message"] == "Removed from saved items"
    # Re-save for profile delete check
    assert client.post(f"/api/colleges/{college_id}/save", headers={"X-CSRFToken": csrf}).get_json()["saved"] is True

    assert client.delete(f"/api/profile/saved/career/{career_id}", headers={"X-CSRFToken": csrf}).status_code == 200
    assert client.delete(f"/api/profile/saved/college/{college_id}", headers={"X-CSRFToken": csrf}).status_code == 200
    assert client.delete(f"/api/profile/saved/scholarship/{scholarship_id}", headers={"X-CSRFToken": csrf}).status_code == 200
