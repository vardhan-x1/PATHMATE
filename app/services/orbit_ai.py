"""Scope-restricted Orbit AI service backed by structured PATHMATE DB context."""

from __future__ import annotations

import re

import bleach
import markdown as md_lib
import requests
from flask import current_app
from markupsafe import Markup
from sqlalchemy import or_

from app.extensions import db
from app.models.career import Career
from app.models.college import College
from app.models.orbit import OrbitConversation, OrbitMessage
from app.models.scholarship import Scholarship
from app.models.sector import Sector
from app.models.user import utcnow

OFF_TOPIC_REFUSAL = (
    "I'm Orbit AI, your career and education assistant. "
    "I can help you explore career paths, educational opportunities, skills, and study plans. "
    "Please ask me a career- or education-related question."
)

CAREER_EDU_KEYWORDS = {
    "career", "careers", "job", "jobs", "profession", "role", "roles", "sector", "sectors", "industry",
    "salary", "package", "lpa", "pay", "income", "skill", "skills",
    "certification", "certifications", "certificate", "course", "courses",
    "degree", "diploma", "btech", "b.tech", "mbbs", "bca", "mca", "bba", "mba",
    "bsc", "msc", "barch", "b.arch", "bplan", "b.plan", "bped", "b.p.ed", "mped", "mfa",
    "polytechnic", "college", "colleges", "university", "institute", "school",
    "iit", "nit", "iist", "spa", "ftii", "srfti", "iimc", "lnipe", "nsnis", "tiss", "jnu",
    "admission", "admissions", "entrance", "jee", "neet", "gate", "cat", "clat", "nata", "cuet", "upsc",
    "scholarship", "scholarships", "stipend", "fellowship", "nsp", "aicte", "khelo", "sai",
    "study", "studying", "exam", "exams", "roadmap", "interview", "resume",
    "cv", "portfolio", "internship", "internships", "placement", "placements",
    "education", "educational", "academic", "qualification", "qualifications",
    "learn", "learning", "mentor", "guidance", "pathmate", "orbit",
    "subject", "subjects", "biology", "physics", "chemistry", "math", "maths", "mathematics",
    "history", "civics", "geography", "economics", "commerce", "accountancy", "literature",
    "science", "sciences", "arts", "art", "design", "coding", "programming", "biotech", "biotechnology",
    "student", "students", "10th", "12th", "intermediate", "class", "mpc", "bipc", "mec", "cec",
    "undergraduate", "postgraduate", "graduation", "stream", "branch", "field", "fields",
    "interest", "interests", "interested", "passion", "strength", "strengths",
    "prep", "prepare", "preparation", "plan", "plans", "path", "paths", "track", "tracks",
    "choose", "find", "explore", "recommend", "suggest", "scope", "future", "opportunity", "opportunities",
    "engineer", "engineering", "developer", "scientist", "doctor", "nurse",
    "architect", "architecture", "urban", "planning", "designer", "analyst", "manager", "research", "lawyer",
    "agriculture", "cloud", "cybersecurity", "ai", "ml", "data", "software",
    "medicine", "healthcare", "finance", "accounting", "marketing", "robotics",
    "media", "journalism", "film", "cinema", "communication", "broadcast", "cinematography", "screenwriting",
    "aviation", "aerospace", "space", "pilot", "cpl", "avionics", "isro", "aeronautical", "drone", "uav",
    "sports", "fitness", "wellness", "coaching", "coach", "athlete", "athletics", "physiotherapy", "nutrition",
    "government", "ias", "ips", "ifs", "pcs", "civil", "policy", "administration", "governance",
}

EXPLICIT_OFF_TOPIC_PATTERNS = [
    r"\b(best|good|top)\s+(food|restaurant|restaurants|biryani|pizza|cafe|hotel|hotels)\b",
    r"\b(recipe|cook|cooking|dish|menu)\b",
    r"\b(ipl|live score|match score|match highlights|world cup|cricket match|football match)\b",
    r"\b(movie|movies|netflix|song|songs|celebrity|gossip|actor|actress)\b",
    r"\b(weather|horoscope|astrology|lottery|betting)\b",
]

FOLLOWUP_OFF_TOPIC_PATTERNS = EXPLICIT_OFF_TOPIC_PATTERNS + [
    r"\b(tell\s+(?:me\s+)?a\s+joke|joke|riddle|meme|lyrics|poem)\b",
]

_ALLOWED_MD_TAGS = [
    "h1", "h2", "h3", "h4", "p", "br", "strong", "b", "em", "i", "del", "s",
    "ul", "ol", "li", "code", "pre", "blockquote", "hr", "a",
    "table", "thead", "tbody", "tr", "th", "td", "div", "span",
]
_ALLOWED_MD_ATTRS = {
    "a": ["href", "title", "target", "rel"],
    "code": ["class"],
    "pre": ["class"],
    "th": ["align"],
    "td": ["align"],
    "div": ["class"],
}
_STRIKETHROUGH_RE = re.compile(r"~~([^~\n]+?)~~")


