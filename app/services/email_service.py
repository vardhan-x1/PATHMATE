"""Transactional OTP email delivery & verification service using Brevo API."""

from __future__ import annotations

import secrets
from datetime import timedelta

import requests
from flask import current_app
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.user import OTPVerification, ensure_utc, utcnow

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
        .order_by(OTPVerification.created_at.desc())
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
        "subject": "Your PATHMATE Verification OTP",
        "htmlContent": (
            f"<div style='font-family:Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;'>"
            f"<h2 style='color:#4f46e5;margin-bottom:8px;'>PATHMATE Verification Code</h2>"
            f"<p style='color:#334155;'>Use the one-time passcode below to {action_label}:</p>"
            f"<div style='font-size:28px;font-weight:700;letter-spacing:6px;padding:14px 20px;"
            f"background:#f1f5f9;border-radius:10px;text-align:center;color:#0f172a;margin:16px 0;'>"
            f"{otp_code}</div>"
            f"<p style='color:#64748b;font-size:13px;'>This code expires in {expiry_mins} minutes. "
            f"Never share your OTP with anyone.</p>"
            f"</div>"
        ),
        "textContent": (
            f"Your PATHMATE verification code is {otp_code}. "
            f"Use it to {action_label}. This code expires in {expiry_mins} minutes."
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

    record = query.order_by(OTPVerification.created_at.desc()).first()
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
