"""FAQ page route."""

from __future__ import annotations

from flask import Blueprint, render_template

faq_bp = Blueprint("faq", __name__)

FAQ_ITEMS = [
    {
        "question": "What is PATHMATE?",
        "answer": (
            "PATHMATE is a student-oriented career discovery and educational guidance platform. "
            "It combines a deterministic interest matching questionnaire, 10 career sectors with 150+ career paths, "
            "a structured college finder, a rule-based scholarship eligibility checker, and Orbit AI."
        ),
    },
    {
        "question": "How does career interest matching work?",
        "answer": (
            "PATHMATE uses a deterministic weighted scoring engine (not AI) that compares your selected education stage, "
            "preferred subjects, core interests, work-hour preferences, stress tolerance, preferred environments, and salary preferences "
            "against each sector's structured profile. Every match includes transparent reasons explaining why the sector ranked well."
        ),
    },
    {
        "question": "Are the career details, ratings, and salaries guaranteed?",
        "answer": (
            "No. All career ratings (future demand, automation exposure, overall 5-star assessment), stress levels, work timings, "
            "and Indian entry/mid-level salary figures shown on PATHMATE are indicative estimates for educational exploration. "
            "Actual compensation and hiring depend on skills, location, employer, and market conditions."
        ),
    },
    {
        "question": "How does Find College match institutions?",
        "answer": (
            "Find College filters institutions deterministically by career path, preferred course, state, city, college type, "
            "annual fee budget, and rating. Each record clearly displays its data source, verification status, and last verified date."
        ),
    },
    {
        "question": "Does PATHMATE guarantee scholarship eligibility or award scholarships?",
        "answer": (
            "No. PATHMATE does not award scholarships or confirm final eligibility. Our Scholarship Finder uses deterministic rule checks "
            "to highlight schemes you may potentially qualify for, along with any missing information and links to official portals such as "
            "the National Scholarship Portal (scholarships.gov.in)."
        ),
    },
    {
        "question": "What can I ask Orbit AI?",
        "answer": (
            "Orbit AI is strictly scoped to career guidance, career roadmaps, skills, certifications, study plans, college planning, "
            "scholarships, and interview preparation. Off-topic requests are politely declined, and Orbit AI is instructed not to fabricate "
            "verified rankings, deadlines, or salary guarantees."
        ),
    },
    {
        "question": "How does PATHMATE protect my account security and data privacy?",
        "answer": (
            "Passwords and email OTPs are stored strictly as cryptographic hashes, never plaintext. All forms and API actions are protected "
            "with CSRF tokens, rate limiting, and authenticated session guards. Your saved careers, colleges, scholarships, and Orbit AI "
            "sessions remain private to your account."
        ),
    },
]


@faq_bp.route("/faq")
def index():
    """Render the dedicated FAQ page."""
    return render_template("faq/faq.html", faqs=FAQ_ITEMS)
