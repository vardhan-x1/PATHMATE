"""Cached public reference data loaders (zero user-specific state)."""

from __future__ import annotations

from types import SimpleNamespace

from sqlalchemy import func
from sqlalchemy.orm import joinedload, load_only

from app.extensions import db
from app.models.career import Career
from app.models.college import College
from app.models.scholarship import Scholarship
from app.models.sector import Sector
from app.services.cache_service import get_or_set

DASHBOARD_INTEREST_SLUGS = (
    "computer-science-it",
    "healthcare-medicine",
    "art-design",
    "civil-engineering-construction",
    "business-management",
    "science-research",
)


def get_public_counts() -> dict[str, int]:
    """Return cached counts of public catalog tables using a single scalar lookup."""

    def _load() -> dict[str, int]:
        row = db.session.query(
            db.session.query(func.count(Sector.id)).scalar_subquery(),
            db.session.query(func.count(Career.id)).scalar_subquery(),
            db.session.query(func.count(College.id)).scalar_subquery(),
            db.session.query(func.count(Scholarship.id)).scalar_subquery(),
        ).one()
        return {
            "sectors": int(row[0] or 0),
            "careers": int(row[1] or 0),
            "colleges": int(row[2] or 0),
            "scholarships": int(row[3] or 0),
        }

    return get_or_set("public:counts", _load)


def get_dashboard_reference() -> dict:
    """Return detached cached dashboard sectors and featured careers."""

    def _load() -> dict:
        sectors = (
            Sector.query.options(
                load_only(
                    Sector.id,
                    Sector.name,
                    Sector.slug,
                    Sector.icon,
                    Sector.short_description,
                    Sector.overall_rating,
                    Sector.future_demand_rating,
                    Sector.automation_exposure_rating,
                )
            )
            .filter(Sector.slug.in_(DASHBOARD_INTEREST_SLUGS))
            .all()
        )
        sectors_by_slug = {
            s.slug: SimpleNamespace(
                id=s.id,
                name=s.name,
                slug=s.slug,
                icon=s.icon,
                short_description=s.short_description,
                overall_rating=s.overall_rating,
                future_demand_rating=s.future_demand_rating,
                automation_exposure_rating=s.automation_exposure_rating,
            )
            for s in sectors
        }
        interest_sectors = [
            sectors_by_slug[slug]
            for slug in DASHBOARD_INTEREST_SLUGS
            if slug in sectors_by_slug
        ]
        if len(interest_sectors) < 6:
            fallback = (
                Sector.query.options(
                    load_only(
                        Sector.id,
                        Sector.name,
                        Sector.slug,
                        Sector.icon,
                        Sector.short_description,
                        Sector.overall_rating,
                        Sector.future_demand_rating,
                        Sector.automation_exposure_rating,
                    )
                )
                .order_by(Sector.id.asc())
                .limit(6)
                .all()
            )
            interest_sectors = [
                SimpleNamespace(
                    id=s.id,
                    name=s.name,
                    slug=s.slug,
                    icon=s.icon,
                    short_description=s.short_description,
                    overall_rating=s.overall_rating,
                    future_demand_rating=s.future_demand_rating,
                    automation_exposure_rating=s.automation_exposure_rating,
                )
                for s in fallback
            ]

        careers_q = (
            Career.query.options(
                joinedload(Career.sector).load_only(Sector.id, Sector.name, Sector.slug),
                load_only(
                    Career.id,
                    Career.sector_id,
                    Career.title,
                    Career.slug,
                    Career.description,
                    Career.entry_salary_min,
                    Career.entry_salary_max,
                    Career.mid_salary_min,
                    Career.mid_salary_max,
                    Career.overall_rating,
                    Career.future_demand_rating,
                    Career.stress_level,
                    Career.is_featured,
                ),
            )
            .filter_by(is_featured=True)
            .order_by(Career.overall_rating.desc(), Career.title.asc())
            .limit(6)
            .all()
        )
        if len(careers_q) < 6:
            careers_q = (
                Career.query.options(
                    joinedload(Career.sector).load_only(Sector.id, Sector.name, Sector.slug),
                    load_only(
                        Career.id,
                        Career.sector_id,
                        Career.title,
                        Career.slug,
                        Career.description,
                        Career.entry_salary_min,
                        Career.entry_salary_max,
                        Career.mid_salary_min,
                        Career.mid_salary_max,
                        Career.overall_rating,
                        Career.future_demand_rating,
                        Career.stress_level,
                        Career.is_featured,
                    ),
                )
                .order_by(Career.overall_rating.desc(), Career.title.asc())
                .limit(6)
                .all()
            )

        featured_careers = [
            SimpleNamespace(
                id=c.id,
                title=c.title,
                slug=c.slug,
                description=c.description,
                entry_salary_min=c.entry_salary_min,
                entry_salary_max=c.entry_salary_max,
                mid_salary_min=c.mid_salary_min,
                mid_salary_max=c.mid_salary_max,
                overall_rating=c.overall_rating,
                future_demand_rating=c.future_demand_rating,
                stress_level=c.stress_level,
                sector=SimpleNamespace(
                    id=c.sector.id, name=c.sector.name, slug=c.sector.slug
                )
                if c.sector
                else None,
            )
            for c in careers_q
        ]

        return {
            "interest_sectors": interest_sectors,
            "featured_careers": featured_careers,
        }

    return get_or_set("public:dashboard_ref", _load)


