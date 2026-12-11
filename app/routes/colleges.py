"""Find College routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.college import College
from app.models.saved_items import SavedCollege
from app.services.college_matching import (
    get_college_filter_options,
    paginate_list,
    search_colleges,
)

colleges_bp = Blueprint("colleges", __name__)
DEFAULT_COLLEGES_PER_PAGE = 24


def _user_saved_college_ids() -> set[int]:
    return {
        row[0]
        for row in db.session.query(SavedCollege.college_id)
        .filter(SavedCollege.user_id == current_user.id)
        .all()
    }


@colleges_bp.route("/colleges")
@login_required
def index():
    """Render the Find College page with deterministic filter controls and pagination."""
    params = request.args.to_dict()
    page = max(1, request.args.get("page", default=1, type=int))
    per_page = max(1, min(request.args.get("per_page", default=DEFAULT_COLLEGES_PER_PAGE, type=int), 100))

    matched = search_colleges(params)
    page_items, pagination = paginate_list(matched, page=page, per_page=per_page)
    filters = get_college_filter_options()
    saved_ids = _user_saved_college_ids()
    return render_template(
        "colleges/colleges.html",
        colleges=page_items,
        pagination=pagination,
        filters=filters,
        saved_college_ids=saved_ids,
        initial_query=(params.get("q") or "").strip(),
        initial_filters={
            "education_level": (params.get("education_level") or "").strip(),
            "sector": (params.get("sector") or "").strip(),
            "career": (params.get("career") or "").strip(),
            "course": (params.get("course") or "").strip(),
            "state": (params.get("state") or "").strip(),
            "city": (params.get("city") or "").strip(),
            "college_type": (params.get("college_type") or "").strip(),
            "budget": (params.get("budget") or "").strip(),
            "min_rating": (params.get("min_rating") or "").strip(),
        },
    )


@colleges_bp.route("/api/colleges/search")
@login_required
def search_api():
    """Return deterministically filtered and ranked colleges (optionally paginated)."""
    params = request.args.to_dict()
    results = search_colleges(params)
    saved_ids = _user_saved_college_ids()

    if "page" in request.args or "per_page" in request.args:
        page = max(1, request.args.get("page", default=1, type=int))
        per_page = max(1, min(request.args.get("per_page", default=DEFAULT_COLLEGES_PER_PAGE, type=int), 100))
        page_items, pagination = paginate_list(results, page=page, per_page=per_page)
        for col in page_items:
            col["is_saved"] = col["id"] in saved_ids
        return jsonify({"ok": True, "colleges": page_items, "pagination": pagination, "total": pagination["total"]})

    for col in results:
        col["is_saved"] = col["id"] in saved_ids
    return jsonify({"ok": True, "colleges": results, "total": len(results)})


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
        return jsonify({"ok": True, "saved": False, "message": "Removed from saved items"})

    db.session.add(SavedCollege(user_id=current_user.id, college_id=college.id))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
    return jsonify({"ok": True, "saved": True, "message": "College saved successfully"})
