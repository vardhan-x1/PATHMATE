"""Authenticated Dashboard route."""

from __future__ import annotations

from flask import Blueprint, render_template
from flask_login import login_required

from app.models.career import Career
from app.models.college import College
from app.models.sector import Sector

dashboard_bp = Blueprint("dashboard", __name__)

DASHBOARD_INTEREST_SLUGS = [
    "computer-science-it",
    "healthcare-medicine",
    "art-design",
    "civil-engineering-construction",
    "business-management",
    "science-research",
]


@dashboard_bp.route("/dashboard")
@login_required
def index():
    """Render the 5-section authenticated PATHMATE dashboard."""
    sectors_by_slug = {
        s.slug: s
        for s in Sector.query.filter(Sector.slug.in_(DASHBOARD_INTEREST_SLUGS)).all()
    }
    interest_sectors = [
        sectors_by_slug[slug]
        for slug in DASHBOARD_INTEREST_SLUGS
        if slug in sectors_by_slug
    ]
    if len(interest_sectors) < 6:
        interest_sectors = Sector.query.order_by(Sector.id.asc()).limit(6).all()

    featured_careers = (
        Career.query.filter_by(is_featured=True)
        .order_by(Career.overall_rating.desc(), Career.title.asc())
        .limit(6)
        .all()
    )
    if len(featured_careers) < 6:
        featured_careers = (
            Career.query.order_by(Career.overall_rating.desc(), Career.title.asc())
            .limit(6)
            .all()
        )

    return render_template(
        "dashboard/dashboard.html",
        interest_sectors=interest_sectors,
        featured_careers=featured_careers,
        total_sectors=Sector.query.count(),
        total_careers=Career.query.count(),
        total_colleges=College.query.count(),
    )
