"""Transactional OTP email delivery & verification service using Brevo API."""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

import requests
from flask import current_app
from markupsafe import escape
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.user import OTPVerification, PasswordResetToken, ensure_utc, utcnow

BREVO_ENDPOINT = "https://api.brevo.com/v3/smtp/email"


def _extract_brevo_error(resp: requests.Response) -> tuple[str, str]:
    """Safely extract Brevo error code and sanitized message without exposing secrets."""
    try:
        data = resp.json()
        if isinstance(data, dict):
            code = str(data.get("code") or "").strip()
            message = str(data.get("message") or "").strip()
            return code[:64], message[:240]
    except ValueError:
        pass
    return "", (resp.text or "").strip()[:240]


def generate_otp_code() -> str:
    """Generate a cryptographically secure 6-digit numeric OTP."""
    return f"{secrets.randbelow(1_000_000):06d}"


def send_otp_email(
    email: str,
    purpose: str = "register",
    user_id: int | None = None,
) -> tuple[bool, str, int]:
    """Create a hashed OTP record and deliver it via Brevo transactional email API.

    Returns (success, message, http_status).
    Never claims success if Brevo is unconfigured or fails.
    """
    canonical_email = (email or "").strip().lower()
    if not canonical_email or "@" not in canonical_email:
        return False, "Please provide a valid email address.", 400

    now = utcnow()
    cooldown_sec = int(current_app.config.get("OTP_RESEND_COOLDOWN_SECONDS", 60))
    expiry_mins = int(current_app.config.get("OTP_EXPIRY_MINUTES", 10))

    latest = (
        OTPVerification.query.filter_by(
            email=canonical_email, purpose=purpose, verified=False
        )
        .order_by(OTPVerification.created_at.desc(), OTPVerification.id.desc())
        .first()
    )
    if latest is not None:
        resend_at = ensure_utc(latest.resend_available_at)
        if resend_at and resend_at > now:
            remaining = max(1, int((resend_at - now).total_seconds()))
            return (
                False,
                f"Please wait {remaining} seconds before requesting another OTP.",
                429,
            )

    api_key = (current_app.config.get("BREVO_API_KEY") or "").strip()
    sender_email = (
        current_app.config.get("BREVO_SENDER_EMAIL") or "pathmate.help@gmail.com"
    ).strip()
    sender_name = (current_app.config.get("BREVO_SENDER_NAME") or "PATHMATE").strip()

    if not api_key:
        return (
            False,
            "Email service is not configured on the server (missing BREVO_API_KEY). Please configure Brevo environment variables.",
            503,
        )

    otp_code = generate_otp_code()
    action_label = (
        "complete your PATHMATE registration"
        if purpose == "register"
        else "verify your new PATHMATE email address"
    )

   
    payload = {
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": canonical_email}],
        "subject": "Your PATHMATE Email Verification Code",
        "htmlContent": (
            "<!DOCTYPE html>"
            "<html lang='en'>"
            "<head>"
            "<meta charset='UTF-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1.0'>"
            "</head>"
            "<body style='margin:0;padding:0;background-color:#f1f5f4;"
            "font-family:Arial,Helvetica,sans-serif;'>"

            "<div style='display:none;font-size:1px;color:#f1f5f4;"
            "line-height:1px;max-height:0;max-width:0;opacity:0;overflow:hidden;'>"
            "Your PATHMATE verification code is ready."
            "</div>"

            "<table role='presentation' width='100%' cellspacing='0' cellpadding='0' "
            "style='background-color:#f1f5f4;padding:35px 12px;'>"
            "<tr><td align='center'>"

            "<table role='presentation' width='100%' cellspacing='0' cellpadding='0' "
            "style='max-width:520px;background:#ffffff;border-radius:18px;"
            "overflow:hidden;border:1px solid #e2e8e5;'>"

            "<tr><td style='background:#0a1714;padding:28px 32px;'>"
            "<div style='font-size:25px;font-weight:800;letter-spacing:-1px;color:#ffffff;'>"
            "PATHMATE<span style='color:#a3c9b5;'>.</span>"
            "</div>"
            "<div style='font-size:11px;letter-spacing:2px;color:#a3c9b5;"
            "margin-top:7px;text-transform:uppercase;'>"
            "Your journey. Your future."
            "</div>"
            "</td></tr>"

            "<tr><td style='padding:36px 32px 24px;'>"
            "<div style='font-size:12px;font-weight:700;letter-spacing:1.5px;"
            "text-transform:uppercase;color:#729582;margin-bottom:12px;'>"
            "Email verification"
            "</div>"

            "<h1 style='margin:0 0 16px;font-size:27px;line-height:1.3;"
            "color:#15251e;font-weight:700;'>"
            "You're one step closer."
            "</h1>"

            "<p style='margin:0 0 24px;font-size:15px;line-height:1.8;color:#52635a;'>"
            f"Use the verification code below to {action_label}. "
            "We're glad you're here."
            "</p>"

            "<div style='background:#f3f7f4;border:1px solid #dce9df;"
            "border-radius:14px;padding:24px 16px;text-align:center;'>"
            "<div style='font-size:11px;font-weight:700;letter-spacing:2px;"
            "text-transform:uppercase;color:#718578;margin-bottom:12px;'>"
            "Your one-time passcode"
            "</div>"

            f"<div style='font-size:34px;font-weight:800;letter-spacing:8px;"
            "color:#183b2b;line-height:1.5;word-break:break-all;'>"
            f"{otp_code}</div>"
            "</div>"

            "<p style='margin:24px 0 8px;font-size:14px;line-height:1.7;color:#52635a;'>"
            f"This code expires in <strong style='color:#183b2b;'>{expiry_mins} minutes</strong>."
            "</p>"

            "<p style='margin:0;font-size:13px;line-height:1.7;color:#7b8980;'>"
            "For your security, never share this code with anyone. "
            "PATHMATE will never ask you to disclose your OTP."
            "</p>"
            "</td></tr>"

            "<tr><td style='padding:0 32px;'>"
            "<div style='border-top:1px solid #e8eeea;'></div>"
            "</td></tr>"

            "<tr><td style='padding:22px 32px 28px;text-align:center;'>"
            "<p style='margin:0 0 8px;font-size:12px;color:#849188;'>"
            "Didn't request this code? You can safely ignore this email."
            "</p>"
            "<p style='margin:0;font-size:12px;color:#9aa69e;'>"
            "Made for your next chapter. &copy; PATHMATE"
            "</p>"
            "</td></tr>"

            "</table>"
            "</td></tr></table>"
            "</body></html>"
        ),
        "textContent": (
            f"PATHMATE Email Verification\n\n"
            f"Your verification code is {otp_code}.\n"
            f"Use it to {action_label}.\n\n"
            f"This code expires in {expiry_mins} minutes.\n"
            "Never share your OTP with anyone.\n\n"
            "Didn't request this code? You can safely ignore this email.\n"
            "PATHMATE - Your journey. Your future."
        ),
    }


    try:
        resp = requests.post(
            BREVO_ENDPOINT,
            json=payload,
            headers={
                "api-key": api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            timeout=10,
        )
    except requests.RequestException as exc:
        current_app.logger.error(
            "Brevo OTP delivery request failed: error=%s", type(exc).__name__
        )
        return (
            False,
            "Unable to reach the email delivery service right now. Please try again shortly.",
            503,
        )

    if resp.status_code not in (200, 201, 202):
        err_code, err_msg = _extract_brevo_error(resp)
        current_app.logger.error(
            "Brevo OTP delivery rejected: status=%s code=%s message=%s",
            resp.status_code,
            err_code or "unknown",
            err_msg or "no details",
        )
        lower_msg = err_msg.lower()
        if resp.status_code == 401:
            if "unrecognised ip" in lower_msg or "authorised_ips" in lower_msg:
                return (
                    False,
                    "Email service rejected this server's IP address (Brevo Authorised IPs restriction). Please update or disable Authorised IPs in Brevo.",
                    502,
                )
            return (
                False,
                "Email service authorization failed. Please verify BREVO_API_KEY configuration.",
                502,
            )
        if resp.status_code == 403:
            return (
                False,
                "Email service denied access. Please verify your Brevo account and sender verification status.",
                502,
            )
        if resp.status_code == 429:
            return (
                False,
                "Email delivery rate limit reached. Please try again later.",
                429,
            )
        return (
            False,
            "Email delivery service rejected the request. Please verify sender configuration or try again later.",
            502,
        )

    record = OTPVerification(
        email=canonical_email,
        purpose=purpose,
        user_id=user_id,
        otp_hash=generate_password_hash(otp_code),
        expires_at=now + timedelta(minutes=expiry_mins),
        resend_available_at=now + timedelta(seconds=cooldown_sec),
        attempts=0,
        verified=False,
    )
    db.session.add(record)
    db.session.commit()

    return True, f"Verification OTP sent to {canonical_email}.", 200


def verify_otp_code(
    email: str,
    otp_code: str,
    purpose: str = "register",
    user_id: int | None = None,
) -> tuple[bool, str]:
    """Validate an OTP against the latest active OTPVerification record."""
    canonical_email = (email or "").strip().lower()
    cleaned_code = (otp_code or "").strip()

    if not cleaned_code.isdigit() or len(cleaned_code) != 6:
        return False, "Please enter a valid 6-digit OTP."

    query = OTPVerification.query.filter_by(
        email=canonical_email, purpose=purpose, verified=False
    )
    if user_id is not None:
        query = query.filter_by(user_id=user_id)

    record = query.order_by(OTPVerification.created_at.desc(), OTPVerification.id.desc()).first()
    if record is None:
        return False, "No active OTP found for this email. Please click Send OTP first."

    now = utcnow()
    expires_at = ensure_utc(record.expires_at)
    if expires_at and expires_at < now:
        return False, "This OTP has expired. Please request a new OTP."

    max_attempts = int(current_app.config.get("OTP_MAX_ATTEMPTS", 5))
    if record.attempts >= max_attempts:
        return (
            False,
            "Maximum OTP verification attempts exceeded. Please request a new OTP.",
        )

    if not check_password_hash(record.otp_hash, cleaned_code):
        record.attempts += 1
        db.session.commit()
        remaining = max(0, max_attempts - record.attempts)
        if remaining == 0:
            return (
                False,
                "Incorrect OTP. Maximum attempts reached — please request a new OTP.",
            )
        return False, f"Incorrect OTP. {remaining} attempt(s) remaining."

    record.verified = True
    db.session.commit()
    return True, "Email verified successfully."


def hash_reset_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest of a raw password reset token."""
    return hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()


def create_password_reset_token(user) -> tuple[str, PasswordResetToken]:
    """Generate a single-use, time-limited password reset token stored strictly hashed."""
    now = utcnow()
    expiry_mins = int(current_app.config.get("PASSWORD_RESET_EXPIRY_MINUTES", 20))

    # Invalidate any previously issued unused tokens for this user
    (
        PasswordResetToken.query.filter_by(user_id=user.id, used_at=None).update(
            {"used_at": now}
        )
    )

    raw_token = secrets.token_urlsafe(32)
    record = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_reset_token(raw_token),
        expires_at=now + timedelta(minutes=expiry_mins),
        used_at=None,
    )
    db.session.add(record)
    db.session.commit()
    return raw_token, record


def get_valid_reset_token(raw_token: str) -> tuple[PasswordResetToken | None, str]:
    """Validate a raw password reset token without marking it used."""
    cleaned = (raw_token or "").strip()
    if not cleaned:
        return None, "Invalid password reset link."

    record = PasswordResetToken.query.filter_by(
        token_hash=hash_reset_token(cleaned)
    ).first()
    if record is None:
        return None, "This password reset link is invalid."
    if record.used_at is not None:
        return None, "This password reset link has already been used."

    expires_at = ensure_utc(record.expires_at)
    if expires_at is not None and expires_at < utcnow():
        return None, "This password reset link has expired. Please request a new one."

    return record, ""


def send_password_reset_email(user, reset_url: str) -> tuple[bool, str, int]:
    """Send a password reset link via Brevo without logging sensitive tokens or keys."""
    api_key = (current_app.config.get("BREVO_API_KEY") or "").strip()
    sender_email = (
        current_app.config.get("BREVO_SENDER_EMAIL") or "pathmate.help@gmail.com"
    ).strip()
    sender_name = (current_app.config.get("BREVO_SENDER_NAME") or "PATHMATE").strip()
    expiry_mins = int(current_app.config.get("PASSWORD_RESET_EXPIRY_MINUTES", 20))

    if not api_key:
        current_app.logger.error(
            "Password reset email skipped: missing BREVO_API_KEY configuration."
        )
        return (
            False,
            "Email service is not configured on the server.",
            503,
        )

    payload = {
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": user.email}],
        "subject": "Reset Your PATHMATE Password",
        "htmlContent": (
            "<div style='font-family:Arial,sans-serif;max-width:540px;margin:0 auto;padding:24px;'>"
            "<h2 style='color:#596B50;margin-bottom:8px;'>PATHMATE Password Reset</h2>"
            "<p style='color:#334155;'>We received a request to reset your PATHMATE account password. "
            "Use the button below to choose a new password:</p>"
            f"<p style='margin:22px 0;'><a href='{escape(reset_url)}' "
            "style='display:inline-block;padding:12px 22px;background:#596B50;color:#F4F3EE;"
            "text-decoration:none;border-radius:8px;font-weight:600;'>Reset Password</a></p>"
            f"<p style='color:#64748b;font-size:13px;'>This single-use link expires in {expiry_mins} minutes. "
            "If you did not request a password reset, you can safely ignore this email.</p>"
            "</div>"
        ),
        "textContent": (
            f"Reset your PATHMATE password using this link (expires in {expiry_mins} minutes): {reset_url}\n"
            "If you did not request this reset, you can safely ignore this email."
        ),
    }

    try:
        resp = requests.post(
            BREVO_ENDPOINT,
            json=payload,
            headers={
                "api-key": api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            timeout=10,
        )
    except requests.RequestException as exc:
        current_app.logger.error(
            "Brevo password reset delivery request failed: error=%s", type(exc).__name__
        )
        return False, "Unable to reach email service.", 503

    if resp.status_code not in (200, 201, 202):
        err_code, err_msg = _extract_brevo_error(resp)
        current_app.logger.error(
            "Brevo password reset delivery rejected: status=%s code=%s message=%s",
            resp.status_code,
            err_code or "unknown",
            err_msg or "no details",
        )
        return False, "Email delivery failed.", 502

    return True, "Password reset instructions sent.", 200
