"""Scholarship Finder routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required

from app.extensions import db
from app.models.saved_items import SavedScholarship
from app.models.scholarship import Scholarship
from app.services.scholarship_matching import SCHOLARSHIP_FORM_OPTIONS, match_scholarships

scholarships_bp = Blueprint("scholarships", __name__)


@scholarships_bp.route("/scholarships")
@login_required
def index():
    """Render the Scholarship Finder questionnaire and directory."""
    scholarships = Scholarship.query.order_by(Scholarship.name.asc()).all()
    saved_ids = {
        ss.scholarship_id
        for ss in SavedScholarship.query.filter_by(user_id=current_user.id).all()
    }
    return render_template(
        "scholarships/scholarships.html",
        scholarships=scholarships,
        options=SCHOLARSHIP_FORM_OPTIONS,
        saved_scholarship_ids=saved_ids,
    )


@scholarships_bp.route("/api/scholarships/match", methods=["POST"])
@login_required
def match_api():
    """Run deterministic eligibility matching against structured scholarship rules."""
    payload = request.get_json(silent=True) or {}
    results = match_scholarships(payload)
    saved_ids = {
        ss.scholarship_id
        for ss in SavedScholarship.query.filter_by(user_id=current_user.id).all()
    }
    for sch in results:
        sch["is_saved"] = sch["id"] in saved_ids
    return jsonify({"ok": True, "scholarships": results})


@scholarships_bp.route("/api/scholarships/all")
@login_required
def all_api():
    """Return all scholarships JSON."""
    scholarships = Scholarship.query.order_by(Scholarship.name.asc()).all()
    saved_ids = {
        ss.scholarship_id
        for ss in SavedScholarship.query.filter_by(user_id=current_user.id).all()
    }
    items = [s.to_dict(is_saved=(s.id in saved_ids)) for s in scholarships]
    return jsonify({"ok": True, "scholarships": items})


@scholarships_bp.route("/api/scholarships/<slug>")
@login_required
def detail_api(slug: str):
    """Return detailed scholarship record for modal display."""
    sch = Scholarship.query.filter_by(slug=slug).first_or_404()
    is_saved = (
        SavedScholarship.query.filter_by(
            user_id=current_user.id, scholarship_id=sch.id
        ).first()
        is not None
    )
    return jsonify({"ok": True, "scholarship": sch.to_dict(is_saved=is_saved)})


@scholarships_bp.route("/api/scholarships/<int:scholarship_id>/save", methods=["POST"])
@login_required
def toggle_save_scholarship(scholarship_id: int):
    """Bookmark or unbookmark a scholarship for the current user."""
    sch = db.session.get(Scholarship, scholarship_id)
    if sch is None:
        return jsonify({"ok": False, "error": "Scholarship not found."}), 404

    existing = SavedScholarship.query.filter_by(
        user_id=current_user.id, scholarship_id=sch.id
    ).first()
    if existing:
        db.session.delete(existing)
        db.session.commit()
        return jsonify({"ok": True, "saved": False, "message": "Removed from saved scholarships."})

    db.session.add(SavedScholarship(user_id=current_user.id, scholarship_id=sch.id))
    db.session.commit()
    return jsonify({"ok": True, "saved": True, "message": "Scholarship saved to your profile."})
