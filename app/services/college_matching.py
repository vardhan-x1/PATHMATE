"""Deterministic college filtering and ranking engine."""

from __future__ import annotations

import math

from app.extensions import db
from app.models.career import Career
from app.models.college import College, infer_education_levels
from app.models.sector import Sector
from app.services.cache_service import get_or_set

COLLEGE_EDUCATION_LEVELS = [
    "Intermediate (10+2)",
    "Diploma / Polytechnic",
    "Undergraduate",
    "Postgraduate",
]


def get_college_filter_options() -> dict:
    """Return filter dropdown options sourced directly from database records (cached)."""

    def _load() -> dict:
        col_rows = (
            db.session.query(College.state, College.college_type, College.courses_json)
            .all()
        )
        careers = (
            db.session.query(Career.slug, Career.title)
            .order_by(Career.title.asc())
            .all()
        )
        sectors = (
            db.session.query(Sector.slug, Sector.name)
            .order_by(Sector.name.asc())
            .all()
        )

        states = sorted({row[0] for row in col_rows if row[0]})
        college_types = sorted({row[1] for row in col_rows if row[1]})
        course_map: dict[str, str] = {}
        for row in col_rows:
            for raw_course in (row[2] or []):
                cleaned = raw_course.strip() if isinstance(raw_course, str) else ""
                if cleaned:
                    course_map.setdefault(cleaned.lower(), cleaned)
        courses = sorted(course_map.values(), key=lambda c: c.lower())
        career_options = [(row[0], row[1]) for row in careers]
        sector_options = [(row[0], row[1]) for row in sectors]

        return {
            "states": states,
            "college_types": college_types,
            "courses": courses,
            "career_options": career_options,
            "sector_options": sector_options,
            "education_levels": COLLEGE_EDUCATION_LEVELS,
        }

    return get_or_set("public:college_filter_options", _load)


def _get_career_sector_map() -> dict[str, str]:
    """Return cached career_slug -> sector_slug mapping."""

    def _load() -> dict[str, str]:
        rows = (
            db.session.query(Career.slug, Sector.slug)
            .join(Sector, Career.sector_id == Sector.id)
            .all()
        )
        return {c_slug.lower(): s_slug.lower() for c_slug, s_slug in rows}

    return get_or_set("public:career_sector_map", _load)


def _build_college_search_blob(d: dict) -> str:
    parts = [
        d.get("name", ""),
        d.get("city", ""),
        d.get("location", ""),
        d.get("state", ""),
        d.get("college_type", ""),
        d.get("description", ""),
        d.get("admission_requirements", ""),
        " ".join(d.get("courses") or []),
        " ".join(d.get("education_levels") or []),
        " ".join(d.get("career_paths") or []),
    ]
    # Add short acronym (e.g. sgm, iith) matching frontend behavior
    acronym = "".join(
        w[0]
        for w in d.get("name", "").replace("&", " ").replace("-", " ").split()
        if w and w[0].isalnum()
    ).lower()
    if len(acronym) >= 2:
        parts.append(acronym)
    return " ".join(parts).lower()


def get_public_colleges_catalog() -> list[dict]:
    """Return cached list of public college dicts with precomputed filter tokens."""

    def _load() -> list[dict]:
        colleges = College.query.order_by(College.rating.desc(), College.name.asc()).all()
        catalog: list[dict] = []
        for col in colleges:
            d = col.to_dict(is_saved=False)
            d["_state_l"] = (col.state or "").lower()
            d["_city_l"] = (col.city or "").lower()
            d["_loc_l"] = (col.location or "").lower()
            d["_type_l"] = (col.college_type or "").lower()
            d["_status_l"] = (col.verification_status or "").lower()
            d["_edu_l"] = [lvl.lower() for lvl in d["education_levels"]]
            d["_courses_l"] = [c.lower() for c in d["courses"]]
            d["_paths_l"] = [p.lower() for p in d["career_paths"]]
            d["search_blob"] = _build_college_search_blob(d)
            catalog.append(d)
        return catalog

    return get_or_set("public:colleges_catalog", _load)


DISTRICT_CITY_ALIASES: dict[str, tuple[str, ...]] = {
    "bengaluru urban": ("bengaluru", "bangalore"),
    "dakshina kannada": ("mangaluru", "mangalore"),
    "udupi": ("manipal", "udupi"),
    "ntr": ("vijayawada",),
    "visakhapatnam": ("visakhapatnam", "vizag"),
    "mumbai city": ("mumbai",),
    "mumbai suburban": ("mumbai",),
    "new delhi": ("new delhi", "delhi"),
    "central delhi": ("new delhi", "delhi"),
    "south delhi": ("new delhi", "delhi"),
    "south west delhi": ("new delhi", "dwarka"),
    "east delhi": ("new delhi", "delhi"),
    "north delhi": ("new delhi", "delhi"),
    "west delhi": ("new delhi", "delhi"),
    "rangareddy": ("ranga reddy", "abdullapurmet", "ibrahimpatnam", "shamshabad"),
    "medchal-malkajgiri": ("ghatkesar", "medchal", "malkajgiri", "alwal", "uppal", "shamirpet", "bachupally"),
    "khammam": ("khammam", "madhira"),
    "sangareddy": ("sangareddy", "patancheru"),
    "yadadri bhuvanagiri": ("bibinagar", "bhuvanagiri"),
    "hanumakonda": ("warangal", "hanumakonda", "kazipet"),
    "kanpur nagar": ("kanpur",),
    "paschim medinipur": ("kharagpur", "medinipur"),
    "nadia": ("mohanpur", "kalyani", "nadia"),
    "haridwar": ("roorkee", "haridwar"),
    "udham singh nagar": ("pantnagar", "rudrapur"),
    "jhunjhunu": ("pilani", "jhunjhunu"),
    "gautam buddh nagar": ("noida", "greater noida"),
    "khordha": ("bhubaneswar",),
    "kamrup metropolitan": ("guwahati",),
    "thiruvallur": ("chennai", "avadi", "tiruvallur"),
    "chengalpattu": ("chennai", "chengalpattu", "kattankulathur"),
    "imphal east": ("imphal",),
    "imphal west": ("imphal",),
    "ahilyanagar (ahmednagar)": ("ahmednagar", "ahilyanagar"),
    "chhatrapati sambhajinagar": ("aurangabad", "chhatrapati sambhajinagar"),
}


