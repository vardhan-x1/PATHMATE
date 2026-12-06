"""Tests for Dashboard, Explore, 10 Sectors, 150+ Careers, and Career Detail Modal API."""

from __future__ import annotations

from app.models.sector import Sector
from tests.conftest import create_user, login_user_client


def test_dashboard_and_explore_and_sector_pages(app, client):
    with app.app_context():
        create_user()
        sectors = Sector.query.all()
        assert len(sectors) == 10
        for s in sectors:
            assert len(s.careers) >= 15

    login_user_client(client)

    dash = client.get("/dashboard")
    assert dash.status_code == 200
    assert b"Find Your Path" in dash.data
    assert b"Check Orbit AI" in dash.data
    assert b"journey-svg" in dash.data
    for label in (b"Technology", b"Medicine", b"Engineering", b"Creativity", b"Science", b"Business"):
        assert label in dash.data

    explore = client.get("/explore")
    assert explore.status_code == 200
    assert b"Computer Science &amp; IT" in explore.data
    assert b"Agriculture &amp; Environmental Sciences" in explore.data

    sec_detail = client.get("/sectors/computer-science-it?career=ai-engineer")
    assert sec_detail.status_code == 200
    assert b"AI Engineer" in sec_detail.data
    assert b"Stress Test:" in sec_detail.data
    assert b"Stress est" not in sec_detail.data

    career_api = client.get("/api/careers/cloud-security-engineer")
    assert career_api.status_code == 200
    c = career_api.get_json()["career"]
    assert c["entry_salary_min"] > 0
    assert c["mid_salary_max"] >= c["entry_salary_max"]
    assert len(c["roadmap"]) >= 4
