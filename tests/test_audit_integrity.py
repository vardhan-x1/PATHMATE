"""Website-wide icon uniqueness, all-sector rendering, and edge-case integrity tests."""

from __future__ import annotations

import re
from pathlib import Path

from app.icons import INTEREST_OPTION_ICONS, _ICON_PATHS
from app.models.sector import Sector
from app.services.interest_matching import QUESTIONNAIRE_OPTIONS
from tests.conftest import create_user, login_user_client


def test_all_template_and_seed_icons_exist_and_sector_icons_unique(app):
    """Every referenced icon must exist in _ICON_PATHS, and all 10 sectors + options must have unique icons."""
    templates_dir = Path(__file__).resolve().parent.parent / "app" / "templates"
    pattern = re.compile(r"icon\(\s*'([a-z0-9-]+)'")
    for tpl in templates_dir.rglob("*.html"):
        text = tpl.read_text(encoding="utf-8")
        for icon_name in pattern.findall(text):
            assert icon_name in _ICON_PATHS, f"Missing icon '{icon_name}' referenced in {tpl}"

    with app.app_context():
        sectors = Sector.query.all()
        sector_icons = [s.icon for s in sectors]
        assert len(sector_icons) == 10
        assert len(set(sector_icons)) == 10, "Each sector must have a unique SVG icon"
        for ico in sector_icons:
            assert ico in _ICON_PATHS

    interest_icons = [INTEREST_OPTION_ICONS[i] for i in QUESTIONNAIRE_OPTIONS["interests"]]
    assert len(set(interest_icons)) == len(QUESTIONNAIRE_OPTIONS["interests"])
    assert not (set(sector_icons) & set(interest_icons)), "Sector icons and questionnaire option icons must be distinct"


def test_all_10_sector_pages_render_and_edge_inputs_safe(app, client):
    with app.app_context():
        create_user()
        slugs = [s.slug for s in Sector.query.all()]

    csrf = login_user_client(client)

    for slug in slugs:
        resp = client.get(f"/sectors/{slug}")
        assert resp.status_code == 200

    # Safe handling of non-numeric conversation_id on clear
    bad_clear = client.post(
        "/api/orbit-ai/clear",
        json={"conversation_id": "not-an-int"},
        headers={"X-CSRFToken": csrf},
    )
    assert bad_clear.status_code == 400

    # Safe handling of malformed income_range / percentage on scholarship matcher
    bad_sch = client.post(
        "/api/scholarships/match",
        json={"income_range": "invalid", "percentage": "abc"},
        headers={"X-CSRFToken": csrf},
    )
    assert bad_sch.status_code == 200
    assert bad_sch.get_json()["ok"] is True
