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
    assert b'id="cf-course"' in page.data
    assert b'data-select-single-click="true"' in page.data
    assert b'<option value="">Select Preferred Course</option>' in page.data
    assert b'type="text"\n            id="cf-course"' not in page.data
    assert b'placeholder="e.g. B.Tech, MBBS"' not in page.data

    # Preferred Course options come strictly from verified College.courses_json data and persist on reload
    from app.models.college import College
    import html as html_lib
    import re
    page_html = page.data.decode("utf-8")
    course_block = page_html.split('id="cf-course"', 1)[1].split("</select>", 1)[0]
    rendered_courses = [
        html_lib.unescape(v)
        for v in re.findall(r'<option value="([^"]+)"', course_block)
        if v
    ]
    assert len(rendered_courses) >= 100
    assert "B.Arch" in rendered_courses
    with app.app_context():
        db_courses = {
            c.strip().lower()
            for col in College.query.all()
            for c in (col.courses_json or [])
            if isinstance(c, str) and c.strip()
        }
    assert all(rc.lower() in db_courses for rc in rendered_courses)

    course_filtered_page = client.get("/colleges?course=B.Arch")
    assert course_filtered_page.status_code == 200
    assert b'<option value="B.Arch" selected>B.Arch</option>' in course_filtered_page.data

    course_api = client.get("/api/colleges/search?course=B.Arch")
    assert course_api.status_code == 200
    course_results = course_api.get_json()["colleges"]
    assert len(course_results) >= 1
    assert all(any("b.arch" in c.lower() for c in col["courses"]) for col in course_results)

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


def test_college_data_integrity_sgm_and_unverified_handling(app, client):
    from app.models.college import College

    with app.app_context():
        create_user()
    login_user_client(client)

    # 1. SGM Polytechnic returns only its verified SBTET branches (CSE, ARCH, AUTO, CCP)
    sgm_res = client.get("/api/colleges/s-g-m-government-polytechnic-abdullapurmet")
    assert sgm_res.status_code == 200
    sgm = sgm_res.get_json()["college"]
    assert sgm["verification_status"] == "institutional_reference"
    assert sgm["education_levels"] == ["Diploma / Polytechnic"]
    courses_joined = " | ".join(sgm["courses"]).lower()
    assert "cse" in courses_joined
    assert "architectural assistantship" in courses_joined and "arch" in courses_joined
    assert "automobile" in courses_joined and "auto" in courses_joined
    assert "commercial & computer practice" in courses_joined and "ccp" in courses_joined
    for erroneous in ("diploma in civil", "diploma in mechanical", "diploma in eee", "diploma in ece"):
        assert erroneous not in courses_joined
    assert len(sgm["courses"]) == 4

    # Search by district alias Rangareddy finds SGM Polytechnic accurately
    rr_res = client.get("/api/colleges/search?state=Telangana&city=Rangareddy&education_level=Diploma%20%2F%20Polytechnic")
    assert rr_res.status_code == 200
    assert any(c["slug"] == "s-g-m-government-polytechnic-abdullapurmet" for c in rr_res.get_json()["colleges"])

    # 2. Specific known inaccuracies corrected across institutions & discontinued record removed
    with app.app_context():
        colleges = College.query.all()
        assert len(colleges) == len({c.slug for c in colleges}) == len({c.name for c in colleges})
        for col in colleges:
            lowered = [x.strip().lower() for x in (col.courses_json or [])]
            assert len(lowered) == len(set(lowered)), f"Duplicate branches in {col.slug}"

        discontinued = College.query.filter_by(
            slug="vnr-vignana-jyothi-institute-polytechnic-second-shift-hyderabad"
        ).first()
        assert discontinued is None

    # API detail strictly matches DB record and corrected courses
    jngp = client.get("/api/colleges/j-n-government-polytechnic-ramanthapur").get_json()["college"]
    assert not any("cse" in x.lower() for x in jngp["courses"])
    assert any("metallurgical" in x.lower() for x in jngp["courses"])

    omc = client.get("/api/colleges/osmania-medical-college-koti").get_json()["college"]
    assert not any("bpt" in x.lower() for x in omc["courses"])

    pendekanti = client.get("/api/colleges/pendekanti-law-college-chikkadpally").get_json()["college"]
    assert not any("bba llb" in x.lower() for x in pendekanti["courses"])

    # 3. Unverified records exist honestly internally and are never presented as verified
    unv_res = client.get("/api/colleges/government-junior-college-aliya-hyderabad")
    assert unv_res.status_code == 200
    unv = unv_res.get_json()["college"]
    assert unv["verification_status"] == "unverified"

    page_html = client.get("/colleges").data.decode("utf-8")
    assert "Institutional Reference" in page_html
    assert "badge-warning" not in page_html
    assert 'id="colleges-pagination"' in page_html

    unv_page_html = client.get("/colleges?verification_status=unverified").data.decode("utf-8")
    assert "Unverified Record" in unv_page_html
    assert "Verification pending" in unv_page_html
    assert "badge-warning" not in unv_page_html
    assert "Verified: 2026" not in unv_page_html


