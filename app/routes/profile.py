"""Student Profile routes: viewing, editing, password change, verified email change, saved items."""

from __future__ import annotations

from email_validator import EmailNotValidError, validate_email
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user

from app.extensions import db, limiter
from app.models.saved_items import SavedCareer, SavedCollege, SavedScholarship
from app.models.user import InterestQuestionnaire, User, UserProfile, utcnow
from app.services.email_service import send_otp_email, verify_otp_code
from app.services.interest_matching import QUESTIONNAIRE_OPTIONS

profile_bp = Blueprint("profile", __name__)


@profile_bp.route("/profile")
@login_required
def index():
    """Render the private user profile page."""
    if current_user.profile is None:
        current_user.profile = UserProfile(user_id=current_user.id, interests_json=[])
        db.session.commit()

    latest_questionnaire = (
        InterestQuestionnaire.query.filter_by(user_id=current_user.id)
        .order_by(InterestQuestionnaire.updated_at.desc())
        .first()
    )
    saved_careers = (
        SavedCareer.query.filter_by(user_id=current_user.id)
        .order_by(SavedCareer.created_at.desc())
        .all()
    )
    saved_colleges = (
        SavedCollege.query.filter_by(user_id=current_user.id)
        .order_by(SavedCollege.created_at.desc())
        .all()
    )
    saved_scholarships = (
        SavedScholarship.query.filter_by(user_id=current_user.id)
        .order_by(SavedScholarship.created_at.desc())
        .all()
    )

    return render_template(
        "profile/profile.html",
        profile=current_user.profile,
        latest_questionnaire=latest_questionnaire,
        saved_careers=saved_careers,
        saved_colleges=saved_colleges,
        saved_scholarships=saved_scholarships,
        education_levels=QUESTIONNAIRE_OPTIONS["education_levels"],
        interest_options=QUESTIONNAIRE_OPTIONS["interests"],
    )


@profile_bp.route("/profile/update", methods=["POST"])
@login_required
def update_profile():
    """Update username, education information, location, interests, and bio."""
    username = (request.form.get("username") or "").strip()
    if len(username) < 2 or len(username) > 64:
        flash("Username must be between 2 and 64 characters.", "error")
        return redirect(url_for("profile.index"))

    if current_user.profile is None:
        current_user.profile = UserProfile(user_id=current_user.id)

    current_user.username = username
    current_user.profile.education_level = (request.form.get("education_level") or "").strip() or None
    current_user.profile.current_course = (request.form.get("current_course") or "").strip() or None
    current_user.profile.state = (request.form.get("state") or "").strip() or None
    current_user.profile.city = (request.form.get("city") or "").strip() or None
    current_user.profile.interests_json = [
        i.strip() for i in request.form.getlist("interests") if i.strip()
    ]
    current_user.profile.bio = (request.form.get("bio") or "").strip()[:500] or None
    current_user.profile.updated_at = utcnow()
    current_user.updated_at = utcnow()

    db.session.commit()
    flash("Profile updated successfully.", "success")
    return redirect(url_for("profile.index"))


@profile_bp.route("/profile/password", methods=["POST"])
@login_required
def change_password():
    """Change the authenticated user's password after verifying current password."""
    current_pw = request.form.get("current_password") or ""
    new_pw = request.form.get("new_password") or ""
    confirm_pw = request.form.get("confirm_password") or ""

    if not current_user.check_password(current_pw):
        flash("Current password is incorrect.", "error")
        return redirect(url_for("profile.index"))

    if len(new_pw) < 8:
        flash("New password must be at least 8 characters long.", "error")
        return redirect(url_for("profile.index"))

    if new_pw != confirm_pw:
        flash("New password and confirmation do not match.", "error")
        return redirect(url_for("profile.index"))

    current_user.set_password(new_pw)
    current_user.session_version = (current_user.session_version or 1) + 1
    current_user.updated_at = utcnow()
    db.session.commit()
    login_user(current_user._get_current_object())
    flash("Password updated successfully.", "success")
    return redirect(url_for("profile.index"))


@profile_bp.route("/api/profile/email/send-otp", methods=["POST"])
@login_required
@limiter.limit(max_requests=5, window_seconds=120, key_prefix="email_change_otp")
def send_email_change_otp():
    """Send an OTP to verify a user's requested new email address."""
    data = request.get_json(silent=True) or {}
    raw_email = (data.get("new_email") or "").strip()
    try:
        canonical_email = validate_email(raw_email, check_deliverability=False).normalized.lower()
    except EmailNotValidError:
        return jsonify({"ok": False, "error": "Please enter a valid email address."}), 400

    if canonical_email == current_user.email:
        return jsonify({"ok": False, "error": "This is already your current verified email."}), 400

    if User.query.filter_by(email=canonical_email).first():
        return jsonify({"ok": False, "error": "This email is already associated with another account."}), 409

    ok, msg, status = send_otp_email(
        canonical_email, purpose="email_change", user_id=current_user.id
    )
    return jsonify({"ok": ok, "message": msg if ok else None, "error": None if ok else msg}), status


@profile_bp.route("/api/profile/email/verify", methods=["POST"])
@login_required
def verify_email_change():
    """Verify OTP and commit the user's new verified email identifier."""
    data = request.get_json(silent=True) or {}
    raw_email = (data.get("new_email") or "").strip()
    otp = (data.get("otp") or "").strip()

    try:
        canonical_email = validate_email(raw_email, check_deliverability=False).normalized.lower()
    except EmailNotValidError:
        return jsonify({"ok": False, "error": "Please enter a valid email address."}), 400

    if User.query.filter(User.email == canonical_email, User.id != current_user.id).first():
        return jsonify({"ok": False, "error": "This email is already taken."}), 409

    ok, msg = verify_otp_code(
        canonical_email, otp, purpose="email_change", user_id=current_user.id
    )
    if not ok:
        return jsonify({"ok": False, "error": msg}), 400

    current_user.email = canonical_email
    current_user.updated_at = utcnow()
    db.session.commit()
    return jsonify({"ok": True, "message": "Email updated and verified.", "email": canonical_email})


@profile_bp.route("/api/profile/saved/career/<int:career_id>", methods=["DELETE"])
@login_required
def remove_saved_career(career_id: int):
    record = SavedCareer.query.filter_by(user_id=current_user.id, career_id=career_id).first()
    if not record:
        return jsonify({"ok": False, "error": "Saved career not found."}), 404
    db.session.delete(record)
    db.session.commit()
    return jsonify({"ok": True})


@profile_bp.route("/api/profile/saved/college/<int:college_id>", methods=["DELETE"])
@login_required
def remove_saved_college(college_id: int):
    record = SavedCollege.query.filter_by(user_id=current_user.id, college_id=college_id).first()
    if not record:
        return jsonify({"ok": False, "error": "Saved college not found."}), 404
    db.session.delete(record)
    db.session.commit()
    return jsonify({"ok": True})


@profile_bp.route("/api/profile/saved/scholarship/<int:scholarship_id>", methods=["DELETE"])
@login_required
def remove_saved_scholarship(scholarship_id: int):
    record = SavedScholarship.query.filter_by(
        user_id=current_user.id, scholarship_id=scholarship_id
    ).first()
    if not record:
        return jsonify({"ok": False, "error": "Saved scholarship not found."}), 404
    db.session.delete(record)
    db.session.commit()
    return jsonify({"ok": True})
