"""Explore Sectors & Dedicated Sector / Career routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models.career import Career
from app.models.saved_items import SavedCareer
from app.models.sector import Sector
from app.services.reference_data import get_explore_sectors_with_counts, get_public_counts

explore_bp = Blueprint("explore", __name__)


@explore_bp.route("/explore")
@login_required
def index():
    """Display all career sectors with PATHMATE estimated assessment ratings."""
    sectors = get_explore_sectors_with_counts()
    counts = get_public_counts()
    return render_template("sectors/explore.html", sectors=sectors, total_careers=counts["careers"])


@explore_bp.route("/sectors/<slug>")
@login_required
def sector_detail(slug: str):
    """Display a dedicated sector page populated dynamically from DB."""
    sector = Sector.query.filter_by(slug=slug).first_or_404()
    careers = (
        Career.query.options(joinedload(Career.sector))
        .filter_by(sector_id=sector.id)
        .order_by(Career.overall_rating.desc(), Career.title.asc())
        .all()
    )
    saved_ids = {
        row[0]
        for row in db.session.query(SavedCareer.career_id)
        .filter(SavedCareer.user_id == current_user.id)
        .all()
    }
    environments = sorted({c.work_environment for c in careers if c.work_environment})
    highlight_slug = (request.args.get("career") or "").strip()

    return render_template(
        "sectors/sector_detail.html",
        sector=sector,
        careers=careers,
        saved_career_ids=saved_ids,
        environments=environments,
        highlight_slug=highlight_slug,
    )


@explore_bp.route("/api/careers/<slug>")
@login_required
def career_detail_api(slug: str):
    """Return full career details JSON for the modal view."""
    career = Career.query.filter_by(slug=slug).first_or_404()
    is_saved = (
        SavedCareer.query.filter_by(
            user_id=current_user.id, career_id=career.id
        ).first()
        is not None
    )
    return jsonify({"ok": True, "career": career.to_dict(is_saved=is_saved)})


@explore_bp.route("/api/careers/<int:career_id>/save", methods=["POST"])
@login_required
def toggle_save_career(career_id: int):
    """Bookmark or unbookmark a career for the logged-in user."""
    career = db.session.get(Career, career_id)
    if career is None:
        return jsonify({"ok": False, "error": "Career not found."}), 404

    existing = SavedCareer.query.filter_by(
        user_id=current_user.id, career_id=career.id
    ).first()
    if existing:
        db.session.delete(existing)
        db.session.commit()
        return jsonify({"ok": True, "saved": False, "message": "Removed from saved items"})

    db.session.add(SavedCareer(user_id=current_user.id, career_id=career.id))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
    return jsonify({"ok": True, "saved": True, "message": "Career saved successfully"})