def get_explore_sectors_with_counts() -> list[SimpleNamespace]:
    """Return all sectors alongside pre-aggregated career counts (fixes N+1 queries)."""

    def _load() -> list[SimpleNamespace]:
        rows = (
            db.session.query(
                Sector.id,
                Sector.name,
                Sector.slug,
                Sector.icon,
                Sector.short_description,
                Sector.overall_rating,
                Sector.future_demand_rating,
                Sector.automation_exposure_rating,
                func.count(Career.id).label("career_count"),
            )
            .outerjoin(Career, Career.sector_id == Sector.id)
            .group_by(Sector.id)
            .order_by(Sector.id.asc())
            .all()
        )
        return [
            SimpleNamespace(
                id=r.id,
                name=r.name,
                slug=r.slug,
                icon=r.icon,
                short_description=r.short_description,
                overall_rating=r.overall_rating,
                future_demand_rating=r.future_demand_rating,
                automation_exposure_rating=r.automation_exposure_rating,
                career_count=int(r.career_count or 0),
            )
            for r in rows
        ]

    return get_or_set("public:explore_sectors", _load)


def get_orbit_reference_catalog() -> dict:
    """Return cached compact public reference tuples for zero-query Orbit AI grounding."""

    def _load() -> dict:
        sectors = [
            {
                "name": s.name,
                "short_description": s.short_description,
                "overall_rating": s.overall_rating,
                "future_demand_rating": s.future_demand_rating,
                "search": f"{s.name} {s.short_description}".lower(),
            }
            for s in Sector.query.options(
                load_only(
                    Sector.id,
                    Sector.name,
                    Sector.short_description,
                    Sector.overall_rating,
                    Sector.future_demand_rating,
                )
            )
            .order_by(Sector.id.asc())
            .all()
        ]

        careers = [
            {
                "title": c.title,
                "sector_name": c.sector.name if c.sector else "",
                "entry_salary_min": c.entry_salary_min,
                "entry_salary_max": c.entry_salary_max,
                "mid_salary_min": c.mid_salary_min,
                "mid_salary_max": c.mid_salary_max,
                "education_requirements": c.education_requirements,
                "skills": list((c.skills_json or [])[:5]),
                "search": f"{c.title} {c.description}".lower(),
            }
            for c in Career.query.options(
                joinedload(Career.sector).load_only(Sector.id, Sector.name),
                load_only(
                    Career.id,
                    Career.sector_id,
                    Career.title,
                    Career.description,
                    Career.entry_salary_min,
                    Career.entry_salary_max,
                    Career.mid_salary_min,
                    Career.mid_salary_max,
                    Career.education_requirements,
                    Career.skills_json,
                ),
            ).all()
        ]

        colleges = [
            {
                "name": col.name,
                "location": col.location,
                "college_type": col.college_type,
                "courses": list(col.courses_json or []),
                "verification_status": col.verification_status,
                "annual_fee_min": col.annual_fee_min,
                "annual_fee_max": col.annual_fee_max,
                "search": f"{col.name} {col.city}".lower(),
            }
            for col in College.query.options(
                load_only(
                    College.id,
                    College.name,
                    College.city,
                    College.location,
                    College.college_type,
                    College.courses_json,
                    College.verification_status,
                    College.annual_fee_min,
                    College.annual_fee_max,
                )
            ).all()
        ]

        scholarships = [
            {
                "name": sch.name,
                "provider": sch.provider,
                "award_summary": sch.award_summary,
                "official_application_url": sch.official_application_url,
                "search": sch.name.lower(),
            }
            for sch in Scholarship.query.options(
                load_only(
                    Scholarship.id,
                    Scholarship.name,
                    Scholarship.provider,
                    Scholarship.award_summary,
                    Scholarship.official_application_url,
                )
            ).all()
        ]

        return {
            "sector_names": [s["name"] for s in sectors],
            "sectors": sectors,
            "careers": careers,
            "colleges": colleges,
            "scholarships": scholarships,
        }

    return get_or_set("public:orbit_catalog", _load)