def render_markdown_safe(text: str) -> Markup:
    """Convert Markdown text into XSS-sanitized HTML safe for Orbit AI display."""
    raw = (text or "").strip()
    if not raw:
        return Markup("")

    # Preserve fenced/inline code while converting ~~strikethrough~~ outside code
    parts = re.split(r"(```[\s\S]*?```|`[^`\n]+`)", raw)
    for idx in range(0, len(parts), 2):
        parts[idx] = _STRIKETHROUGH_RE.sub(r"<del>\1</del>", parts[idx])
    preprocessed = "".join(parts)

    raw_html = md_lib.markdown(
        preprocessed,
        tab_length=2,
        extensions=["fenced_code", "tables", "sane_lists"],
    )

    cleaned = bleach.clean(
        raw_html,
        tags=_ALLOWED_MD_TAGS,
        attributes=_ALLOWED_MD_ATTRS,
        protocols=["http", "https", "mailto"],
        strip=True,
    )

    # Harden external anchor attributes and wrap tables for mobile horizontal scroll
    cleaned = re.sub(
        r"<a\s+",
        '<a target="_blank" rel="noopener noreferrer" ',
        cleaned,
    )
    cleaned = cleaned.replace("<table>", '<div class="md-table-wrap"><table>').replace(
        "</table>", "</table></div>"
    )
    return Markup(cleaned)


def is_in_career_education_scope(prompt: str, has_prior_context: bool = False) -> bool:
    """Determine whether a user message falls within Orbit AI's career & education scope."""
    text = (prompt or "").strip().lower()
    if not text:
        return False

    for pattern in EXPLICIT_OFF_TOPIC_PATTERNS:
        if re.search(pattern, text):
            return False

    tokens = set(re.findall(r"[a-z0-9.+]+", text))
    if tokens & CAREER_EDU_KEYWORDS:
        return True

    # Allow natural conversational replies & preference answers within an active session
    if has_prior_context:
        for pattern in FOLLOWUP_OFF_TOPIC_PATTERNS:
            if re.search(pattern, text):
                return False
        if len(tokens) <= 24:
            return True

    # Short greetings are welcomed back to career topics
    if tokens <= {"hi", "hello", "hey", "hii"}:
        return True

    return False


def _gather_database_context(prompt: str) -> str:
    """Query structured PATHMATE records relevant to terms in the prompt."""
    stop = {"what", "how", "can", "for", "the", "and", "with", "best", "should", "love", "like", "subject"}
    words = [w for w in re.findall(r"[a-zA-Z0-9]{3,}", prompt.lower()) if w not in stop]
    snippets: list[str] = []

    if words:
        filters = [
            Career.title.ilike(f"%{w}%") | Career.description.ilike(f"%{w}%")
            for w in words[:4]
        ]
        careers = Career.query.filter(or_(*filters)).limit(4).all()
        for c in careers:
            snippets.append(
                f"Career '{c.title}' (Sector: {c.sector.name if c.sector else ''}): "
                f"Estimated entry India salary {c.entry_salary_min:,}-{c.entry_salary_max:,} INR/yr, "
                f"mid-level {c.mid_salary_min:,}-{c.mid_salary_max:,} INR/yr; "
                f"Education: {c.education_requirements}; Skills: {', '.join((c.skills_json or [])[:6])}."
            )

        sec_filters = [
            Sector.name.ilike(f"%{w}%") | Sector.short_description.ilike(f"%{w}%")
            for w in words[:4]
        ]
        sectors = Sector.query.filter(or_(*sec_filters)).limit(3).all()
        for s in sectors:
            snippets.append(
                f"Sector '{s.name}': PATHMATE estimated rating {s.overall_rating}/5, "
                f"future demand estimate {s.future_demand_rating}/5. {s.short_description}"
            )

        col_filters = [College.name.ilike(f"%{w}%") | College.city.ilike(f"%{w}%") for w in words[:3]]
        colleges = College.query.filter(or_(*col_filters)).limit(3).all()
        for col in colleges:
            snippets.append(
                f"College '{col.name}' ({col.location}, {col.college_type}): "
                f"Approx annual fee {col.annual_fee_min:,}-{col.annual_fee_max:,} INR "
                f"[{col.verification_status}]."
            )

        sch_filters = [Scholarship.name.ilike(f"%{w}%") for w in words[:3]]
        scholarships = Scholarship.query.filter(or_(*sch_filters)).limit(3).all()
        for sch in scholarships:
            snippets.append(
                f"Scholarship '{sch.name}' by {sch.provider}: {sch.award_summary}; "
                f"Portal: {sch.official_application_url} [{sch.verification_status}]."
            )

    sector_names = [s.name for s in Sector.query.order_by(Sector.id.asc()).all()]
    if sector_names:
        snippets.append(f"PATHMATE covers {len(sector_names)} sectors: {', '.join(sector_names)}.")

    return "\n".join(snippets)


