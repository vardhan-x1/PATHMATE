"""Tests for Authentication, Brevo OTP flow, cooldown, expiry, attempt limits, and login."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import MagicMock

from app.extensions import db
from app.models.user import OTPVerification, User, UserProfile, utcnow
from tests.conftest import create_user, extract_csrf_token, login_user_client


def test_send_otp_fails_when_brevo_unconfigured(app, client):
    app.config["BREVO_API_KEY"] = ""
    reg_page = client.get("/register")
    csrf = extract_csrf_token(reg_page.data)

    resp = client.post(
        "/api/auth/send-otp",
        json={"email": "student@gmail.com"},
        headers={"X-CSRFToken": csrf},
    )
    assert resp.status_code == 503
    data = resp.get_json()
    assert data["ok"] is False
    assert "not configured" in data["error"].lower()


def test_registration_otp_lifecycle_and_login(app, client, monkeypatch):
    app.config["BREVO_API_KEY"] = "test-brevo-key"
    captured_payloads = []

    def fake_post(url, json=None, headers=None, timeout=10):
        captured_payloads.append(json)
        mock_resp = MagicMock()
        mock_resp.status_code = 201
        return mock_resp

    monkeypatch.setattr("app.services.email_service.requests.post", fake_post)

    reg_page = client.get("/register")
    csrf = extract_csrf_token(reg_page.data)

    # 1. Send OTP
    otp_resp = client.post(
        "/api/auth/send-otp",
        json={"email": "Riya@Example.com"},
        headers={"X-CSRFToken": csrf},
    )
    assert otp_resp.status_code == 200
    assert len(captured_payloads) == 1

    # Extract 6-digit OTP from mocked Brevo email textContent
    import re
    otp_match = re.search(r"(\d{6})", captured_payloads[0]["textContent"])
    assert otp_match
    otp_code = otp_match.group(1)

    # Verify OTP stored as hash (not plaintext)
    with app.app_context():
        rec = OTPVerification.query.filter_by(email="riya@example.com").first()
        assert rec is not None
        assert rec.otp_hash != otp_code

    # 2. Immediate resend blocked by 60s cooldown
    cooldown_resp = client.post(
        "/api/auth/send-otp",
        json={"email": "riya@example.com"},
        headers={"X-CSRFToken": csrf},
    )
    assert cooldown_resp.status_code == 429

    # 3. Wrong OTP increments attempts and fails
    bad_reg = client.post(
        "/register",
        data={
            "csrf_token": csrf,
            "username": "Riya",
            "email": "riya@example.com",
            "otp": "000000" if otp_code != "000000" else "999999",
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
        },
    )
    assert bad_reg.status_code == 400
    with app.app_context():
        rec = OTPVerification.query.filter_by(email="riya@example.com").first()
        assert rec.attempts == 1

    # 4. Correct OTP completes registration
    ok_reg = client.post(
        "/register",
        data={
            "csrf_token": csrf,
            "username": "Riya",
            "email": "riya@example.com",
            "otp": otp_code,
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
        },
        follow_redirects=False,
    )
    assert ok_reg.status_code == 302
    assert "/login" in ok_reg.headers["Location"]

    with app.app_context():
        user = User.query.filter_by(email="riya@example.com").first()
        assert user is not None
        assert user.username == "Riya"
        assert user.profile is not None

    # 5. Wrong password fails login
    login_page = client.get("/login")
    login_csrf = extract_csrf_token(login_page.data)
    bad_login = client.post(
        "/login",
        data={"csrf_token": login_csrf, "email": "riya@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # 6. Correct password logs in and redirects to /dashboard
    ok_login = client.post(
        "/login",
        data={"csrf_token": login_csrf, "email": "riya@example.com", "password": "StrongPassword123"},
        follow_redirects=False,
    )
    assert ok_login.status_code == 302
    assert "/dashboard" in ok_login.headers["Location"]


def test_expired_otp_rejected(app, client):
    with app.app_context():
        from werkzeug.security import generate_password_hash
        rec = OTPVerification(
            email="expired@example.com",
            purpose="register",
            otp_hash=generate_password_hash("123456"),
            expires_at=utcnow() - timedelta(minutes=2),
            resend_available_at=utcnow() - timedelta(minutes=11),
        )
        db.session.add(rec)
        db.session.commit()

    csrf = extract_csrf_token(client.get("/register").data)
    resp = client.post(
        "/register",
        data={
            "csrf_token": csrf,
            "username": "Tester",
            "email": "expired@example.com",
            "otp": "123456",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )
    assert resp.status_code == 400
    assert b"expired" in resp.data.lower()


def test_logout_flow(app, client):
    with app.app_context():
        create_user()
    csrf = extract_csrf_token(client.get("/login").data)
    client.post(
        "/login",
        data={"csrf_token": csrf, "email": "aarav@example.com", "password": "Password123!"},
        follow_redirects=True,
    )
    dash = client.get("/dashboard")
    assert dash.status_code == 200
    dash_csrf = extract_csrf_token(dash.data)
    out = client.post("/logout", data={"csrf_token": dash_csrf}, follow_redirects=False)
    assert out.status_code == 302
    assert client.get("/dashboard", follow_redirects=False).status_code == 302


def test_registration_creates_single_profile_and_delete_cascades(app, client):
    """Regression test: registration creates exactly one profile, and user deletion leaves no orphans."""
    from werkzeug.security import generate_password_hash

    with app.app_context():
        db.session.add(
            OTPVerification(
                email="first@example.com",
                purpose="register",
                otp_hash=generate_password_hash("111111"),
                expires_at=utcnow() + timedelta(minutes=10),
                resend_available_at=utcnow(),
            )
        )
        db.session.commit()

    csrf = extract_csrf_token(client.get("/register").data)
    first_resp = client.post(
        "/register",
        data={
            "csrf_token": csrf,
            "username": "FirstUser",
            "email": "first@example.com",
            "otp": "111111",
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
        },
        follow_redirects=False,
    )
    assert first_resp.status_code == 302

    with app.app_context():
        first_user = User.query.filter_by(email="first@example.com").one()
        assert UserProfile.query.filter_by(user_id=first_user.id).count() == 1
        assert UserProfile.query.count() == 1

        # Delete user and confirm cascade leaves zero orphaned profiles
        db.session.delete(first_user)
        db.session.commit()
        assert User.query.count() == 0
        assert UserProfile.query.count() == 0

        # Prepare second registration (will reuse user_id=1 in SQLite)
        db.session.add(
            OTPVerification(
                email="second@example.com",
                purpose="register",
                otp_hash=generate_password_hash("222222"),
                expires_at=utcnow() + timedelta(minutes=10),
                resend_available_at=utcnow(),
            )
        )
        db.session.commit()

    second_resp = client.post(
        "/register",
        data={
            "csrf_token": csrf,
            "username": "SecondUser",
            "email": "second@example.com",
            "otp": "222222",
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
        },
        follow_redirects=False,
    )
    assert second_resp.status_code == 302

    with app.app_context():
        second_user = User.query.filter_by(email="second@example.com").one()
        assert UserProfile.query.filter_by(user_id=second_user.id).count() == 1
        assert UserProfile.query.count() == 1


def test_index_redirect_for_authenticated_vs_anonymous_users(app, client):
    with app.app_context():
        create_user("RedirectStudent", "redirect@example.com", "Password123!")

    # Anonymous visitors to / see the public landing page
    anon_index = client.get("/", follow_redirects=False)
    assert anon_index.status_code == 200
    assert b"Not all paths are written. Some are discovered." in anon_index.data

    # Anonymous visitors to /dashboard redirect to /login
    anon_dash = client.get("/dashboard", follow_redirects=False)
    assert anon_dash.status_code == 302
    assert "/login" in anon_dash.headers["Location"]

    # Sign in -> lands on /dashboard
    csrf = login_user_client(client, "redirect@example.com", "Password123!")

    # Authenticated users opening / must redirect cleanly to /dashboard (no landing page)
    authed_index = client.get("/", follow_redirects=False)
    assert authed_index.status_code == 302
    assert authed_index.headers["Location"].endswith("/dashboard")

    # Following redirect reaches /dashboard with primary Explore More button and no 'Entry est'
    authed_dash = client.get("/", follow_redirects=True)
    assert authed_dash.status_code == 200
    dash_html = authed_dash.data.decode("utf-8")
    assert 'href="/explore" class="btn btn-primary btn-lg"' in dash_html
    assert "Entry est:" not in dash_html
    assert "Not all paths are written. Some are discovered." in dash_html

    # Logout redirects cleanly to / and shows public landing page without loops
    logout_resp = client.post(
        "/logout", data={"csrf_token": csrf}, follow_redirects=False
    )
    assert logout_resp.status_code == 302
    assert logout_resp.headers["Location"].endswith("/")

    post_logout = client.get("/", follow_redirects=False)
    assert post_logout.status_code == 200
    assert b"/login" in post_logout.data


def test_brevo_error_responses_logged_without_leaking_secrets(app, client, monkeypatch, caplog):
    secret_key = "xkeysib-SUPER-SECRET-BREVO-KEY-DO-NOT-LOG"
    app.config["BREVO_API_KEY"] = secret_key
    csrf = extract_csrf_token(client.get("/register").data)

    cases = [
        (
            401,
            {
                "code": "unauthorized",
                "message": "We have detected you are using an unrecognised IP address 1.2.3.4.",
            },
            502,
            "authorised ips",
        ),
        (
            401,
            {"code": "unauthorized", "message": "Invalid API key"},
            502,
            "authorization failed",
        ),
        (
            403,
            {"code": "permission_denied", "message": "Account activation required"},
            502,
            "denied access",
        ),
        (
            429,
            {"code": "too_many_requests", "message": "Rate limit exceeded"},
            429,
            "rate limit",
        ),
        (
            400,
            {"code": "invalid_parameter", "message": "Sender not verified"},
            502,
            "sender configuration",
        ),
    ]

    for idx, (status_code, body, expected_http, expected_hint) in enumerate(cases):
        def fake_post(url, json=None, headers=None, timeout=10, _st=status_code, _b=body):
            mock_resp = MagicMock()
            mock_resp.status_code = _st
            mock_resp.json.return_value = _b
            mock_resp.text = str(_b)
            return mock_resp

        monkeypatch.setattr("app.services.email_service.requests.post", fake_post)
        caplog.clear()
        with caplog.at_level("ERROR"):
            resp = client.post(
                "/api/auth/send-otp",
                json={"email": f"brevo_case_{idx}@example.com"},
                headers={"X-CSRFToken": csrf},
            )
        assert resp.status_code == expected_http
        data = resp.get_json()
        assert data["ok"] is False
        assert expected_hint in data["error"].lower()
        assert secret_key not in caplog.text
        assert secret_key not in data["error"]
        assert body["message"] in caplog.text


def test_forgot_and_reset_password_lifecycle(app, client, monkeypatch, caplog):
    import re
    from flask import g
    from app.models.user import PasswordResetToken

    with app.app_context():
        u = create_user("ResetStudent", "reset@example.com", "OldPass123!")
        uid = u.id

    app.config["BREVO_API_KEY"] = "test-reset-brevo-key"
    sent_payloads = []

    def fake_post(url, json=None, headers=None, timeout=10):
        sent_payloads.append(json)
        m = MagicMock()
        m.status_code = 201
        return m

    monkeypatch.setattr("app.services.email_service.requests.post", fake_post)

    # Login page shows Forgot password? link and active session works before reset
    login_html = client.get("/login").data.decode("utf-8")
    assert "/forgot-password" in login_html
    login_user_client(client, "reset@example.com", "OldPass123!")
    assert client.get("/dashboard").status_code == 200

    # Use an unauthenticated second client (clear shared pytest AppContext.g cache)
    g.pop("_login_user", None)
    g.pop("csrf_token", None)
    reset_client = app.test_client()
    forgot_page = reset_client.get("/forgot-password")
    assert forgot_page.status_code == 200
    csrf = extract_csrf_token(forgot_page.data)

    # Anti-enumeration: unknown email returns generic 200 without sending email or creating token
    unknown_resp = reset_client.post(
        "/forgot-password",
        data={"csrf_token": csrf, "email": "nobody@example.com"},
    )
    assert unknown_resp.status_code == 200
    assert b"if an account matches that email" in unknown_resp.data.lower()
    assert len(sent_payloads) == 0

    # Valid email dispatches hashed token link via Brevo
    with caplog.at_level("INFO"):
        known_resp = reset_client.post(
            "/forgot-password",
            data={"csrf_token": csrf, "email": "reset@example.com"},
        )
    assert known_resp.status_code == 200
    assert b"if an account matches that email" in known_resp.data.lower()
    assert len(sent_payloads) == 1

    reset_match = re.search(r"/reset-password/([A-Za-z0-9_-]+)", sent_payloads[0]["textContent"])
    assert reset_match
    raw_token = reset_match.group(1)
    assert raw_token not in caplog.text

    with app.app_context():
        tok_row = PasswordResetToken.query.filter_by(user_id=uid, used_at=None).first()
        assert tok_row is not None
        assert tok_row.token_hash != raw_token

    # Reset page GET renders valid form
    rp_get = reset_client.get(f"/reset-password/{raw_token}")
    assert rp_get.status_code == 200
    rp_csrf = extract_csrf_token(rp_get.data)

    # Weak password (no digit) rejected
    weak_post = reset_client.post(
        f"/reset-password/{raw_token}",
        data={
            "csrf_token": rp_csrf,
            "password": "OnlyLettersPassword",
            "confirm_password": "OnlyLettersPassword",
        },
    )
    assert weak_post.status_code == 400
    assert b"letter and one number" in weak_post.data

    # Valid password reset succeeds, consumes token, and invalidates existing sessions
    ok_post = reset_client.post(
        f"/reset-password/{raw_token}",
        data={
            "csrf_token": rp_csrf,
            "password": "NewStrongPass2026",
            "confirm_password": "NewStrongPass2026",
        },
        follow_redirects=False,
    )
    assert ok_post.status_code == 302
    assert "/login" in ok_post.headers["Location"]

    # Prior authenticated session on first client is now invalidated
    g.pop("_login_user", None)
    g.pop("csrf_token", None)
    stale_dash = client.get("/dashboard", follow_redirects=False)
    assert stale_dash.status_code == 302
    assert "/login" in stale_dash.headers["Location"]

    # Token reuse blocked
    g.pop("_login_user", None)
    g.pop("csrf_token", None)
    reuse = reset_client.get(f"/reset-password/{raw_token}")
    assert reuse.status_code == 400
    assert b"already been used" in reuse.data.lower()

    # Old password fails, new password succeeds
    login_csrf = extract_csrf_token(reset_client.get("/login").data)
    old_login = reset_client.post(
        "/login",
        data={"csrf_token": login_csrf, "email": "reset@example.com", "password": "OldPass123!"},
    )
    assert old_login.status_code == 401
    new_login = reset_client.post(
        "/login",
        data={"csrf_token": login_csrf, "email": "reset@example.com", "password": "NewStrongPass2026"},
        follow_redirects=False,
    )
    assert new_login.status_code == 302
    assert "/dashboard" in new_login.headers["Location"]

    # Expired token rejected cleanly
    with app.app_context():
        u_obj = db.session.get(User, uid)
        from app.services.email_service import create_password_reset_token

        exp_raw, exp_rec = create_password_reset_token(u_obj)
        exp_rec.expires_at = utcnow() - timedelta(minutes=5)
        db.session.commit()

    g.pop("_login_user", None)
    g.pop("csrf_token", None)
    exp_client = app.test_client()
    exp_get = exp_client.get(f"/reset-password/{exp_raw}")
    assert exp_get.status_code == 400
    assert b"expired" in exp_get.data.lower()
