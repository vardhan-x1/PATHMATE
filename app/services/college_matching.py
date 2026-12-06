"""Deterministic college filtering and ranking engine."""

from __future__ import annotations

from app.models.career import Career
from app.models.college import College, infer_education_levels
from app.models.sector import Sector

COLLEGE_EDUCATION_LEVELS = [
    "Intermediate (10+2)",
    "Diploma / Polytechnic",
    "Undergraduate",
    "Postgraduate",
]


def get_college_filter_options() -> dict:
    """Return filter dropdown options sourced directly from database records."""
    colleges = College.query.all()
    careers = Career.query.order_by(Career.title.asc()).all()
    sectors = Sector.query.order_by(Sector.name.asc()).all()

    states = sorted({c.state for c in colleges if c.state})
    college_types = sorted({c.college_type for c in colleges if c.college_type})
    career_options = [(c.slug, c.title) for c in careers]
    sector_options = [(s.slug, s.name) for s in sectors]

    return {
        "states": states,
        "college_types": college_types,
        "career_options": career_options,
        "sector_options": sector_options,
        "education_levels": COLLEGE_EDUCATION_LEVELS,
    }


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
    "rangareddy": ("ranga reddy", "ibrahimpatnam", "shamshabad"),
    "medchal-malkajgiri": ("ghatkesar", "medchal", "malkajgiri"),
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


def _city_matches_college(city_q: str, college: College) -> bool:
    city_text = college.city.lower()
    loc_text = college.location.lower()
    if city_q in city_text or city_q in loc_text:
        return True
    for term in DISTRICT_CITY_ALIASES.get(city_q, ()):
        if term in city_text or term in loc_text:
            return True
    return False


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
    budget_min, budget_max = _parse_budget(filters.get("budget") or "")
    try:
        min_rating = float(filters.get("min_rating") or 0)
    except (TypeError, ValueError):
        min_rating = 0.0

    # Resolve parent sector slug if a specific career slug is selected
    sector_slug_for_career = ""
    if career_slug:
        career_obj = Career.query.filter_by(slug=career_slug).first()
        if career_obj and career_obj.sector:
            sector_slug_for_career = career_obj.sector.slug.lower()

    colleges = College.query.order_by(College.rating.desc(), College.name.asc()).all()
    matched: list[tuple[float, College]] = []

    for college in colleges:
        if state_q and college.state.lower() != state_q:
            continue
        if city_q and not _city_matches_college(city_q, college):
            continue
        if type_q and college.college_type.lower() != type_q:
            continue
        if min_rating and college.rating < min_rating:
            continue
        if budget_max is not None and college.annual_fee_min > budget_max:
            continue
        if budget_min is not None and college.annual_fee_max < budget_min:
            continue

        edu_levels_lower = [lvl.lower() for lvl in infer_education_levels(college.courses_json or [])]
        if edu_level_q and edu_level_q not in edu_levels_lower:
            continue

        courses_lower = [c.lower() for c in (college.courses_json or [])]
        if course_q and not any(course_q in c for c in courses_lower):
            continue

        paths_lower = [p.lower() for p in (college.career_paths_json or [])]
        if sector_q and sector_q not in paths_lower:
            continue

        relevance_bonus = 0.0
        if career_slug:
            direct_match = any(career_slug == p or career_slug in p for p in paths_lower)
            sector_match = bool(
                sector_slug_for_career
                and any(sector_slug_for_career == p for p in paths_lower)
            )
            if not direct_match and not sector_match:
                continue
            relevance_bonus += 2.0 if direct_match else 1.0

        if course_q and any(course_q == c for c in courses_lower):
            relevance_bonus += 0.5

        rank_score = relevance_bonus + (college.rating / 5.0)
        matched.append((rank_score, college))

    matched.sort(key=lambda pair: (-pair[0], pair[1].annual_fee_min, pair[1].name))
    return [col.to_dict() for _, col in matched]
