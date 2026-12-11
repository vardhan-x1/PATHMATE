"""Tests for profile editing, password change, verified email change, and saved items."""

from __future__ import annotations

import re
from datetime import timedelta
from unittest.mock import MagicMock

from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db, limiter
from app.models.career import Career
from app.models.college import College
from app.models.orbit import OrbitConversation, OrbitMessage
from app.models.saved_items import SavedCareer, SavedCollege, SavedScholarship
from app.models.scholarship import Scholarship
from app.models.user import (
    InterestQuestionnaire,
    OTPVerification,
    PasswordResetToken,
    User,
    UserProfile,
    utcnow,
)
from tests.conftest import create_user, extract_csrf_token, login_user_client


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


def _seed_full_user_data(user: User, career_id: int, college_id: int, scholarship_id: int) -> None:
    now = utcnow()
    db.session.add(
        InterestQuestionnaire(
            user_id=user.id,
            responses_json={"interests": ["Computers"]},
            results_json=[{"sector_slug": "computer-science-it", "sector_name": "CS", "score": 90}],
        )
    )
    db.session.add(SavedCareer(user_id=user.id, career_id=career_id))
    db.session.add(SavedCollege(user_id=user.id, college_id=college_id))
    db.session.add(SavedScholarship(user_id=user.id, scholarship_id=scholarship_id))
    conv = OrbitConversation(user_id=user.id, title="Delete Test Thread")
    db.session.add(conv)
    db.session.flush()
    db.session.add(OrbitMessage(conversation_id=conv.id, role="user", content="Hi"))
    db.session.add(OrbitMessage(conversation_id=conv.id, role="assistant", content="Hello!"))
    db.session.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=f"hash-{user.id}",
            expires_at=now + timedelta(minutes=20),
        )
    )
    # Pre-registration OTP (user_id=None, linked by email) + email-change OTP (user_id=user.id)
    db.session.add(
        OTPVerification(
            email=user.email,
            purpose="register",
            user_id=None,
            otp_hash="otp-hash-reg",
            expires_at=now + timedelta(minutes=10),
            resend_available_at=now,
            verified=True,
        )
    )
    db.session.add(
        OTPVerification(
            email=f"alt-{user.email}",
            purpose="email_change",
            user_id=user.id,
            otp_hash="otp-hash-chg",
            expires_at=now + timedelta(minutes=10),
            resend_available_at=now,
            verified=False,
        )
    )


def test_account_settings_renders_danger_zone_and_delete_modal(app, client):
    with app.app_context():
        create_user()
    login_user_client(client)

    resp = client.get("/account-settings")
    assert resp.status_code == 200
    html = resp.data.decode("utf-8")
    assert "Danger Zone" in html
    assert "Permanently delete your account and all associated data. This action cannot be undone." in html
    assert 'id="delete-account-open-btn"' in html
    assert 'id="delete-account-modal"' in html
    assert "Permanently Delete Account?" in html
    assert (
        "Are you sure you want to permanently delete your PATHMATE account? "
        "All your personal information, profile data, saved items, and associated "
        "account data will be permanently deleted. This action cannot be undone."
    ) in html
    assert 'placeholder="Enter your current password"' in html
    assert 'id="delete-account-pw-toggle"' in html
    assert 'id="delete-account-confirm-btn"' in html


def test_delete_account_security_guards_and_wrong_password(app, client):
    # Unauthenticated GET & POST blocked
    assert client.get("/profile/delete").status_code == 405
    anon_csrf = extract_csrf_token(client.get("/login").data)
    anon_form = client.post(
        "/profile/delete",
        data={"csrf_token": anon_csrf, "password": "Password123!"},
        follow_redirects=False,
    )
    assert anon_form.status_code == 302
    assert "/login" in anon_form.headers["Location"]

    anon_json = client.post(
        "/profile/delete",
        json={"password": "Password123!"},
        headers={"X-CSRFToken": anon_csrf, "Accept": "application/json"},
    )
    assert anon_json.status_code == 401

    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    # GET not allowed even when authenticated
    assert client.get("/profile/delete").status_code == 405

    # Missing CSRF rejected
    no_csrf = client.post("/profile/delete", json={"password": "Password123!"})
    assert no_csrf.status_code == 400

    # Empty password rejected (JSON & form)
    empty_json = client.post(
        "/profile/delete",
        json={"password": ""},
        headers={"X-CSRFToken": csrf},
    )
    assert empty_json.status_code == 400
    assert empty_json.get_json()["ok"] is False

    # Incorrect password rejected (JSON & form)
    bad_json = client.post(
        "/profile/delete",
        json={"password": "WrongPassword123!"},
        headers={"X-CSRFToken": csrf},
    )
    assert bad_json.status_code == 401
    assert "incorrect password" in bad_json.get_json()["error"].lower()

    bad_form = client.post(
        "/profile/delete",
        data={"csrf_token": csrf, "password": "WrongPassword123!"},
        follow_redirects=True,
    )
    assert bad_form.status_code == 200
    assert b"Incorrect password" in bad_form.data

    with app.app_context():
        assert User.query.filter_by(email="aarav@example.com").first() is not None


