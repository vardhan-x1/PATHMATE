"""Idempotent database seeder for PATHMATE sectors, careers, colleges, and scholarships."""

from __future__ import annotations

import json
from pathlib import Path

from app.extensions import db
from app.models.career import Career
from app.models.college import College
from app.models.saved_items import SavedCollege, SavedScholarship
from app.models.scholarship import Scholarship
from app.models.sector import Sector

SEED_DIR = Path(__file__).resolve().parent


def _load_json(filename: str) -> list[dict]:
    path = SEED_DIR / filename
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def seed_all() -> dict[str, int]:
    """Upsert sectors, careers, colleges, and scholarships without creating duplicates."""
    sectors_data = _load_json("sectors.json")
    careers_data = _load_json("careers.json")
    colleges_data = _load_json("colleges.json")
    scholarships_data = _load_json("scholarships.json")

    sector_by_slug: dict[str, Sector] = {}

    for item in sectors_data:
        sector = Sector.query.filter_by(slug=item["slug"]).first()
        if sector is None:
            sector = Sector(slug=item["slug"])
            db.session.add(sector)
        sector.name = item["name"]
        sector.icon = item["icon"]
        sector.short_description = item["short_description"]
        sector.description = item["description"]
        sector.future_opportunities = item["future_opportunities"]
        sector.skills_overview_json = item["skills_overview_json"]
        sector.matching_profile_json = item["matching_profile_json"]
        sector.future_demand_rating = float(item["future_demand_rating"])
        sector.automation_exposure_rating = float(item["automation_exposure_rating"])
        sector.opportunities_rating = float(item["opportunities_rating"])
        sector.stability_rating = float(item["stability_rating"])
        sector.overall_rating = float(item["overall_rating"])
        sector.source = item["source"]
        sector.verification_status = item.get("verification_status", "pathmate_estimate")
        sector.last_verified_at = item["last_verified_at"]
        db.session.flush()
        sector_by_slug[sector.slug] = sector

    for item in careers_data:
        sector = sector_by_slug.get(item["sector_slug"])
        if sector is None:
            continue
        career = Career.query.filter_by(slug=item["slug"]).first()
        if career is None:
            career = Career(slug=item["slug"])
            db.session.add(career)
        career.sector_id = sector.id
        career.title = item["title"]
        career.is_featured = bool(item.get("is_featured", False))
        career.description = item["description"]
        career.entry_salary_min = int(item["entry_salary_min"])
        career.entry_salary_max = int(item["entry_salary_max"])
        career.mid_salary_min = int(item["mid_salary_min"])
        career.mid_salary_max = int(item["mid_salary_max"])
        career.education_requirements = item["education_requirements"]
        career.skills_json = item["skills_json"]
        career.certifications_json = item["certifications_json"]
        career.roadmap_json = item["roadmap_json"]
        career.stress_level = item["stress_level"]
        career.work_timings = item["work_timings"]
        career.work_environment = item["work_environment"]
        career.future_demand_rating = float(item["future_demand_rating"])
        career.automation_exposure_rating = float(item["automation_exposure_rating"])
        career.overall_rating = float(item["overall_rating"])
        career.source = item["source"]
        career.verification_status = item.get("verification_status", "pathmate_estimate")
        career.last_verified_at = item["last_verified_at"]

    target_college_slugs = {item["slug"] for item in colleges_data}
    bookmarked_college_ids = {
        sc.college_id for sc in SavedCollege.query.with_entities(SavedCollege.college_id).all()
    }
    for existing_col in College.query.all():
        if existing_col.slug not in target_college_slugs and existing_col.id not in bookmarked_college_ids:
            db.session.delete(existing_col)
    db.session.flush()

    for item in colleges_data:
        college = College.query.filter(
            (College.slug == item["slug"]) | (College.name == item["name"])
        ).first()
        if college is None:
            college = College(slug=item["slug"])
            db.session.add(college)
        college.slug = item["slug"]
        college.name = item["name"]
        college.state = item["state"]
        college.city = item["city"]
        college.location = item["location"]
        college.courses_json = item["courses_json"]
        college.career_paths_json = item["career_paths_json"]
        college.annual_fee_min = int(item["annual_fee_min"])
        college.annual_fee_max = int(item["annual_fee_max"])
        college.college_type = item["college_type"]
        college.admission_requirements = item["admission_requirements"]
        college.description = item["description"]
        college.rating = float(item["rating"])
        college.official_website = item["official_website"]
        college.source = item["source"]
        college.verification_status = item.get("verification_status", "sample_development")
        college.last_verified_at = item["last_verified_at"]

    target_scholarship_slugs = {item["slug"] for item in scholarships_data}
    bookmarked_sch_ids = {
        ss.scholarship_id
        for ss in SavedScholarship.query.with_entities(SavedScholarship.scholarship_id).all()
    }
    for existing_sch in Scholarship.query.all():
        if existing_sch.slug not in target_scholarship_slugs and existing_sch.id not in bookmarked_sch_ids:
            db.session.delete(existing_sch)
    db.session.flush()

    for item in scholarships_data:
        sch = Scholarship.query.filter(
            (Scholarship.slug == item["slug"]) | (Scholarship.name == item["name"])
        ).first()
        if sch is None:
            sch = Scholarship(slug=item["slug"])
            db.session.add(sch)
        sch.slug = item["slug"]
        sch.name = item["name"]
        sch.provider = item["provider"]
        sch.description = item["description"]
        sch.education_levels_json = item["education_levels_json"]
        sch.courses_json = item["courses_json"]
        sch.eligibility_json = item["eligibility_json"]
        sch.family_income_limit = item.get("family_income_limit")
        sch.award_amount_min = item.get("award_amount_min")
        sch.award_amount_max = item.get("award_amount_max")
        sch.award_summary = item["award_summary"]
        sch.required_documents_json = item["required_documents_json"]
        sch.deadline = item["deadline"]
        sch.official_application_url = item["official_application_url"]
        sch.source = item["source"]
        sch.verification_status = item.get("verification_status", "portal_reference")
        sch.last_verified_at = item["last_verified_at"]

    db.session.commit()

    from app.services.cache_service import invalidate_reference_cache

    invalidate_reference_cache()

    return {
        "sectors": Sector.query.count(),
        "careers": Career.query.count(),
        "colleges": College.query.count(),
        "scholarships": Scholarship.query.count(),
    }


if __name__ == "__main__":
    from run import app

    with app.app_context():
        summary = seed_all()
        print("Seeded PATHMATE database:", summary)
