"""Authentication routes: Login, OTP-verified Registration, Logout."""

from __future__ import annotations

from urllib.parse import urlparse

from email_validator import EmailNotValidError, validate_email
from flask import Blueprint, current_app, flash, g, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from app.extensions import clean_str, db, get_json_dict, limiter
from app.models.user import PasswordResetToken, User, UserProfile, utcnow
from app.services.email_service import (
    create_password_reset_token,
    get_valid_reset_token,
    send_otp_email,
    send_password_reset_email,
    verify_otp_code,
)

auth_bp = Blueprint("auth", __name__)


def _is_safe_next_url(target: str) -> bool:
    if not isinstance(target, str):
        return False
    cleaned = target.strip()
    if not cleaned or "\\" in cleaned or any(ord(ch) < 32 for ch in cleaned):
        return False
    parsed = urlparse(cleaned)
    return (
        not parsed.scheme
        and not parsed.netloc
        and cleaned.startswith("/")
        and not cleaned.startswith("//")
    )


def _normalize_email(raw: object) -> tuple[bool, str]:
    if not isinstance(raw, str):
        return False, "Please enter a valid email address."
    try:
        info = validate_email(raw.strip(), check_deliverability=False)
        return True, info.normalized.lower()
    except EmailNotValidError as exc:
        return False, str(exc)


def validate_password_strength(password: str, confirm_password: str) -> str | None:
    """Enforce consistent password complexity and length bounds across auth flows."""
    if not isinstance(password, str) or len(password) < 8:
        return "Password must be at least 8 characters long."
    if len(password) > 128:
        return "Password must be 128 characters or fewer."
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        return "Password must include at least one letter and one number."
    if password != confirm_password:
        return "Passwords do not match."
    return None


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing verified user."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    next_url = request.args.get("next") or request.form.get("next") or ""

    if request.method == "POST":
        blocked = limiter.check_limit("auth_login", max_requests=10, window_seconds=120)
        if blocked is not None:
            return blocked

        raw_email = clean_str(request.form.get("email"), max_length=255)
        password = request.form.get("password") or ""

        ok_email, canonical_email = _normalize_email(raw_email)
        if not ok_email:
            flash("Please enter a valid email address.", "error")
            return render_template("auth/login.html", email=raw_email, next_url=next_url), 400

        if not password or len(password) > 128:
            flash("Invalid email address or password.", "error")
            return render_template("auth/login.html", email=canonical_email, next_url=next_url), 401 if password else 400

        user = User.query.filter_by(email=canonical_email).first()
        if user is None or not user.check_password(password):
            flash("Invalid email address or password.", "error")
            return render_template("auth/login.html", email=canonical_email, next_url=next_url), 401

        session.clear()
        g.pop("csrf_token", None)
        login_user(user)
        flash(f"Signed in as {user.username}.", "success")
        if _is_safe_next_url(next_url):
            return redirect(next_url.strip())
        return redirect(url_for("dashboard.index"))

    return render_template("auth/login.html", email="", next_url=next_url)


@auth_bp.route("/api/auth/send-otp", methods=["POST"])
@limiter.limit(max_requests=5, window_seconds=120, key_prefix="auth_send_otp")
def send_otp():
    """Send a 6-digit registration OTP via Brevo API."""
    data = get_json_dict()
    raw_email = clean_str(data.get("email"), max_length=255)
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
        blocked = limiter.check_limit("auth_register", max_requests=8, window_seconds=300)
        if blocked is not None:
            return blocked

        username = clean_str(request.form.get("username"), max_length=100)
        raw_email = clean_str(request.form.get("email"), max_length=255)
        otp = clean_str(request.form.get("otp"), max_length=12)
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

        pw_err = validate_password_strength(password, confirm_password)
        if pw_err:
            flash(pw_err, "error")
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
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("An account with this email already exists. Please log in.", "error")
            return render_template("auth/register.html", form_data=form_data), 409

        flash("Account created and email verified. Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html", form_data={})


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
@limiter.limit(max_requests=5, window_seconds=120, key_prefix="auth_forgot_password")
def forgot_password():
    """Handle password reset requests without revealing whether an email exists."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        raw_email = request.form.get("email", "")
        ok_email, canonical_email = _normalize_email(raw_email)
        if not ok_email:
            flash("Please enter a valid email address.", "error")
            return (
                render_template(
                    "auth/forgot_password.html",
                    email=raw_email,
                    submitted=False,
                ),
                400,
            )

        user = User.query.filter_by(email=canonical_email).first()
        if user is not None:
            raw_token, _ = create_password_reset_token(user)
            base_url = (current_app.config.get("APP_BASE_URL") or "").strip().rstrip("/")
            if base_url:
                reset_url = f"{base_url}{url_for('auth.reset_password', token=raw_token)}"
            else:
                reset_url = url_for("auth.reset_password", token=raw_token, _external=True)
            send_password_reset_email(user, reset_url)

        flash(
            "If an account matches that email address, we've sent password reset instructions. Please check your inbox.",
            "info",
        )
        return render_template(
            "auth/forgot_password.html",
            email="",
            submitted=True,
        )

    return render_template("auth/forgot_password.html", email="", submitted=False)


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
@limiter.limit(max_requests=10, window_seconds=300, key_prefix="auth_reset_password")
def reset_password(token: str):
    """Verify a single-use reset token and update the user's password securely."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    record, err_reason = get_valid_reset_token(token)
    if record is None or record.user is None:
        return (
            render_template(
                "auth/reset_password.html",
                token=token,
                token_valid=False,
                error_reason=err_reason or "This password reset link is invalid or expired.",
            ),
            400,
        )

    if request.method == "POST":
        new_pw = request.form.get("password") or ""
        confirm_pw = request.form.get("confirm_password") or ""

        strength_err = validate_password_strength(new_pw, confirm_pw)
        if strength_err:
            flash(strength_err, "error")
            return (
                render_template(
                    "auth/reset_password.html",
                    token=token,
                    token_valid=True,
                    error_reason="",
                ),
                400,
            )

        now = utcnow()
        user = record.user
        record.used_at = now
        PasswordResetToken.query.filter_by(user_id=user.id, used_at=None).update(
            {"used_at": now}
        )
        user.set_password(new_pw)
        user.session_version = (user.session_version or 1) + 1
        user.updated_at = now
        db.session.commit()

        flash("Your password has been reset. Please log in with your new password.", "success")
        return redirect(url_for("auth.login"))

    return render_template(
        "auth/reset_password.html",
        token=token,
        token_valid=True,
        error_reason="",
    )


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    """Log out the current user."""
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.index"))
