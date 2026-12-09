"""Deterministic scholarship eligibility matching engine."""

from __future__ import annotations

import math

from app.extensions import clean_str
from app.models.scholarship import Scholarship
from app.services.cache_service import get_or_set

SCHOLARSHIP_FORM_OPTIONS = {
    "education_levels": [
        "Class 10",
        "Class 11-12",
        "Diploma / Polytechnic",
        "Undergraduate",
        "Postgraduate",
        "PhD / Research",
    ],
    "states": [
        "All India",
        "Andhra Pradesh",
        "Assam",
        "Bihar",
        "Delhi",
        "Gujarat",
        "Karnataka",
        "Kerala",
        "Maharashtra",
        "Rajasthan",
        "Tamil Nadu",
        "Telangana",
        "Uttar Pradesh",
        "West Bengal",
    ],
    "assistance_types": [
        "Tuition fees",
        "Maintenance",
        "Books",
        "Accommodation",
        "General financial assistance",
    ],
}


def _course_matches(user_course: str, allowed_courses: list[str]) -> bool:
    if not allowed_courses or any(c.lower() == "all" for c in allowed_courses):
        return True
    uc = (user_course or "").strip().lower()
    if not uc:
        return False
    for allowed in allowed_courses:
        al = allowed.lower()
        if al in uc or uc in al:
            return True
        # Common engineering/science/medical aliases
        if al == "engineering" and any(
            k in uc for k in ("b.tech", "b.e", "cse", "ece", "eee", "mech", "civil", "diploma", "polytechnic")
        ):
            return True
        if al == "medical" and any(k in uc for k in ("mbbs", "bds", "nursing", "pharma", "bams")):
            return True
        if al == "science" and any(k in uc for k in ("b.sc", "m.sc", "mpc", "bipc", "science", "research")):
            return True
        if al == "architecture" and any(k in uc for k in ("b.arch", "m.arch", "b.plan", "m.plan", "architect", "planning")):
            return True
        if al == "media" and any(k in uc for k in ("journalism", "media", "communication", "film", "mfa", "mass comm")):
            return True
        if al == "aerospace" and any(k in uc for k in ("aerospace", "aeronautical", "avionics", "pilot", "aviation", "space")):
            return True
        if al == "sports" and any(k in uc for k in ("sports", "b.p.ed", "m.p.ed", "b.p.e.s", "physical education", "fitness", "coaching", "athlete")):
            return True
        if al == "public administration" and any(
            k in uc for k in ("upsc", "civil service", "public administration", "public policy", "political science", "mpp", "ias")
        ):
            return True
    return False


def get_public_scholarships_catalog() -> list[dict]:
    """Return cached public list of scholarship dicts with precomputed search tokens."""

    def _load() -> list[dict]:
        scholarships = Scholarship.query.order_by(Scholarship.name.asc()).all()
        catalog: list[dict] = []
        for sch in scholarships:
            d = sch.to_dict(is_saved=False)
            elig = d.get("eligibility") or {}
            parts = [
                d.get("name", ""),
                d.get("provider", ""),
                d.get("description", ""),
                d.get("award_summary", ""),
                d.get("deadline", ""),
                " ".join(d.get("education_levels") or []),
                " ".join(d.get("courses") or []),
                " ".join(elig.get("categories") or []),
                " ".join(elig.get("states") or []),
                " ".join(elig.get("college_types") or []),
                " ".join(elig.get("assistance_types") or []),
                elig.get("gender") or "",
                elig.get("application_frequency") or "",
                "pwd disability differently abled" if elig.get("disability_required") else "",
                f"min {elig.get('min_percentage')}% percentage merit" if elig.get("min_percentage") is not None else "",
                f"income limit {d.get('family_income_limit')}" if d.get("family_income_limit") is not None else "",
            ]
            d["search_blob"] = " ".join(parts).lower()
            catalog.append(d)
        return catalog

    return get_or_set("public:scholarships_catalog", _load)


def search_scholarships_catalog(query_text: str = "") -> list[dict]:
    """Return copy of cached scholarships filtered by optional multi-token search query."""
    catalog = get_public_scholarships_catalog()
    raw = (query_text or "").strip().lower()
    if not raw:
        return [dict(item) for item in catalog]
    tokens = [tok for tok in raw.split() if tok]
    return [
        dict(item)
        for item in catalog
        if all(tok in item["search_blob"] for tok in tokens)
    ]


