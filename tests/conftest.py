"""Pytest fixtures and helpers for PATHMATE tests."""

from __future__ import annotations

import re

import pytest

from app import create_app
from app.extensions import db, limiter
from app.models.user import User, UserProfile
from seed.seed_data import seed_all


@pytest.fixture()
def app():
    """Create an isolated Flask app with in-memory SQLite database."""
    application = create_app("testing")
    limiter.reset()
    with application.app_context():
        db.create_all()
        seed_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Flask test client."""
    return app.test_client()


def extract_csrf_token(html_or_bytes: bytes | str) -> str:
    """Extract CSRF token from <meta name='csrf-token'> or hidden input."""
    text = html_or_bytes.decode("utf-8") if isinstance(html_or_bytes, bytes) else html_or_bytes
    meta_match = re.search(r'<meta name="csrf-token" content="([^"]+)"', text)
    if meta_match:
        return meta_match.group(1)
    input_match = re.search(r'name="csrf_token"\s+value="([^"]+)"', text)
    if input_match:
        return input_match.group(1)
    raise AssertionError("CSRF token not found in response HTML")


def create_user(username: str = "Aarav", email: str = "aarav@example.com", password: str = "Password123!") -> User:
    """Create a verified user directly in the test DB."""
    user = User(username=username, email=email.lower(), is_verified=True)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    db.session.add(UserProfile(user_id=user.id, interests_json=[]))
    db.session.commit()
    return user


def login_user_client(client, email: str = "aarav@example.com", password: str = "Password123!") -> str:
    """Log in via /login and return the session's fresh CSRF token."""
    resp = client.get("/login")
    token = extract_csrf_token(resp.data)
    post_resp = client.post(
        "/login",
        data={"csrf_token": token, "email": email, "password": password},
        follow_redirects=True,
    )
    assert post_resp.status_code == 200
    return extract_csrf_token(post_resp.data)
