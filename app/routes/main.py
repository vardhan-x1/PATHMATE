"""Public main routes for PATHMATE."""

from __future__ import annotations

from flask import Blueprint, jsonify, redirect, render_template, url_for
from flask_login import current_user

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """Render the PATHMATE landing page, or redirect signed-in users to dashboard."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    return render_template("index.html")


@main_bp.route("/health")
def health():
    """Lightweight health-check endpoint."""
    return jsonify({"status": "ok", "service": "PATHMATE"})
