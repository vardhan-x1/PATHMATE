"""Scholarship Finder routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError

from app.extensions import db, get_json_dict
from app.models.saved_items import SavedScholarship
from app.models.scholarship import Scholarship
from app.services.college_matching import paginate_list
from app.services.scholarship_matching import (
    SCHOLARSHIP_FORM_OPTIONS,
    match_scholarships,
    search_scholarships_catalog,
)

scholarships_bp = Blueprint("scholarships", __name__)
DEFAULT_SCHOLARSHIPS_PER_PAGE = 24


def _user_saved_scholarship_ids() -> set[int]:
    return {
        row[0]
        for row in db.session.query(SavedScholarship.scholarship_id)
        .filter(SavedScholarship.user_id == current_user.id)
        .all()
    }


@scholarships_bp.route("/scholarships")
@login_required
def index():
    """Render the Scholarship Finder questionnaire and paginated directory."""
    query_text = (request.args.get("q") or "").strip()
    page = max(1, request.args.get("page", default=1, type=int))
    per_page = max(1, min(request.args.get("per_page", default=DEFAULT_SCHOLARSHIPS_PER_PAGE, type=int), 100))

    matched = search_scholarships_catalog(query_text)
    page_items, pagination = paginate_list(matched, page=page, per_page=per_page)
    saved_ids = _user_saved_scholarship_ids()
    return render_template(
        "scholarships/scholarships.html",
        scholarships=page_items,
        pagination=pagination,
        options=SCHOLARSHIP_FORM_OPTIONS,
        saved_scholarship_ids=saved_ids,
        initial_query=query_text,
    )


@scholarships_bp.route("/api/scholarships/match", methods=["POST"])
@login_required
def match_api():
    """Run deterministic eligibility matching against structured scholarship rules."""
    payload = get_json_dict()
    results = match_scholarships(payload)
    saved_ids = _user_saved_scholarship_ids()
    for sch in results:
        sch["is_saved"] = sch["id"] in saved_ids
    return jsonify({"ok": True, "scholarships": results, "total": len(results)})


@scholarships_bp.route("/api/scholarships/all")
@login_required
def all_api():
    """Return all scholarships JSON (supports optional text query and pagination)."""
    query_text = (request.args.get("q") or "").strip()
    items = search_scholarships_catalog(query_text)
    saved_ids = _user_saved_scholarship_ids()

    if "page" in request.args or "per_page" in request.args:
        page = max(1, request.args.get("page", default=1, type=int))
        per_page = max(1, min(request.args.get("per_page", default=DEFAULT_SCHOLARSHIPS_PER_PAGE, type=int), 100))
        page_items, pagination = paginate_list(items, page=page, per_page=per_page)
        for sch in page_items:
            sch["is_saved"] = sch["id"] in saved_ids
        return jsonify({"ok": True, "scholarships": page_items, "pagination": pagination, "total": pagination["total"]})

    for sch in items:
        sch["is_saved"] = sch["id"] in saved_ids
    return jsonify({"ok": True, "scholarships": items, "total": len(items)})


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
        return jsonify({"ok": True, "saved": False, "message": "Removed from saved items"})

    db.session.add(SavedScholarship(user_id=current_user.id, scholarship_id=sch.id))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
    return jsonify({"ok": True, "saved": True, "message": "Scholarship saved successfully"})
