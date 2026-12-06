"""Find College routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required

from app.extensions import db
from app.models.college import College
from app.models.saved_items import SavedCollege
from app.services.college_matching import get_college_filter_options, search_colleges

colleges_bp = Blueprint("colleges", __name__)


@colleges_bp.route("/colleges")
@login_required
def index():
    """Render the Find College page with deterministic filter controls."""
    colleges = College.query.order_by(College.rating.desc(), College.name.asc()).all()
    filters = get_college_filter_options()
    saved_ids = {
        sc.college_id
        for sc in SavedCollege.query.filter_by(user_id=current_user.id).all()
    }
    return render_template(
        "colleges/colleges.html",
        colleges=colleges,
        filters=filters,
        saved_college_ids=saved_ids,
    )


@colleges_bp.route("/api/colleges/search")
@login_required
def search_api():
    """Return deterministically filtered and ranked colleges."""
    results = search_colleges(request.args.to_dict())
    saved_ids = {
        sc.college_id
        for sc in SavedCollege.query.filter_by(user_id=current_user.id).all()
    }
    for col in results:
        col["is_saved"] = col["id"] in saved_ids
    return jsonify({"ok": True, "colleges": results})


@colleges_bp.route("/api/colleges/<slug>")
@login_required
def detail_api(slug: str):
    """Return detailed college metadata JSON for modal inspection."""
    college = College.query.filter_by(slug=slug).first_or_404()
    is_saved = (
        SavedCollege.query.filter_by(
            user_id=current_user.id, college_id=college.id
        ).first()
        is not None
    )
    return jsonify({"ok": True, "college": college.to_dict(is_saved=is_saved)})


@colleges_bp.route("/api/colleges/<int:college_id>/save", methods=["POST"])
@login_required
def toggle_save_college(college_id: int):
    """Bookmark or unbookmark a college for the current user."""
    college = db.session.get(College, college_id)
    if college is None:
        return jsonify({"ok": False, "error": "College not found."}), 404

    existing = SavedCollege.query.filter_by(
        user_id=current_user.id, college_id=college.id
    ).first()
    if existing:
        db.session.delete(existing)
        db.session.commit()
        return jsonify({"ok": True, "saved": False, "message": "Removed from saved colleges."})

    db.session.add(SavedCollege(user_id=current_user.id, college_id=college.id))
    db.session.commit()
    return jsonify({"ok": True, "saved": True, "message": "College saved to your profile."})
