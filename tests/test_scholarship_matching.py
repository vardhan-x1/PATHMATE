"""Tests for deterministic scholarship eligibility matching."""

from __future__ import annotations

from tests.conftest import create_user, login_user_client


def test_scholarship_matching_explains_matches_and_missing_info(app, client):
    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    page = client.get("/scholarships")
    assert page.status_code == 200
    assert b'id="scholarship-search-input"' in page.data
    assert b'id="scholarship-search-clear"' in page.data
    assert b'id="scholarships-empty"' in page.data
    assert b'data-scholarship-search="' in page.data

    # Female Diploma CSE student with 82% and 250,000 income
    resp = client.post(
        "/api/scholarships/match",
        json={
            "education_level": "Diploma / Polytechnic",
            "current_course": "Diploma CSE",
            "state": "Telangana",
            "college_type": "Government",
            "percentage": 82,
            "income_range": 250000,
            "assistance_types": ["Tuition fees"],
            "gender": "Female",
            "category": "",
            "has_disability": False,
        },
        headers={"X-CSRFToken": csrf},
    )
    assert resp.status_code == 200
    items = resp.get_json()["scholarships"]
    slugs = {s["slug"]: s for s in items}

    # AICTE Pragati should be Potentially Eligible
    assert "aicte-pragati-scholarship-girls" in slugs
    assert slugs["aicte-pragati-scholarship-girls"]["eligibility_status"] == "Potentially Eligible"

    # Saksham (PwD) should be excluded when has_disability is False
    assert "aicte-saksham-scholarship-pwd" not in slugs

    # SC scheme should appear as Potential Match with missing category confirmation when category not given
    assert "post-matric-scholarship-sc-nsp" in slugs
    assert slugs["post-matric-scholarship-sc-nsp"]["missing_info"]

    # Telangana SC ePASS match check
    ts_resp = client.post(
        "/api/scholarships/match",
        json={
            "education_level": "Diploma / Polytechnic",
            "current_course": "Diploma CSE",
            "state": "Telangana",
            "percentage": 75,
            "income_range": 150000,
            "category": "SC",
        },
        headers={"X-CSRFToken": csrf},
    )
    assert ts_resp.status_code == 200
    ts_slugs = {s["slug"]: s for s in ts_resp.get_json()["scholarships"]}
    assert "telangana-epass-post-matric-scholarship-sc-welfare-rtf-mtf" in ts_slugs
    epass_item = ts_slugs["telangana-epass-post-matric-scholarship-sc-welfare-rtf-mtf"]
    assert epass_item["deadline"] == "Deadline not confirmed"
    assert epass_item["application_frequency"]
    assert epass_item["source_url"].startswith("https://")
