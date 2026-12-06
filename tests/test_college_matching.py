"""Tests for deterministic college filtering and verification transparency."""

from __future__ import annotations

from tests.conftest import create_user, login_user_client


def test_college_page_and_deterministic_filters(app, client):
    with app.app_context():
        create_user()
    login_user_client(client)

    page = client.get("/colleges")
    assert page.status_code == 200
    assert b'id="college-search-input"' in page.data
    assert b'id="college-search-clear"' in page.data
    assert b'id="colleges-empty"' in page.data
    assert b'data-college-search="' in page.data
    assert b'id="district-modal"' in page.data
    assert b'id="cf-city-trigger"' in page.data
    assert b'Select state first' in page.data
    assert b'pm-select-trigger-chevron' in page.data
    assert b'Select District' in page.data

    # Single authoritative India districts JSON covers every college state cleanly
    dist_resp = client.get("/static/data/india_districts.json")
    assert dist_resp.status_code == 200
    dist_data = dist_resp.get_json()
    assert len(dist_data["Telangana"]) == 33
    assert "Hyderabad" in dist_data["Telangana"] and "Warangal" in dist_data["Telangana"]
    assert len(dist_data["Karnataka"]) == 31
    assert "Bengaluru Urban" in dist_data["Karnataka"]

    # District alias matching works when applying official district names
    blr_res = client.get("/api/colleges/search?state=Karnataka&city=Bengaluru%20Urban")
    assert blr_res.status_code == 200
    assert len(blr_res.get_json()["colleges"]) >= 1
    war_res = client.get("/api/colleges/search?state=Telangana&city=Warangal")
    assert war_res.status_code == 200
    assert len(war_res.get_json()["colleges"]) >= 1

    # Filter by state & government type
    res = client.get("/api/colleges/search?state=Telangana&college_type=Government")
    assert res.status_code == 200
    colleges = res.get_json()["colleges"]
    assert len(colleges) >= 15
    assert all(c["state"] == "Telangana" and c["college_type"] == "Government" for c in colleges)

    # Filter by education level (Diploma / Polytechnic) in Telangana
    dip_res = client.get("/api/colleges/search?state=Telangana&education_level=Diploma%20%2F%20Polytechnic")
    assert dip_res.status_code == 200
    dip_names = [c["name"] for c in dip_res.get_json()["colleges"]]
    assert any("Abdullapurmet" in n for n in dip_names)
    assert any("Masab Tank" in n for n in dip_names)
    assert any("Ramanthapur" in n for n in dip_names)

    # Filter by Intermediate (10+2) & Law sector
    inter_res = client.get("/api/colleges/search?education_level=Intermediate%20(10%2B2)")
    assert inter_res.status_code == 200
    assert len(inter_res.get_json()["colleges"]) >= 10

    law_res = client.get("/api/colleges/search?sector=law-public-services")
    assert law_res.status_code == 200
    assert len(law_res.get_json()["colleges"]) >= 8

    # Filter by budget <= 50,000
    budget_res = client.get("/api/colleges/search?budget=0-50000")
    assert budget_res.status_code == 200
    for c in budget_res.get_json()["colleges"]:
        assert c["annual_fee_min"] <= 50000

    # Detail API exposes provenance & source_url
    detail = client.get("/api/colleges/indian-institute-of-technology-madras")
    assert detail.status_code == 200
    col_data = detail.get_json()["college"]
    assert col_data["verification_status"] == "institutional_reference"
    assert col_data["official_website"].startswith("https://")
    assert col_data["source_url"].startswith("https://")
    assert "Undergraduate" in col_data["education_levels"]