def test_delete_account_cascades_all_data_invalidates_session_and_isolates_others(app, client):
    with app.app_context():
        user_a = create_user("UserA", "usera@example.com", "Password123!")
        user_b = create_user("UserB", "userb@example.com", "Password123!")
        career_id = Career.query.first().id
        college_id = College.query.first().id
        scholarship_id = Scholarship.query.first().id
        _seed_full_user_data(user_a, career_id, college_id, scholarship_id)
        _seed_full_user_data(user_b, career_id, college_id, scholarship_id)
        db.session.commit()
        user_a_id = user_a.id
        user_b_id = user_b.id

    csrf_a = login_user_client(client, "usera@example.com", "Password123!")

    res = client.post(
        "/profile/delete",
        json={"password": "Password123!"},
        headers={"X-CSRFToken": csrf_a},
    )
    assert res.status_code == 200
    payload = res.get_json()
    assert payload["ok"] is True
    assert payload["redirect_url"].endswith("/login")

    # Session cleared & flashed message visible on /login
    login_page = client.get("/login")
    assert login_page.status_code == 200
    assert b"Your PATHMATE account has been permanently deleted." in login_page.data

    # Old session cannot access authenticated pages
    for protected in ("/dashboard", "/account-settings", "/saved"):
        r = client.get(protected, follow_redirects=False)
        assert r.status_code == 302
        assert "/login" in r.headers["Location"]

    # Deleted account cannot log back in
    login_csrf = extract_csrf_token(login_page.data)
    relogin = client.post(
        "/login",
        data={"csrf_token": login_csrf, "email": "usera@example.com", "password": "Password123!"},
    )
    assert relogin.status_code == 401

    # Verify all UserA data removed and UserB data completely untouched
    with app.app_context():
        assert db.session.get(User, user_a_id) is None
        assert UserProfile.query.filter_by(user_id=user_a_id).count() == 0
        assert InterestQuestionnaire.query.filter_by(user_id=user_a_id).count() == 0
        assert SavedCareer.query.filter_by(user_id=user_a_id).count() == 0
        assert SavedCollege.query.filter_by(user_id=user_a_id).count() == 0
        assert SavedScholarship.query.filter_by(user_id=user_a_id).count() == 0
        assert OrbitConversation.query.filter_by(user_id=user_a_id).count() == 0
        assert OTPVerification.query.filter(
            (OTPVerification.user_id == user_a_id) | (OTPVerification.email == "usera@example.com")
        ).count() == 0
        assert PasswordResetToken.query.filter_by(user_id=user_a_id).count() == 0

        # UserB still has all records intact
        assert db.session.get(User, user_b_id) is not None
        assert UserProfile.query.filter_by(user_id=user_b_id).count() == 1
        assert InterestQuestionnaire.query.filter_by(user_id=user_b_id).count() == 1
        assert SavedCareer.query.filter_by(user_id=user_b_id).count() == 1
        assert SavedCollege.query.filter_by(user_id=user_b_id).count() == 1
        assert SavedScholarship.query.filter_by(user_id=user_b_id).count() == 1
        assert OrbitConversation.query.filter_by(user_id=user_b_id).count() == 1
        user_b_conv = OrbitConversation.query.filter_by(user_id=user_b_id).first()
        assert OrbitMessage.query.filter_by(conversation_id=user_b_conv.id).count() == 2
        assert PasswordResetToken.query.filter_by(user_id=user_b_id).count() == 1
        assert OTPVerification.query.filter(
            (OTPVerification.user_id == user_b_id) | (OTPVerification.email == "userb@example.com")
        ).count() == 2

    # Also test standard form POST flow on UserB
    csrf_b = login_user_client(client, "userb@example.com", "Password123!")
    form_del = client.post(
        "/profile/delete",
        data={"csrf_token": csrf_b, "password": "Password123!"},
        follow_redirects=True,
    )
    assert form_del.status_code == 200
    assert b"Your PATHMATE account has been permanently deleted." in form_del.data
    with app.app_context():
        assert db.session.get(User, user_b_id) is None
        assert OrbitMessage.query.count() == 0


def test_delete_account_db_failure_rolls_back_and_rate_limits(app, client, monkeypatch):
    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    def fail_commit():
        raise SQLAlchemyError("sensitive internal db trace")

    monkeypatch.setattr(db.session, "commit", fail_commit)
    err_resp = client.post(
        "/profile/delete",
        json={"password": "Password123!"},
        headers={"X-CSRFToken": csrf},
    )
    assert err_resp.status_code == 500
    err_data = err_resp.get_json()
    assert err_data["ok"] is False
    assert "sensitive internal db trace" not in err_data["error"]
    assert "unable to delete" in err_data["error"].lower()

    monkeypatch.undo()
    with app.app_context():
        assert User.query.filter_by(email="aarav@example.com").first() is not None

    # Rate limit enforcement
    app.config["RATELIMIT_ENABLED"] = True
    limiter.reset()
    try:
        for _ in range(8):
            r = client.post(
                "/profile/delete",
                json={"password": "WrongPassword1"},
                headers={"X-CSRFToken": csrf},
            )
            assert r.status_code == 401
        blocked = client.post(
            "/profile/delete",
            json={"password": "WrongPassword1"},
            headers={"X-CSRFToken": csrf},
        )
        assert blocked.status_code == 429
    finally:
        app.config["RATELIMIT_ENABLED"] = False
        limiter.reset()