def _city_matches_college_text(city_q: str, city_text: str, loc_text: str) -> bool:
    if city_q in city_text or city_q in loc_text:
        return True
    for term in DISTRICT_CITY_ALIASES.get(city_q, ()):
        if term in city_text or term in loc_text:
            return True
    return False


def _matches_text_query(haystack: str, query_tokens: list[str]) -> bool:
    for tok in query_tokens:
        if tok not in haystack:
            return False
    return True


def paginate_list(items: list[dict], page: int = 1, per_page: int = 24) -> tuple[list[dict], dict]:
    """Slice list cleanly and return pagination metadata."""
    total = len(items)
    safe_per_page = max(1, min(per_page, 100))
    total_pages = max(1, math.ceil(total / safe_per_page))
    safe_page = max(1, min(page, total_pages))
    start = (safe_page - 1) * safe_per_page
    end = start + safe_per_page
    return items[start:end], {
        "total": total,
        "page": safe_page,
        "per_page": safe_per_page,
        "total_pages": total_pages,
        "has_prev": safe_page > 1,
        "has_next": safe_page < total_pages,
    }


def _parse_budget(budget_str: str) -> tuple[int | None, int | None]:
    raw = (budget_str or "").strip()
    if not raw:
        return None, None
    if raw.endswith("+"):
        try:
            return int(raw[:-1]), None
        except ValueError:
            return None, None
    if "-" in raw:
        parts = raw.split("-", 1)
        try:
            return int(parts[0]), int(parts[1])
        except ValueError:
            return None, None
    return None, None


def search_colleges(filters: dict) -> list[dict]:
    """Deterministically filter and rank colleges against user criteria."""
    edu_level_q = (filters.get("education_level") or "").strip().lower()
    sector_q = (filters.get("sector") or "").strip().lower()
    career_slug = (filters.get("career") or "").strip().lower()
    course_q = (filters.get("course") or "").strip().lower()
    state_q = (filters.get("state") or "").strip().lower()
    city_q = (filters.get("city") or "").strip().lower()
    type_q = (filters.get("college_type") or "").strip().lower()
    status_q = (filters.get("verification_status") or "").strip().lower()
    raw_q = (filters.get("q") or "").strip().lower()
    query_tokens = [tok for tok in raw_q.split() if tok]
    budget_min, budget_max = _parse_budget(filters.get("budget") or "")
    try:
        min_rating = float(filters.get("min_rating") or 0)
        if not math.isfinite(min_rating) or min_rating < 0:
            min_rating = 0.0
    except (TypeError, ValueError):
        min_rating = 0.0

    sector_slug_for_career = _get_career_sector_map().get(career_slug, "") if career_slug else ""

    colleges = get_public_colleges_catalog()
    matched: list[tuple[float, dict]] = []

    for col in colleges:
        if state_q and col["_state_l"] != state_q:
            continue
        if city_q and not _city_matches_college_text(city_q, col["_city_l"], col["_loc_l"]):
            continue
        if type_q and col["_type_l"] != type_q:
            continue
        if status_q and col["_status_l"] != status_q:
            continue
        if min_rating and col["rating"] < min_rating:
            continue
        if budget_max is not None and col["annual_fee_min"] > budget_max:
            continue
        if budget_min is not None and col["annual_fee_max"] < budget_min:
            continue
        if edu_level_q and edu_level_q not in col["_edu_l"]:
            continue
        if course_q and not any(course_q in c for c in col["_courses_l"]):
            continue
        if sector_q and sector_q not in col["_paths_l"]:
            continue
        if query_tokens and not _matches_text_query(col["search_blob"], query_tokens):
            continue

        relevance_bonus = 0.0
        if career_slug:
            direct_match = any(career_slug == p or career_slug in p for p in col["_paths_l"])
            sector_match = bool(
                sector_slug_for_career
                and any(sector_slug_for_career == p for p in col["_paths_l"])
            )
            if not direct_match and not sector_match:
                continue
            relevance_bonus += 2.0 if direct_match else 1.0

        if course_q and any(course_q == c for c in col["_courses_l"]):
            relevance_bonus += 0.5

        rank_score = relevance_bonus + (col["rating"] / 5.0)
        matched.append((rank_score, col))

    matched.sort(key=lambda pair: (-pair[0], pair[1]["annual_fee_min"], pair[1]["name"]))
    return [{k: v for k, v in col.items() if not k.startswith("_")} for _, col in matched]