def test_unified_shell_pagination_and_cache_isolation(app, client):
    from sqlalchemy import event
    from app.extensions import db
    from app.models.career import Career
    from app.models.college import College

    with app.app_context():
        user_a = create_user("StudentAlpha", "alpha@example.com", "Password123!")
        user_b = create_user("StudentBeta", "beta@example.com", "Password123!")
        col_id = College.query.first().id
        car_id = Career.query.first().id

    # User A logs in, saves items, warms reference cache
    login_user_client(client, "alpha@example.com", "Password123!")
    dash_html = client.get("/dashboard").data.decode("utf-8")
    assert 'id="pm-sidebar"' not in dash_html
    assert 'id="pm-top-progress"' in dash_html
    assert "Student Journey Progress" not in dash_html
    assert 'id="pm-profile-trigger"' in dash_html
    assert 'id="pm-profile-popover"' in dash_html
    assert "StudentAlpha" in dash_html
    assert "alpha@example.com" in dash_html
    assert client.get("/profile").status_code == 404

    # Saved Information deep-link tabs open requested tab server-side
    saved_col_page = client.get("/saved?tab=colleges").data.decode("utf-8")
    assert 'data-saved-tab="colleges"' in saved_col_page
    assert 'class="btn btn-secondary btn-sm saved-tab-btn is-active" data-saved-tab="colleges"' in saved_col_page
    assert 'class="saved-section " data-saved-section="colleges"' in saved_col_page
    assert 'class="saved-section is-hidden" data-saved-section="careers"' in saved_col_page

    # Fetch CSRF token & save college + career as User A
    csrf_page = client.get("/colleges").data.decode("utf-8")
    csrf = csrf_page.split('name="csrf-token" content="')[1].split('"')[0]
    assert client.post(f"/api/colleges/{col_id}/save", headers={"X-CSRFToken": csrf}).get_json()["saved"] is True
    assert client.post(f"/api/careers/{car_id}/save", headers={"X-CSRFToken": csrf}).get_json()["saved"] is True

    # Logout and sign in as User B — warm cache MUST NOT leak User A's saved items or dashboard progress
    client.post("/logout", data={"csrf_token": csrf}, follow_redirects=False)
    login_user_client(client, "beta@example.com", "Password123!")

    b_col_res = client.get("/api/colleges/search?page=1&per_page=10").get_json()
    assert len(b_col_res["colleges"]) == 10
    assert b_col_res["pagination"]["total"] >= 150
    assert all(not c["is_saved"] for c in b_col_res["colleges"])

    b_sch_res = client.get("/api/scholarships/all?page=1&per_page=10").get_json()
    assert len(b_sch_res["scholarships"]) == 10
    assert b_sch_res["pagination"]["total"] >= 50
    assert all(not s["is_saved"] for s in b_sch_res["scholarships"])

    b_saved_html = client.get("/saved").data.decode("utf-8")
    assert 'data-saved-count="colleges">0</span>' in b_saved_html
    assert 'data-saved-count="scholarships">0</span>' in b_saved_html
    assert 'data-saved-count="careers">0</span>' in b_saved_html

    # Warm-cache query budgets across routes (no N+1 regressions)
    queries: list[str] = []
    with app.app_context():
        event.listen(db.engine, "before_cursor_execute", lambda c, cu, s, p, ctx, ex: queries.append(s))
        client.get("/explore")
        queries.clear()
        client.get("/explore")
        assert len(queries) == 0

        queries.clear()
        client.get("/colleges")
        assert len(queries) <= 1

        queries.clear()
        client.get("/dashboard")
        assert len(queries) == 0

        queries.clear()
        client.get("/account-settings")
        assert len(queries) <= 3

        queries.clear()
        client.get("/saved")
        assert len(queries) <= 5
