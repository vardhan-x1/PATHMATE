"""Authentication routes: Login, OTP-verified Registration, Logout."""

from __future__ import annotations

from urllib.parse import urlparse

from email_validator import EmailNotValidError, validate_email
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db, limiter
from app.models.user import User, UserProfile
from app.services.email_service import send_otp_email, verify_otp_code

auth_bp = Blueprint("auth", __name__)


def _is_safe_next_url(target: str) -> bool:
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc and target.startswith("/") and not target.startswith("//")


def _normalize_email(raw: str) -> tuple[bool, str]:
    try:
        info = validate_email((raw or "").strip(), check_deliverability=False)
        return True, info.normalized.lower()
    except EmailNotValidError as exc:
        return False, str(exc)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing verified user."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    next_url = request.args.get("next") or request.form.get("next") or ""

    if request.method == "POST":
        raw_email = request.form.get("email", "")
        password = request.form.get("password", "")

        ok_email, canonical_email = _normalize_email(raw_email)
        if not ok_email:
            flash("Please enter a valid email address.", "error")
            return render_template("auth/login.html", email=raw_email, next_url=next_url), 400

        if not password:
            flash("Please enter your password.", "error")
            return render_template("auth/login.html", email=canonical_email, next_url=next_url), 400

        user = User.query.filter_by(email=canonical_email).first()
        if user is None or not user.check_password(password):
            flash("Invalid email address or password.", "error")
            return render_template("auth/login.html", email=canonical_email, next_url=next_url), 401

        login_user(user)
        flash(f"Welcome back, {user.username}!", "success")
        if _is_safe_next_url(next_url):
            return redirect(next_url)
        return redirect(url_for("dashboard.index"))

    return render_template("auth/login.html", email="", next_url=next_url)


@auth_bp.route("/api/auth/send-otp", methods=["POST"])
@limiter.limit(max_requests=5, window_seconds=120, key_prefix="auth_send_otp")
def send_otp():
    """Send a 6-digit registration OTP via Brevo API."""
    data = request.get_json(silent=True) or {}
    raw_email = data.get("email", "")
    ok_email, canonical_or_err = _normalize_email(raw_email)
    if not ok_email:
        return jsonify({"ok": False, "error": "Please enter a valid email address."}), 400

    if User.query.filter_by(email=canonical_or_err).first():
        return (
            jsonify(
                {
                    "ok": False,
                    "error": "An account with this email already exists. Please log in instead.",
                }
            ),
            409,
        )

    ok, message, status = send_otp_email(canonical_or_err, purpose="register")
    return jsonify({"ok": ok, "message": message if ok else None, "error": None if ok else message}), status


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new user after OTP verification."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        raw_email = request.form.get("email", "")
        otp = (request.form.get("otp") or "").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        form_data = {"username": username, "email": raw_email}

        if len(username) < 2 or len(username) > 64:
            flash("Username must be between 2 and 64 characters.", "error")
            return render_template("auth/register.html", form_data=form_data), 400

        ok_email, canonical_email = _normalize_email(raw_email)
        if not ok_email:
            flash("Please enter a valid email address.", "error")
            return render_template("auth/register.html", form_data=form_data), 400

        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "error")
            return render_template("auth/register.html", form_data=form_data), 400

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("auth/register.html", form_data=form_data), 400

        if User.query.filter_by(email=canonical_email).first():
            flash("An account with this email already exists. Please log in.", "error")
            return render_template("auth/register.html", form_data=form_data), 409

        otp_ok, otp_msg = verify_otp_code(canonical_email, otp, purpose="register")
        if not otp_ok:
            flash(otp_msg, "error")
            return render_template("auth/register.html", form_data=form_data), 400

        user = User(username=username, email=canonical_email, is_verified=True)
        user.set_password(password)
        user.profile = UserProfile(interests_json=[])
        db.session.add(user)
        db.session.commit()

        flash("Account created and email verified! Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html", form_data={})


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    """Log out the current user."""
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.index"))