def match_scholarships(payload: dict) -> list[dict]:
    """Deterministically evaluate potential scholarship eligibility with explanations."""
    if not isinstance(payload, dict):
        payload = {}

    edu_level = clean_str(payload.get("education_level"), max_length=100)
    course = clean_str(payload.get("current_course"), max_length=150)
    state = clean_str(payload.get("state"), max_length=100)
    college_type = clean_str(payload.get("college_type"), max_length=64)
    category = clean_str(payload.get("category"), max_length=64)
    gender = clean_str(payload.get("gender"), max_length=32)
    has_disability = bool(payload.get("has_disability") in (True, "true", "on", "1"))
    raw_assistance = payload.get("assistance_types")
    assistance_types = (
        [a.strip() for a in raw_assistance if isinstance(a, str) and a.strip()]
        if isinstance(raw_assistance, list)
        else []
    )

    try:
        raw_pct = payload.get("percentage")
        percentage = float(raw_pct) if raw_pct not in (None, "") else None
        if percentage is not None and (not math.isfinite(percentage) or percentage < 0 or percentage > 100):
            percentage = None
    except (TypeError, ValueError):
        percentage = None

    try:
        raw_income = payload.get("income_range")
        income_f = float(raw_income) if raw_income not in (None, "") else None
        income = int(income_f) if income_f is not None and math.isfinite(income_f) and income_f >= 0 else None
    except (TypeError, ValueError):
        income = None

    scholarships = get_public_scholarships_catalog()
    results: list[dict] = []

    for sch in scholarships:
        criteria = sch.get("eligibility") or {}
        matched_reasons: list[str] = []
        missing_info: list[str] = []
        disqualified = False

        # 1. Education level
        allowed_levels = [lvl.lower() for lvl in (sch.get("education_levels") or [])]
        if allowed_levels and "all" not in allowed_levels:
            if not edu_level:
                missing_info.append("Education level not provided")
            elif edu_level.lower() not in allowed_levels:
                disqualified = True
            else:
                matched_reasons.append(f"Open to {edu_level} students")
        elif edu_level:
            matched_reasons.append("Covers your education stage")

        # 2. Course match
        allowed_courses = sch.get("courses") or []
        if allowed_courses and not any(c.lower() == "all" for c in allowed_courses):
            if not course:
                missing_info.append("Current course/stream not provided")
            elif not _course_matches(course, allowed_courses):
                disqualified = True
            else:
                matched_reasons.append(f"Supports {course} / eligible stream")

        # 3. Minimum exam percentage
        min_pct = criteria.get("min_percentage")
        if min_pct is not None:
            if percentage is None:
                missing_info.append(f"Requires previous exam percentage confirmation (>= {min_pct}%)")
            elif percentage < float(min_pct):
                disqualified = True
            else:
                matched_reasons.append(f"Academic score ({percentage}%) meets >= {min_pct}% threshold")

        # 4. Family income ceiling
        income_limit = sch.get("family_income_limit")
        if income_limit is not None:
            if income is None:
                missing_info.append(f"Requires annual family income verification (<= ₹{income_limit:,})")
            elif income > income_limit:
                disqualified = True
            else:
                matched_reasons.append(f"Income range falls within ₹{income_limit:,} ceiling")

        # 5. State restriction
        allowed_states = [s.lower() for s in (criteria.get("states") or [])]
        if allowed_states and "all india" not in allowed_states:
            if not state or state.lower() == "all india":
                missing_info.append(f"State domicile verification needed ({', '.join(criteria.get('states', []))})")
            elif state.lower() not in allowed_states:
                disqualified = True
            else:
                matched_reasons.append(f"Available in {state}")

        # 6. College type
        allowed_col_types = [t.lower() for t in (criteria.get("college_types") or [])]
        if allowed_col_types:
            if not college_type:
                missing_info.append(f"Requires institution type confirmation ({', '.join(criteria.get('college_types', []))})")
            elif college_type.lower() not in allowed_col_types:
                disqualified = True
            else:
                matched_reasons.append(f"Valid for {college_type} institutions")

        # 7. Optional category / gender / disability criteria
        req_categories = [c.lower() for c in (criteria.get("categories") or [])]
        if req_categories and "all" not in req_categories:
            if not category:
                missing_info.append(f"Scheme targets {', '.join(criteria.get('categories', []))} category (not specified)")
            elif category.lower() not in req_categories:
                disqualified = True
            else:
                matched_reasons.append(f"Matches {category} category eligibility")

        req_gender = (criteria.get("gender") or "").strip().lower()
        if req_gender and req_gender != "all":
            if not gender:
                missing_info.append(f"Scheme is specific to {req_gender.title()} applicants (gender not specified)")
            elif gender.lower() != req_gender:
                disqualified = True
            else:
                matched_reasons.append(f"Matches {gender} applicant criteria")

        if criteria.get("disability_required"):
            if not has_disability:
                disqualified = True
            else:
                matched_reasons.append("Matches PwD / disability-specific scheme criteria")

        if disqualified:
            continue

        # 8. Assistance type bonus
        scheme_assistance = [a.lower() for a in (criteria.get("assistance_types") or [])]
        if assistance_types and scheme_assistance:
            overlap = [a for a in assistance_types if a.lower() in scheme_assistance]
            if overlap:
                matched_reasons.append(f"Covers requested assistance: {', '.join(overlap)}")

        base_score = 72 + min(20, len(matched_reasons) * 5) - (len(missing_info) * 10)
        match_score = max(25, min(98, base_score))

        eligibility_status = (
            "Potentially Eligible"
            if not missing_info
            else "Potential Match (Additional Verification Needed)"
        )

        item_dict = dict(sch)
        item_dict["match_score"] = match_score
        item_dict["eligibility_status"] = eligibility_status
        item_dict["matched_reasons"] = matched_reasons or ["Meets baseline criteria provided"]
        item_dict["missing_info"] = missing_info
        results.append(item_dict)

    results.sort(key=lambda x: (-x["match_score"], x["name"]))
    return results