def _extract_provider_error(resp) -> str:
    """Safely extract non-secret error details from a provider HTTP response."""
    try:
        body = resp.json()
    except ValueError:
        text = (getattr(resp, "text", "") or "").strip()
        return text[:300] or f"HTTP {resp.status_code}"

    err = body.get("error") if isinstance(body, dict) else None
    if isinstance(err, dict):
        status_str = err.get("status") or ""
        msg = err.get("message") or ""
        return f"{status_str}: {msg}".strip(": ")[:400] or f"HTTP {resp.status_code}"
    if isinstance(err, str):
        return err[:400]
    return str(body)[:300]


def _map_provider_error(status_code: int, provider: str, model: str, detail: str) -> tuple[bool, str, int]:
    """Log provider diagnostic safely (never logging API keys) and return user-friendly error."""
    current_app.logger.error(
        "Orbit AI provider error: provider=%s model=%s status=%s detail=%s",
        provider,
        model,
        status_code,
        detail,
    )
    if status_code == 400:
        return (
            False,
            "Orbit AI could not process that request. Please rephrase your career or education question.",
            400,
        )
    if status_code in (401, 403):
        return (
            False,
            "Orbit AI is temporarily unavailable due to a provider authorization issue. Please check server configuration.",
            502,
        )
    if status_code == 404:
        return (
            False,
            "The configured Orbit AI model is currently unavailable on the provider. Please update ORBIT_AI_MODEL.",
            502,
        )
    if status_code == 429:
        return (
            False,
            "Orbit AI is currently busy due to provider rate limits. Please wait a moment and try again.",
            429,
        )
    if status_code == 503:
        return (
            False,
            "Orbit AI provider is temporarily experiencing high demand. Please wait a moment and try again.",
            503,
        )
    return (
        False,
        "Orbit AI provider returned an unexpected error. Please try again later.",
        502,
    )


def _build_gemini_endpoint(base_url: str, model: str) -> str:
    """Resolve Gemini generateContent endpoint cleanly from optional base URL and model."""
    cleaned = (base_url or "").strip().rstrip("/")
    if not cleaned:
        return f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    if ":generatecontent" in cleaned.lower():
        return cleaned
    if cleaned.endswith("/models"):
        return f"{cleaned}/{model}:generateContent"
    if cleaned.endswith(("/v1", "/v1beta", "/v1alpha")):
        return f"{cleaned}/models/{model}:generateContent"
    return f"{cleaned}/v1beta/models/{model}:generateContent"


def _call_external_ai(system_prompt: str, messages: list[dict]) -> tuple[bool, str, int]:
    """Send chat completion request to Gemini or OpenAI-compatible endpoint from backend only."""
    provider = (current_app.config.get("ORBIT_AI_PROVIDER") or "gemini").lower()
    api_key = (current_app.config.get("ORBIT_AI_API_KEY") or "").strip()
    raw_model = (current_app.config.get("ORBIT_AI_MODEL") or "gemini-3.5-flash-lite").strip()
    model = raw_model[7:] if raw_model.startswith("models/") else raw_model
    base_url = (current_app.config.get("ORBIT_AI_BASE_URL") or "").strip()

    if not api_key:
        return (
            False,
            "Orbit AI is not configured on the server yet (missing ORBIT_AI_API_KEY). Please set it in your environment variables.",
            503,
        )

    try:
        if provider == "gemini":
            endpoint = _build_gemini_endpoint(base_url, model)
            contents = [
                {
                    "role": "model" if m["role"] == "assistant" else "user",
                    "parts": [{"text": m["content"]}],
                }
                for m in messages
            ]
            payload = {
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": contents,
                "generationConfig": {
                    "temperature": 0.4,
                    "maxOutputTokens": 900,
                },
            }
            resp = requests.post(
                endpoint,
                headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
                json=payload,
                timeout=20,
            )
            if resp.status_code != 200:
                detail = _extract_provider_error(resp)
                return _map_provider_error(resp.status_code, provider, model, detail)
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                current_app.logger.warning(
                    "Orbit AI returned no candidates: provider=%s model=%s", provider, model
                )
                return False, "Orbit AI did not return a response. Please rephrase your question.", 502
            parts = (candidates[0].get("content") or {}).get("parts") or []
            reply_text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
            if not reply_text:
                finish_reason = candidates[0].get("finishReason", "UNKNOWN")
                current_app.logger.warning(
                    "Orbit AI returned empty text: provider=%s model=%s finishReason=%s",
                    provider,
                    model,
                    finish_reason,
                )
                return False, "Orbit AI returned an empty response. Please try rephrasing.", 502
            return True, reply_text, 200

        # OpenAI-compatible chat completions
        endpoint = (base_url.rstrip("/") if base_url else "https://api.openai.com/v1") + "/chat/completions"
        oai_messages = [{"role": "system", "content": system_prompt}] + [
            {"role": m["role"], "content": m["content"]} for m in messages
        ]
        resp = requests.post(
            endpoint,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            json={
                "model": model,
                "messages": oai_messages,
                "temperature": 0.4,
                "max_tokens": 900,
            },
            timeout=20,
        )
        if resp.status_code != 200:
            detail = _extract_provider_error(resp)
            return _map_provider_error(resp.status_code, provider, model, detail)
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            return False, "Orbit AI did not return a response.", 502
        reply_text = ((choices[0].get("message") or {}).get("content") or "").strip()
        if not reply_text:
            return False, "Orbit AI returned an empty response.", 502
        return True, reply_text, 200
    except requests.RequestException as exc:
        current_app.logger.error(
            "Orbit AI network exception: provider=%s model=%s error=%s",
            provider,
            model,
            type(exc).__name__,
        )
        return False, "Unable to connect to the Orbit AI service right now. Please try again shortly.", 503


