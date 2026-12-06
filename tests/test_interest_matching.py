"""Tests for deterministic weighted interest matching and persistence."""

from __future__ import annotations

from app.models.user import InterestQuestionnaire
from tests.conftest import create_user, login_user_client


def test_deterministic_interest_matching_cs_and_healthcare(app, client):
    with app.app_context():
        u = create_user()
        user_id = u.id
    csrf = login_user_client(client)

    # Computer Science profile
    cs_resp = client.post(
        "/api/interests/evaluate",
        json={
            "education_level": "Diploma / Polytechnic",
            "current_qualification": "Diploma CSE",
            "preferred_subjects": ["Computer Science", "Mathematics"],
            "favorite_subject": "Computer Science",
            "interests": ["Computers", "Technology"],
            "work_hours": ["8 hours"],
            "stress_tolerance": "High",
            "work_environments": ["Office", "Remote"],
            "salary_expectations": ["₹6–10 LPA (Growth Preference)"],
        },
        headers={"X-CSRFToken": csrf},
    )
    assert cs_resp.status_code == 200
    results = cs_resp.get_json()["results"]
    assert len(results) == 15
    assert results[0]["sector_slug"] == "computer-science-it"
    assert 0 <= results[0]["score"] <= 100
    assert results[0]["reasons"]

    # Healthcare profile
    med_resp = client.post(
        "/api/interests/evaluate",
        json={
            "education_level": "Class 12 / Higher Secondary",
            "current_qualification": "BiPC",
            "preferred_subjects": ["Biology", "Chemistry"],
            "favorite_subject": "Biology",
            "interests": ["Saving people", "Science"],
            "work_hours": ["12 hours", "Emergency/on-call work acceptable"],
            "stress_tolerance": "High",
            "work_environments": ["Hospital"],
            "salary_expectations": ["₹10–18 LPA (High Growth Preference)"],
        },
        headers={"X-CSRFToken": csrf},
    )
    assert med_resp.status_code == 200
    med_results = med_resp.get_json()["results"]
    assert med_results[0]["sector_slug"] == "healthcare-medicine"

    # Aviation & Aerospace profile (new sector integration check)
    aero_resp = client.post(
        "/api/interests/evaluate",
        json={
            "education_level": "Class 12 / Higher Secondary",
            "current_qualification": "MPC",
            "preferred_subjects": ["Physics", "Mathematics"],
            "favorite_subject": "Physics",
            "interests": ["Aviation & Space", "Science"],
            "work_hours": ["8 hours", "Emergency/on-call work acceptable"],
            "stress_tolerance": "High",
            "work_environments": ["Airfield / Flight Ops", "Laboratory"],
            "salary_expectations": ["₹10–18 LPA (High Growth Preference)"],
        },
        headers={"X-CSRFToken": csrf},
    )
    assert aero_resp.status_code == 200
    aero_results = aero_resp.get_json()["results"]
    assert aero_results[0]["sector_slug"] == "aviation-aerospace-space-exploration"

    # Persistence verified
    with app.app_context():
        saved = InterestQuestionnaire.query.filter_by(user_id=user_id).all()
        assert len(saved) == 3


def test_interest_validation_rejects_incomplete_payload(app, client):
    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    bad = client.post(
        "/api/interests/evaluate",
        json={"education_level": "Class 12 / Higher Secondary"},
        headers={"X-CSRFToken": csrf},
    )
    assert bad.status_code == 400
    assert bad.get_json()["ok"] is False
