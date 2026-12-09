"""Deterministic weighted sector matching engine for the Interest Questionnaire."""

from __future__ import annotations

from app.extensions import clean_str, db
from app.models.sector import Sector
from app.models.user import InterestQuestionnaire, UserProfile, utcnow

QUESTIONNAIRE_OPTIONS = {
    "education_levels": [
        "Class 10 / Secondary",
        "Class 12 / Higher Secondary",
        "Diploma / Polytechnic",
        "Undergraduate (Pursuing / Completed)",
        "Postgraduate",
    ],
    "subjects": [
        "Computer Science",
        "Mathematics",
        "Physics",
        "Chemistry",
        "Biology",
        "Economics & Commerce",
        "Business Studies",
        "Fine Arts & Design",
        "Civics, History & Law",
        "Environmental Science & Agriculture",
        "Media & Communication",
        "Physical Education & Sports",
        "Political Science & Public Policy",
    ],
    "interests": [
        "Computers",
        "Saving people",
        "Art",
        "Building structures",
        "Business",
        "Research",
        "Mathematics",
        "Science",
        "Technology",
        "Media & Storytelling",
        "Aviation & Space",
        "Sports & Fitness",
        "Public Service & Governance",
        "Others",
    ],
    "work_hours": [
        "8 hours",
        "12 hours",
        "Flexible hours",
        "Emergency/on-call work acceptable",
    ],
    "stress_levels": ["Low", "Moderate", "High"],
    "work_environments": [
        "Office",
        "Hospital",
        "Laboratory",
        "Remote",
        "Outdoor",
        "Construction site",
        "Studio / Media",
        "Sports Field / Academy",
        "Airfield / Flight Ops",
        "Flexible",
    ],
    "salary_ranges": [
        "₹3–6 LPA (Entry Preference)",
        "₹6–10 LPA (Growth Preference)",
        "₹10–18 LPA (High Growth Preference)",
        "₹18+ LPA (Long-Term Target Preference)",
    ],
}


def _clean_str_list(raw: object) -> list[str]:
    if not isinstance(raw, list):
        return []
    return [s.strip() for s in raw if isinstance(s, str) and s.strip()]


def validate_questionnaire_payload(payload: dict) -> tuple[bool, str, dict]:
    """Validate and normalize raw questionnaire inputs."""
    if not isinstance(payload, dict):
        return False, "Invalid questionnaire payload.", {}

    edu_level = clean_str(payload.get("education_level"), max_length=100)
    qualification = clean_str(payload.get("current_qualification"), max_length=150)
    preferred_subjects = _clean_str_list(payload.get("preferred_subjects"))
    favorite_subject = clean_str(payload.get("favorite_subject"), max_length=100)
    interests = _clean_str_list(payload.get("interests"))
    work_hours = _clean_str_list(payload.get("work_hours"))
    stress_tolerance = clean_str(payload.get("stress_tolerance"), max_length=32)
    work_environments = _clean_str_list(payload.get("work_environments"))
    salary_expectations = _clean_str_list(payload.get("salary_expectations"))

    if not edu_level:
        return False, "Please select your current education level.", {}
    if not qualification:
        return False, "Please enter your current qualification or stream.", {}
    if not interests:
        return False, "Please select at least one area of interest.", {}
    if not work_hours:
        return False, "Please select at least one preferred working-hours option.", {}
    if stress_tolerance not in QUESTIONNAIRE_OPTIONS["stress_levels"]:
        return False, "Please select your stress tolerance level.", {}
    if not work_environments:
        return False, "Please select at least one preferred work environment.", {}

    normalized = {
        "education_level": edu_level,
        "current_qualification": qualification,
        "preferred_subjects": preferred_subjects,
        "favorite_subject": favorite_subject,
        "interests": interests,
        "work_hours": work_hours,
        "stress_tolerance": stress_tolerance,
        "work_environments": work_environments,
        "salary_expectations": salary_expectations,
    }
    return True, "", normalized


def _overlap_ratio(user_items: list[str], sector_items: list[str]) -> tuple[float, list[str]]:
    if not user_items or not sector_items:
        return 0.0, []
    sector_map = {item.lower(): item for item in sector_items}
    matched = [sector_map[u.lower()] for u in user_items if u.lower() in sector_map]
    # Score rewards matched items proportional to user selections (capped at 1.0)
    ratio = min(1.0, len(matched) / max(1, min(len(user_items), 3)))
    return ratio, matched


