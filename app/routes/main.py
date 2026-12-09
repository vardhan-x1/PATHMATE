"""Public main routes for PATHMATE."""

from __future__ import annotations

from flask import Blueprint, jsonify, redirect, render_template, url_for
from flask_login import current_user

from app.services.reference_data import get_public_counts

main_bp = Blueprint("main", __name__)

FAQ_CATEGORIES = [
    {
        "slug": "general",
        "title": "1. GENERAL",
        "label": "General",
        "icon": "layers",
        "questions": [
            {
                "num": "Q1",
                "question": "What is PATHMATE?",
                "answer": (
                    "PATHMATE is an all-in-one career guidance platform designed to help students "
                    "discover career opportunities, explore colleges, find scholarships, and plan "
                    "their academic future."
                ),
            },
            {
                "num": "Q2",
                "question": "Who can use PATHMATE?",
                "answer": (
                    "PATHMATE is designed for school students, diploma students, undergraduate "
                    "students, and anyone looking for guidance in their education and career journey."
                ),
            },
            {
                "num": "Q3",
                "question": "Is PATHMATE free to use?",
                "answer": (
                    "PATHMATE aims to make career guidance and educational resources accessible "
                    "to students. Available features can be explored directly on the platform."
                ),
            },
            {
                "num": "Q4",
                "question": "Why should I use PATHMATE?",
                "answer": (
                    "PATHMATE brings career exploration, college discovery, scholarship opportunities, "
                    "educational roadmaps, and AI-powered guidance together in one platform, helping "
                    "students make informed decisions about their future."
                ),
            },
            {
                "num": "Q5",
                "question": "What makes PATHMATE different from other career guidance websites?",
                "answer": (
                    "PATHMATE provides a student-friendly, centralized experience where students can "
                    "explore multiple career fields, discover educational opportunities, and access "
                    "AI-powered assistance without navigating multiple platforms."
                ),
            },
        ],
    },
    {
        "slug": "orbit-ai",
        "title": "2. AI & ORBIT AI",
        "label": "AI & Orbit AI",
        "icon": "orbit",
        "questions": [
            {
                "num": "Q6",
                "question": "We already have AI tools like ChatGPT. Why should we use PATHMATE?",
                "answer": (
                    "General AI tools can answer a wide range of questions, but PATHMATE is "
                    "specifically designed around students' career and educational journeys. It "
                    "brings career guidance, college discovery, scholarships, educational roadmaps, "
                    "and Orbit AI together in one place. Instead of starting from scratch with "
                    "general AI, PATHMATE helps you focus on your academic goals and explore "
                    "relevant opportunities more efficiently."
                ),
            },
            {
                "num": "Q7",
                "question": "What is Orbit AI?",
                "answer": (
                    "Orbit AI is PATHMATE's AI-powered assistant designed to help students explore "
                    "careers, understand educational pathways, clarify doubts, and make informed "
                    "academic decisions."
                ),
            },
            {
                "num": "Q8",
                "question": "How can Orbit AI help me?",
                "answer": (
                    "Orbit AI can assist you with career-related questions, educational guidance, "
                    "skill development suggestions, and understanding different career opportunities."
                ),
            },
            {
                "num": "Q9",
                "question": "Can Orbit AI help me choose the right career?",
                "answer": (
                    "Orbit AI can help you explore careers based on your interests, strengths, "
                    "educational background, and aspirations. It provides guidance, but the final "
                    "decision remains yours."
                ),
            },
            {
                "num": "Q10",
                "question": "Are Orbit AI's responses always accurate?",
                "answer": (
                    "AI responses may occasionally contain inaccurate or outdated information. "
                    "Students should verify important details through official sources before "
                    "making decisions."
                ),
            },
        ],
    },
    {
        "slug": "career-guidance",
        "title": "3. CAREER GUIDANCE",
        "label": "Career Guidance",
        "icon": "compass",
        "questions": [
            {
                "num": "Q11",
                "question": "How can PATHMATE help me choose a career?",
                "answer": (
                    "PATHMATE helps you explore career fields, understand educational requirements, "
                    "discover potential opportunities, and identify pathways aligned with your "
                    "interests and goals."
                ),
            },
            {
                "num": "Q12",
                "question": "Which career fields can I explore on PATHMATE?",
                "answer": "Students can explore a wide range of career fields, including:",
                "bullets": [
                    "Engineering & Technology",
                    "Artificial Intelligence & Computer Science",
                    "Medicine & Healthcare",
                    "Architecture & Urban Planning",
                    "Media, Entertainment & Communication",
                    "Aviation, Aerospace & Space Exploration",
                    "Sports, Fitness & Wellness",
                    "Government, Civil Services & Public Administration",
                    "Business, Finance & Management",
                ],
            },
            {
                "num": "Q13",
                "question": "Can diploma students use PATHMATE?",
                "answer": (
                    "Yes. PATHMATE is suitable for diploma students exploring career opportunities, "
                    "lateral-entry admissions, higher education, and future academic pathways."
                ),
            },
            {
                "num": "Q14",
                "question": "Can I explore careers after 10th or 12th grade?",
                "answer": (
                    "Yes. PATHMATE helps students explore possible career directions and understand "
                    "the educational pathways available after different stages of schooling."
                ),
            },
            {
                "num": "Q15",
                "question": "Does PATHMATE provide career roadmaps?",
                "answer": (
                    "PATHMATE helps students understand the educational steps, qualifications, "
                    "skills, and potential opportunities associated with different career paths."
                ),
            },
        ],
    },
    {
        "slug": "colleges-scholarships",
        "title": "4. COLLEGES & SCHOLARSHIPS",
        "label": "Colleges & Scholarships",
        "icon": "school",
        "questions": [
            {
                "num": "Q16",
                "question": "Can I find colleges related to my preferred career?",
                "answer": (
                    "Yes. PATHMATE helps students explore colleges and institutions related to their "
                    "selected career fields and academic interests."
                ),
            },
            {
                "num": "Q17",
                "question": "Can I find scholarships on PATHMATE?",
                "answer": (
                    "PATHMATE helps students discover scholarship opportunities that may support "
                    "their education and academic goals."
                ),
            },
            {
                "num": "Q18",
                "question": "Are scholarships available for diploma students?",
                "answer": (
                    "Scholarship opportunities may be available for diploma students depending on "
                    "eligibility requirements, academic qualifications, and the specific "
                    "scholarship scheme."
                ),
            },
            {
                "num": "Q19",
                "question": "Does PATHMATE guarantee college admission or scholarships?",
                "answer": (
                    "No. PATHMATE provides guidance and information. Admissions and scholarship "
                    "awards are determined by the respective institutions and authorities."
                ),
            },
        ],
    },
    {
        "slug": "account-privacy",
        "title": "5. ACCOUNT & PRIVACY",
        "label": "Account & Privacy",
        "icon": "shield-check",
        "questions": [
            {
                "num": "Q20",
                "question": "How do I create a PATHMATE account?",
                "answer": (
                    "Click the Sign Up option, provide the required details, verify your email "
                    "if prompted, and complete your registration."
                ),
            },
            {
                "num": "Q21",
                "question": "What should I do if I forget my password?",
                "answer": (
                    "Click Forgot Password on the login page and follow the instructions to "
                    "reset your password."
                ),
            },
            {
                "num": "Q22",
                "question": "Is email verification required?",
                "answer": (
                    "Email verification may be required to complete registration and help secure "
                    "your account."
                ),
            },
            {
                "num": "Q23",
                "question": "Is my personal information secure on PATHMATE?",
                "answer": (
                    "PATHMATE is designed with account security and user privacy in mind. Please "
                    "review the Privacy Policy to understand how your information is collected, "
                    "stored, and used."
                ),
            },
        ],
    },
    {
        "slug": "support-platform",
        "title": "6. SUPPORT & PLATFORM",
        "label": "Support & Platform",
        "icon": "message-circle",
        "questions": [
            {
                "num": "Q24",
                "question": "How can I contact PATHMATE for support?",
                "answer": (
                    "You can contact the PATHMATE team through the Contact Us section for "
                    "assistance with your account, platform features, or other queries."
                ),
            },
            {
                "num": "Q25",
                "question": "Can I use PATHMATE on my mobile phone?",
                "answer": (
                    "PATHMATE is designed to provide a responsive experience across supported "
                    "devices, including mobile phones, tablets, and desktops."
                ),
            },
            {
                "num": "Q26",
                "question": "Does PATHMATE replace professional career counselors?",
                "answer": (
                    "PATHMATE is a guidance platform that supports career exploration and "
                    "decision-making. It can complement professional counseling but does not "
                    "replace personalized advice from qualified career counselors."
                ),
            },
        ],
    },
]

FAQ_ITEMS = [item for cat in FAQ_CATEGORIES for item in cat["questions"]]


@main_bp.route("/")
def index():
    """Render the PATHMATE landing page, or redirect signed-in users to dashboard."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    counts = get_public_counts()
    return render_template(
        "index.html",
        total_sectors=counts["sectors"],
        total_careers=counts["careers"],
        total_colleges=counts["colleges"],
    )


@main_bp.route("/documentation")
def documentation():
    """Render the comprehensive PATHMATE Documentation & migrated FAQ page."""
    counts = get_public_counts()
    return render_template(
        "docs/documentation.html",
        categories=FAQ_CATEGORIES,
        faqs=FAQ_ITEMS,
        total_faqs=len(FAQ_ITEMS),
        total_sectors=counts["sectors"],
        total_careers=counts["careers"],
        total_colleges=counts["colleges"],
        total_scholarships=counts["scholarships"],
    )


@main_bp.route("/privacy")
def privacy():
    """Render the PATHMATE Privacy & Account Security overview."""
    return render_template("legal/privacy.html")


@main_bp.route("/health")
def health():
    """Lightweight health-check endpoint."""
    return jsonify({"status": "ok", "service": "PATHMATE"})
