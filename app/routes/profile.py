"""Account Settings & Saved Information routes (editing, password change, verified email change, saved items)."""

from __future__ import annotations

from email_validator import EmailNotValidError, validate_email
from flask import Blueprint, current_app, flash, g, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import joinedload

from app.extensions import clean_str, db, get_json_dict, limiter
from app.models.career import Career
from app.models.orbit import OrbitConversation, OrbitMessage
from app.models.saved_items import SavedCareer, SavedCollege, SavedScholarship
from app.models.user import InterestQuestionnaire, OTPVerification, PasswordResetToken, User, UserProfile, utcnow
from app.routes.auth import validate_password_strength
from app.services.email_service import send_otp_email, verify_otp_code
from app.services.interest_matching import QUESTIONNAIRE_OPTIONS

profile_bp = Blueprint("profile", __name__)

_VALID_SAVED_TABS = {"all", "colleges", "scholarships", "careers"}


@profile_bp.route("/account-settings")
@login_required
def account_settings():
    """Render the dedicated Account Settings page (profile details, preferences, security, theme)."""
    if current_user.profile is None:
        current_user.profile = UserProfile(user_id=current_user.id, interests_json=[])
        db.session.commit()

    latest_questionnaire = (
        InterestQuestionnaire.query.filter_by(user_id=current_user.id)
        .order_by(InterestQuestionnaire.updated_at.desc())
        .first()
    )

    return render_template(
        "account/account_settings.html",
        profile=current_user.profile,
        latest_questionnaire=latest_questionnaire,
        education_levels=QUESTIONNAIRE_OPTIONS["education_levels"],
        interest_options=QUESTIONNAIRE_OPTIONS["interests"],
    )


@profile_bp.route("/saved")
@login_required
def saved():
    """Render the dedicated Saved Information page organized into Colleges, Scholarships, and Careers."""
    active_tab = (request.args.get("tab") or "all").strip().lower()
    if active_tab not in _VALID_SAVED_TABS:
        active_tab = "all"

    saved_careers = (
        SavedCareer.query.options(joinedload(SavedCareer.career).joinedload(Career.sector))
        .filter_by(user_id=current_user.id)
        .order_by(SavedCareer.created_at.desc())
        .all()
    )
    saved_colleges = (
        SavedCollege.query.options(joinedload(SavedCollege.college))
        .filter_by(user_id=current_user.id)
        .order_by(SavedCollege.created_at.desc())
        .all()
    )
    saved_scholarships = (
        SavedScholarship.query.options(joinedload(SavedScholarship.scholarship))
        .filter_by(user_id=current_user.id)
        .order_by(SavedScholarship.created_at.desc())
        .all()
    )

    return render_template(
        "saved/saved.html",
        active_tab=active_tab,
        saved_careers=saved_careers,
        saved_colleges=saved_colleges,
        saved_scholarships=saved_scholarships,
    )


@profile_bp.route("/profile/update", methods=["POST"])
@login_required
def update_profile():
    """Update username, education information, location, interests, and bio."""
    username = clean_str(request.form.get("username"), max_length=100)
    if len(username) < 2 or len(username) > 64:
        flash("Username must be between 2 and 64 characters.", "error")
        return redirect(url_for("profile.account_settings"))

    if current_user.profile is None:
        current_user.profile = UserProfile(user_id=current_user.id)

    allowed_interests = set(QUESTIONNAIRE_OPTIONS["interests"])
    selected_interests = [
        i.strip()
        for i in request.form.getlist("interests")
        if isinstance(i, str) and i.strip() in allowed_interests
    ]

    current_user.username = username
    current_user.profile.education_level = clean_str(request.form.get("education_level"), max_length=100) or None
    current_user.profile.current_course = clean_str(request.form.get("current_course"), max_length=150) or None
    current_user.profile.state = clean_str(request.form.get("state"), max_length=100) or None
    current_user.profile.city = clean_str(request.form.get("city"), max_length=100) or None
    current_user.profile.interests_json = selected_interests
    current_user.profile.bio = clean_str(request.form.get("bio"), max_length=500) or None
    current_user.profile.updated_at = utcnow()
    current_user.updated_at = utcnow()

    db.session.commit()
    flash("Account settings updated successfully.", "success")
    return redirect(url_for("profile.account_settings"))


