"""Deterministic scholarship eligibility matching engine."""

from __future__ import annotations

from app.models.scholarship import Scholarship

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


def match_scholarships(payload: dict) -> list[dict]:
    """Deterministically evaluate potential scholarship eligibility with explanations."""
    edu_level = (payload.get("education_level") or "").strip()
    course = (payload.get("current_course") or "").strip()
    state = (payload.get("state") or "").strip()
    college_type = (payload.get("college_type") or "").strip()
    category = (payload.get("category") or "").strip()
    gender = (payload.get("gender") or "").strip()
    has_disability = bool(payload.get("has_disability") in (True, "true", "on", "1"))
    assistance_types = [
        a.strip() for a in (payload.get("assistance_types") or []) if isinstance(a, str) and a.strip()
    ]

    try:
        percentage = float(payload.get("percentage")) if payload.get("percentage") not in (None, "") else None
    except (TypeError, ValueError):
        percentage = None

    try:
        raw_income = payload.get("income_range")
        income = int(float(raw_income)) if raw_income not in (None, "") else None
    except (TypeError, ValueError):
        income = None

    scholarships = Scholarship.query.order_by(Scholarship.name.asc()).all()
    results: list[dict] = []

    for sch in scholarships:
        criteria = sch.eligibility_json or {}
        matched_reasons: list[str] = []
        missing_info: list[str] = []
        disqualified = False

        # 1. Education level
        allowed_levels = [lvl.lower() for lvl in (sch.education_levels_json or [])]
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
        allowed_courses = sch.courses_json or []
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
        if sch.family_income_limit is not None:
            if income is None:
                missing_info.append(f"Requires annual family income verification (<= ₹{sch.family_income_limit:,})")
            elif income > sch.family_income_limit:
                disqualified = True
            else:
                matched_reasons.append(f"Income range falls within ₹{sch.family_income_limit:,} ceiling")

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

        item_dict = sch.to_dict()
        item_dict["match_score"] = match_score
        item_dict["eligibility_status"] = eligibility_status
        item_dict["matched_reasons"] = matched_reasons or ["Meets baseline criteria provided"]
        item_dict["missing_info"] = missing_info
        results.append(item_dict)

    results.sort(key=lambda x: (-x["match_score"], x["name"]))
    return results