def process_orbit_message(
    user,
    prompt: str,
    conversation_id: int | None = None,
) -> tuple[bool, dict, int]:
    """Validate, persist, and answer a user prompt via Orbit AI."""
    cleaned = (prompt or "").strip()
    if not cleaned:
        return False, {"error": "Please enter a question for Orbit AI."}, 400
    if len(cleaned) > 1500:
        return False, {"error": "Message is too long (maximum 1500 characters)."}, 400

    conv = None
    if conversation_id is not None:
        conv = OrbitConversation.query.filter_by(
            id=conversation_id, user_id=user.id
        ).first()
    if conv is None:
        title = cleaned[:56] + ("..." if len(cleaned) > 56 else "")
        conv = OrbitConversation(user_id=user.id, title=title)
        db.session.add(conv)
        db.session.flush()

    prior_messages = [
        {"role": m.role, "content": m.content}
        for m in conv.messages[-8:]
    ]
    has_prior = len(prior_messages) > 0

    # Persist user message
    user_msg = OrbitMessage(conversation_id=conv.id, role="user", content=cleaned)
    db.session.add(user_msg)

    if not is_in_career_education_scope(cleaned, has_prior_context=has_prior):
        assistant_msg = OrbitMessage(
            conversation_id=conv.id, role="assistant", content=OFF_TOPIC_REFUSAL
        )
        db.session.add(assistant_msg)
        conv.updated_at = utcnow()
        db.session.commit()
        return (
            True,
            {
                "conversation_id": conv.id,
                "title": conv.title,
                "reply": OFF_TOPIC_REFUSAL,
                "reply_html": str(render_markdown_safe(OFF_TOPIC_REFUSAL)),
                "refused": True,
            },
            200,
        )

    db_context = _gather_database_context(cleaned)
    system_prompt = (
        "You are Orbit AI, PATHMATE's friendly, encouraging, and accurate career and education assistant. "
        "ONLY answer questions related to career guidance, career paths, educational qualifications, college selection, "
        "skills development, career roadmaps, certifications, study plans, scholarships, interview preparation, and educational opportunities. "
        "Politely refuse any off-topic question. "
        "Format responses cleanly using structured Markdown headings (##, ###), bullet lists, bold terms, and tables where helpful. "
        "Never invent official college rankings, verified scholarship deadlines, exact cutoffs, or guaranteed salaries. "
        "Always clearly frame salaries and demand outlooks as estimates.\n\n"
        f"Structured PATHMATE Context:\n{db_context}"
    )

    recent_history = prior_messages + [{"role": "user", "content": cleaned}]

    ok, reply_or_error, status = _call_external_ai(system_prompt, recent_history)
    if not ok:
        db.session.rollback()
        return False, {"error": reply_or_error}, status

    assistant_msg = OrbitMessage(
        conversation_id=conv.id, role="assistant", content=reply_or_error
    )
    db.session.add(assistant_msg)
    conv.updated_at = utcnow()
    db.session.commit()

    return (
        True,
        {
            "conversation_id": conv.id,
            "title": conv.title,
            "reply": reply_or_error,
            "reply_html": str(render_markdown_safe(reply_or_error)),
            "refused": False,
        },
        200,
    )