@profile_bp.route("/profile/password", methods=["POST"])
@login_required
def change_password():
    """Change the authenticated user's password after verifying current password."""
    current_pw = request.form.get("current_password") or ""
    new_pw = request.form.get("new_password") or ""
    confirm_pw = request.form.get("confirm_password") or ""

    if not current_user.check_password(current_pw):
        flash("Current password is incorrect.", "error")
        return redirect(url_for("profile.account_settings"))

    pw_err = validate_password_strength(new_pw, confirm_pw)
    if pw_err:
        flash(pw_err, "error")
        return redirect(url_for("profile.account_settings"))

    now = utcnow()
    current_user.set_password(new_pw)
    current_user.session_version = (current_user.session_version or 1) + 1
    current_user.updated_at = now
    PasswordResetToken.query.filter_by(user_id=current_user.id, used_at=None).update(
        {"used_at": now}
    )
    db.session.commit()
    login_user(current_user._get_current_object())
    flash("Password updated successfully.", "success")
    return redirect(url_for("profile.account_settings"))


@profile_bp.route("/api/profile/email/send-otp", methods=["POST"])
@login_required
@limiter.limit(max_requests=5, window_seconds=120, key_prefix="email_change_otp")
def send_email_change_otp():
    """Send an OTP to verify a user's requested new email address."""
    data = get_json_dict()
    raw_email = clean_str(data.get("new_email"), max_length=255)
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
@limiter.limit(max_requests=10, window_seconds=300, key_prefix="email_change_verify")
def verify_email_change():
    """Verify OTP and commit the user's new verified email identifier."""
    data = get_json_dict()
    raw_email = clean_str(data.get("new_email"), max_length=255)
    otp = clean_str(data.get("otp"), max_length=12)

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


@profile_bp.route("/profile/delete", methods=["POST"])
@login_required
@limiter.limit(max_requests=8, window_seconds=120, key_prefix="account_delete")
def delete_account():
    """Verify current password and permanently delete the authenticated user's account and data."""
    wants_json = request.is_json or "application/json" in request.headers.get("Accept", "")
    if request.is_json:
        raw_pw = get_json_dict().get("password")
        password = raw_pw if isinstance(raw_pw, str) else ""
    else:
        password = request.form.get("password") or ""

    def _error_response(message: str, status_code: int):
        if wants_json:
            return jsonify({"ok": False, "error": message}), status_code
        flash(message, "error")
        return redirect(url_for("profile.account_settings"))

    if not password or len(password) > 128:
        return _error_response(
            "Please enter your current password." if not password else "Incorrect password. Please try again.",
            400 if not password else 401,
        )

    user = db.session.get(User, current_user.id)
    if user is None or not user.check_password(password):
        return _error_response("Incorrect password. Please try again.", 401)

    user_id = user.id
    user_email = user.email

    try:
        conv_ids = [
            cid
            for (cid,) in db.session.query(OrbitConversation.id).filter_by(user_id=user_id).all()
        ]
        if conv_ids:
            OrbitMessage.query.filter(OrbitMessage.conversation_id.in_(conv_ids)).delete(
                synchronize_session=False
            )
        OrbitConversation.query.filter_by(user_id=user_id).delete(synchronize_session=False)
        SavedCareer.query.filter_by(user_id=user_id).delete(synchronize_session=False)
        SavedCollege.query.filter_by(user_id=user_id).delete(synchronize_session=False)
        SavedScholarship.query.filter_by(user_id=user_id).delete(synchronize_session=False)
        InterestQuestionnaire.query.filter_by(user_id=user_id).delete(synchronize_session=False)
        PasswordResetToken.query.filter_by(user_id=user_id).delete(synchronize_session=False)
        OTPVerification.query.filter(
            (OTPVerification.user_id == user_id) | (OTPVerification.email == user_email)
        ).delete(synchronize_session=False)
        UserProfile.query.filter_by(user_id=user_id).delete(synchronize_session=False)
        User.query.filter_by(id=user_id).delete(synchronize_session=False)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Permanent account deletion failed for user_id=%s", user_id)
        return _error_response(
            "Unable to delete your account right now. Please try again.",
            500,
        )

    db.session.expunge_all()
    logout_user()
    session.clear()
    g.pop("csrf_token", None)
    flash("Your PATHMATE account has been permanently deleted.", "success")
    redirect_url = url_for("auth.login")

    if wants_json:
        return jsonify({"ok": True, "redirect_url": redirect_url}), 200
    return redirect(redirect_url)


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