def compute_sector_matches(responses: dict, sectors: list[Sector] | None = None) -> list[dict]:
    """Deterministically evaluate and normalize sector match scores (0..100)."""
    all_sectors = sectors if sectors is not None else Sector.query.order_by(Sector.id.asc()).all()
    if not all_sectors:
        return []

    user_interests = responses.get("interests") or []
    user_subjects = list(responses.get("preferred_subjects") or [])
    fav_subject = responses.get("favorite_subject") or ""
    if fav_subject and fav_subject not in user_subjects:
        user_subjects.append(fav_subject)
    user_hours = responses.get("work_hours") or []
    user_stress = responses.get("stress_tolerance") or "Moderate"
    user_envs = responses.get("work_environments") or []
    user_salaries = responses.get("salary_expectations") or []

    scored_results: list[dict] = []

    for sector in all_sectors:
        profile = sector.matching_profile_json or {}
        reasons: list[str] = []

        # 1. Core Interests (Weight: 42)
        interest_ratio, matched_interests = _overlap_ratio(
            user_interests, profile.get("interests") or []
        )
        interest_pts = interest_ratio * 42.0
        if matched_interests:
            reasons.append(f"Matches your interest in {', '.join(matched_interests[:3])}")

        # 2. Subjects (Weight: 23 + 3 favorite bonus)
        subj_ratio, matched_subjects = _overlap_ratio(
            user_subjects, profile.get("subjects") or []
        )
        subject_pts = subj_ratio * 23.0
        if fav_subject and any(
            fav_subject.lower() == s.lower() for s in (profile.get("subjects") or [])
        ):
            subject_pts += 3.0
        if matched_subjects:
            reasons.append(f"Aligns with subjects: {', '.join(matched_subjects[:3])}")

        # 3. Work Environment (Weight: 14)
        env_ratio, matched_envs = _overlap_ratio(
            user_envs, profile.get("work_environments") or []
        )
        env_pts = env_ratio * 14.0
        if matched_envs:
            reasons.append(f"Supports preferred work environment ({', '.join(matched_envs[:2])})")

        # 4. Stress Tolerance (Weight: 9)
        sector_stress = profile.get("stress_levels") or ["Moderate"]
        if user_stress in sector_stress:
            stress_pts = 9.0
            reasons.append(f"Compatible with {user_stress.lower()} stress tolerance")
        elif user_stress == "High":
            stress_pts = 7.0
        elif user_stress == "Moderate" and "Low" in sector_stress:
            stress_pts = 6.0
        else:
            stress_pts = 2.0

        # 5. Working Hours (Weight: 6)
        hours_ratio, matched_hours = _overlap_ratio(
            user_hours, profile.get("work_hours") or []
        )
        hours_pts = hours_ratio * 6.0
        if matched_hours:
            reasons.append(f"Fits your {matched_hours[0]} schedule preference")

        # 6. Salary Preference Alignment (Weight: 3)
        salary_ratio, _ = _overlap_ratio(
            user_salaries, profile.get("salary_tiers") or []
        )
        salary_pts = salary_ratio * 3.0 if user_salaries else 2.0

        raw_score = interest_pts + subject_pts + env_pts + stress_pts + hours_pts + salary_pts
        normalized_score = max(0, min(100, int(round(raw_score))))

        if not reasons:
            reasons.append("General cross-disciplinary fit based on your baseline preferences")

        scored_results.append(
            {
                "sector_id": sector.id,
                "sector_name": sector.name,
                "sector_slug": sector.slug,
                "icon": sector.icon,
                "short_description": sector.short_description,
                "overall_rating": sector.overall_rating,
                "score": normalized_score,
                "reasons": reasons,
            }
        )

    scored_results.sort(
        key=lambda item: (-item["score"], -item["overall_rating"], item["sector_name"])
    )
    return scored_results


def evaluate_and_save_questionnaire(user, responses: dict) -> list[dict]:
    """Run deterministic matching and persist the submission for the user."""
    results = compute_sector_matches(responses)

    submission = InterestQuestionnaire(
        user_id=user.id,
        responses_json=responses,
        results_json=results,
        updated_at=utcnow(),
    )
    db.session.add(submission)

    if user.profile is None:
        user.profile = UserProfile(user_id=user.id)
    user.profile.education_level = responses.get("education_level")
    user.profile.current_course = responses.get("current_qualification")
    user.profile.interests_json = responses.get("interests") or []
    user.profile.updated_at = utcnow()

    db.session.commit()
    return results
