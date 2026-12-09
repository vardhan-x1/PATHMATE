"""Authenticated Dashboard route."""

from __future__ import annotations

from flask import Blueprint, render_template
from flask_login import login_required

from app.services.reference_data import get_dashboard_reference, get_public_counts

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def index():
    """Render the unified PATHMATE dashboard overview."""
    ref = get_dashboard_reference()
    counts = get_public_counts()

    return render_template(
        "dashboard/dashboard.html",
        interest_sectors=ref["interest_sectors"],
        featured_careers=ref["featured_careers"],
        total_sectors=counts["sectors"],
        total_careers=counts["careers"],
        total_colleges=counts["colleges"],
    )
