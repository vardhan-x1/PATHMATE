"""Interest Questionnaire routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template
from flask_login import current_user, login_required

from app.extensions import get_json_dict
from app.models.user import InterestQuestionnaire
from app.services.interest_matching import (
    QUESTIONNAIRE_OPTIONS,
    evaluate_and_save_questionnaire,
    validate_questionnaire_payload,
)

interests_bp = Blueprint("interests", __name__)


@interests_bp.route("/interests")
@login_required
def index():
    """Render the multi-step interest questionnaire and any previous results."""
    latest = (
        InterestQuestionnaire.query.filter_by(user_id=current_user.id)
        .order_by(InterestQuestionnaire.updated_at.desc())
        .first()
    )
    saved_responses = latest.responses_json if latest and latest.responses_json else {}
    saved_results = latest.results_json if latest and latest.results_json else []
    return render_template(
        "interests/questionnaire.html",
        options=QUESTIONNAIRE_OPTIONS,
        saved_responses=saved_responses,
        saved_results=saved_results,
    )


@interests_bp.route("/api/interests/evaluate", methods=["POST"])
@login_required
def evaluate():
    """Validate questionnaire submission, compute deterministic sector matches, and save."""
    payload = get_json_dict()
    ok, error_msg, normalized = validate_questionnaire_payload(payload)
    if not ok:
        return jsonify({"ok": False, "error": error_msg}), 400

    results = evaluate_and_save_questionnaire(current_user, normalized)
    return jsonify({"ok": True, "results": results})
