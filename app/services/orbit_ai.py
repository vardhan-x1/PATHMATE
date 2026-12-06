"""Scope-restricted Orbit AI service backed by structured PATHMATE DB context."""

from __future__ import annotations

import math
import re
import time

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


_AI_REQUEST_TIMEOUT_SECONDS = 18
_AI_MAX_RETRIES = 2
_AI_BASE_BACKOFF_SECONDS = 0.5
_AI_MAX_BACKOFF_WAIT_SECONDS = 4.0
_TRANSIENT_HTTP_STATUSES = {500, 502, 503, 504}
_QUOTA_EXHAUSTION_MARKERS = (
    "exceeded your current quota",
    "insufficient_quota",
    "quota exhausted",
    "billing",
    "free_tier",
    "limit: 0",
    "requestsperday",
    "daily limit",
)


def _sleep_backoff(seconds: float) -> None:
    """Pause between bounded transient AI retries."""
    if seconds > 0:
        time.sleep(seconds)


def _sanitize_error_detail(detail: str) -> str:
    """Redact accidental key/token credentials from provider diagnostic text."""
    cleaned = re.sub(
        r"(?i)(?:AIza[0-9A-Za-z_-]{20,}|sk-[0-9A-Za-z_-]{16,}|(?:api[_-]?key|key|token|authorization)[=:]\s*[^\s,;\"']+|bearer\s+[^\s,;\"']+)",
        "[REDACTED]",
        detail or "",
    )
    return cleaned[:400]


def _parse_retry_after(resp, error_obj: dict | None = None) -> int | None:
    """Extract numeric Retry-After seconds from HTTP headers or Gemini error details."""
    headers = getattr(resp, "headers", None)
    if headers is not None and hasattr(headers, "get"):
        raw = headers.get("Retry-After")
        if isinstance(raw, (int, float)):
            return max(1, int(math.ceil(float(raw))))
        if isinstance(raw, str) and raw.strip().isdigit():
            return max(1, int(raw.strip()))

    if isinstance(error_obj, dict):
        details = error_obj.get("details")
        if isinstance(details, list):
            for entry in details:
                if not isinstance(entry, dict):
                    continue
                delay_str = entry.get("retryDelay")
                if isinstance(delay_str, str):
                    match = re.match(r"^\s*([0-9]+(?:\.[0-9]+)?)s\s*$", delay_str)
                    if match:
                        return max(1, int(math.ceil(float(match.group(1)))))
    return None


def _parse_provider_error(resp) -> tuple[str, str, int | None]:
    """Safely extract (error_type, safe_detail, retry_after) from a provider response."""
    status_code = getattr(resp, "status_code", 0)
    try:
        body = resp.json()
    except (ValueError, TypeError):
        text = (getattr(resp, "text", "") or "").strip() if isinstance(getattr(resp, "text", None), str) else ""
        retry_after = _parse_retry_after(resp)
        return f"HTTP_{status_code}", _sanitize_error_detail(text) or f"HTTP {status_code}", retry_after

    err = body.get("error") if isinstance(body, dict) else None
    if isinstance(err, dict):
        err_status = str(err.get("status") or f"HTTP_{status_code}")
        msg = str(err.get("message") or "")
        retry_after = _parse_retry_after(resp, err)
        detail = _sanitize_error_detail(f"{err_status}: {msg}".strip(": ")) or f"HTTP {status_code}"
        return err_status, detail, retry_after
    if isinstance(err, str):
        return f"HTTP_{status_code}", _sanitize_error_detail(err), _parse_retry_after(resp)
    return f"HTTP_{status_code}", _sanitize_error_detail(str(body)) or f"HTTP {status_code}", _parse_retry_after(resp)


def _is_quota_exhausted(status_code: int, error_type: str, detail: str) -> bool:
    """Distinguish hard daily/billing quota exhaustion from short-window rate limits."""
    if status_code != 429:
        return False
    lower = (detail or "").lower()
    if error_type == "QUOTA_EXHAUSTED":
        return True
    return any(marker in lower for marker in _QUOTA_EXHAUSTION_MARKERS)


def _compute_backoff_delay(attempt: int, retry_after: int | None) -> float | None:
    """Return delay in seconds before next retry, or None if wait exceeds worker budget."""
    if retry_after is not None:
        if retry_after > _AI_MAX_BACKOFF_WAIT_SECONDS:
            return None
        return float(retry_after)
    return min(_AI_MAX_BACKOFF_WAIT_SECONDS, _AI_BASE_BACKOFF_SECONDS * (2 ** attempt))


def _log_ai_event(
    level: str,
    provider: str,
    model: str,
    status: int | str,
    error_type: str,
    duration_ms: int,
    attempts: int,
    detail: str,
) -> None:
    """Write structured safe diagnostics without prompts or API credentials."""
    log_fn = getattr(current_app.logger, level, current_app.logger.info)
    log_fn(
        "Orbit AI telemetry: timestamp=%s provider=%s model=%s status=%s error_type=%s duration_ms=%s attempts=%s detail=%s",
        utcnow().isoformat() + "Z",
        provider,
        model,
        status,
        error_type,
        duration_ms,
        attempts,
        _sanitize_error_detail(detail),
    )


def _map_provider_error(
    status_code: int,
    provider: str,
    model: str,
    error_type: str,
    detail: str,
    retry_after: int | None,
    duration_ms: int,
    attempts: int,
) -> tuple[bool, str, int, dict]:
    """Log provider diagnostic safely and return accurate user-facing error + retry metadata."""
    quota_exhausted = _is_quota_exhausted(status_code, error_type, detail)
    effective_error_type = "QUOTA_EXHAUSTED" if quota_exhausted else error_type

    _log_ai_event(
        "error",
        provider,
        model,
        status_code,
        effective_error_type,
        duration_ms,
        attempts,
        detail,
    )

    if status_code == 400 or error_type == "INVALID_ARGUMENT":
        return (
            False,
            "Orbit AI could not process that request due to invalid formatting. Please rephrase your career or education question.",
            400,
            {"retryable": False, "error_type": effective_error_type},
        )
    if status_code in (401, 403) or error_type in {"UNAUTHENTICATED", "PERMISSION_DENIED"}:
        return (
            False,
            "Orbit AI is temporarily unavailable due to a provider authorization or permission issue. Please check server configuration.",
            502,
            {"retryable": False, "error_type": effective_error_type},
        )
    if status_code == 404 or error_type == "NOT_FOUND":
        return (
            False,
            "The configured Orbit AI model is currently unavailable on the provider. Please update ORBIT_AI_MODEL.",
            502,
            {"retryable": False, "error_type": effective_error_type},
        )
    if quota_exhausted:
        return (
            False,
            "Orbit AI has reached its Gemini API quota limit. Please check API billing/quota limits or try again later.",
            429,
            {"retryable": False, "error_type": "QUOTA_EXHAUSTED"},
        )
    if status_code == 429 or error_type == "RESOURCE_EXHAUSTED":
        wait_hint = f"Please wait {retry_after} seconds and try again." if retry_after else "Please wait a moment and try again."
        return (
            False,
            f"Orbit AI is temporarily busy due to provider rate limits. {wait_hint}",
            429,
            {"retryable": True, "retry_after": retry_after, "error_type": effective_error_type},
        )
    if status_code == 500 or error_type == "INTERNAL":
        return (
            False,
            "The Gemini AI service encountered a temporary internal error. Please try again in a moment.",
            502,
            {"retryable": True, "error_type": effective_error_type},
        )
    if status_code == 503 or error_type == "UNAVAILABLE":
        return (
            False,
            "The Gemini AI service is temporarily overloaded. Please wait a moment and try again.",
            503,
            {"retryable": True, "retry_after": retry_after, "error_type": effective_error_type},
        )
    return (
        False,
        "Orbit AI provider returned an unexpected error. Please try again later.",
        502,
        {"retryable": False, "error_type": effective_error_type},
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


def _send_provider_request(
    provider: str,
    model: str,
    base_url: str,
    api_key: str,
    system_prompt: str,
    messages: list[dict],
):
    """Execute one HTTP call to the configured AI provider."""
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
        return requests.post(
            endpoint,
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            json=payload,
            timeout=_AI_REQUEST_TIMEOUT_SECONDS,
        )

    endpoint = (base_url.rstrip("/") if base_url else "https://api.openai.com/v1") + "/chat/completions"
    oai_messages = [{"role": "system", "content": system_prompt}] + [
        {"role": m["role"], "content": m["content"]} for m in messages
    ]
    return requests.post(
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
        timeout=_AI_REQUEST_TIMEOUT_SECONDS,
    )


def _extract_reply_text(provider: str, model: str, data: dict, duration_ms: int, attempts: int) -> tuple[bool, str, int, dict]:
    """Extract candidate text cleanly or return safe failure if empty/blocked."""
    if provider == "gemini":
        prompt_feedback = data.get("promptFeedback") or {}
        block_reason = prompt_feedback.get("blockReason")
        candidates = data.get("candidates") or []
        if not candidates:
            detail = f"blockReason={block_reason or 'NONE'}"
            _log_ai_event("warning", provider, model, 200, "NO_CANDIDATES", duration_ms, attempts, detail)
            return False, "Orbit AI could not generate a response for that prompt. Please rephrase your question.", 400, {"retryable": False}
        parts = (candidates[0].get("content") or {}).get("parts") or []
        reply_text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
        if not reply_text:
            finish_reason = candidates[0].get("finishReason", "UNKNOWN")
            _log_ai_event("warning", provider, model, 200, "EMPTY_CANDIDATE", duration_ms, attempts, f"finishReason={finish_reason}")
            return False, "Orbit AI returned an empty response. Please try rephrasing.", 502, {"retryable": True}
        return True, reply_text, 200, {}

    choices = data.get("choices") or []
    if not choices:
        _log_ai_event("warning", provider, model, 200, "NO_CHOICES", duration_ms, attempts, "empty choices")
        return False, "Orbit AI did not return a response.", 502, {"retryable": True}
    reply_text = ((choices[0].get("message") or {}).get("content") or "").strip()
    if not reply_text:
        _log_ai_event("warning", provider, model, 200, "EMPTY_CHOICE", duration_ms, attempts, "empty choice content")
        return False, "Orbit AI returned an empty response.", 502, {"retryable": True}
    return True, reply_text, 200, {}


def _call_external_ai(system_prompt: str, messages: list[dict]) -> tuple[bool, str, int, dict]:
    """Send chat completion request to Gemini or OpenAI-compatible endpoint with bounded transient retries."""
    provider = (current_app.config.get("ORBIT_AI_PROVIDER") or "gemini").lower()
    api_key = (current_app.config.get("ORBIT_AI_API_KEY") or "").strip()
    raw_model = (current_app.config.get("ORBIT_AI_MODEL") or "gemini-3.5-flash-lite").strip()
    model = raw_model[7:] if raw_model.startswith("models/") else raw_model
    base_url = (current_app.config.get("ORBIT_AI_BASE_URL") or "").strip()

    if not api_key:
        _log_ai_event("error", provider, model, 503, "MISSING_API_KEY", 0, 0, "ORBIT_AI_API_KEY is missing")
        return (
            False,
            "Orbit AI is not configured on the server yet (missing ORBIT_AI_API_KEY). Please verify server configuration.",
            503,
            {"retryable": False, "error_type": "MISSING_API_KEY"},
        )

    started = time.monotonic()
    for attempt in range(_AI_MAX_RETRIES + 1):
        attempts_so_far = attempt + 1
        try:
            resp = _send_provider_request(provider, model, base_url, api_key, system_prompt, messages)
            duration_ms = int((time.monotonic() - started) * 1000)

            if resp.status_code == 200:
                data = resp.json()
                ok, reply, code, meta = _extract_reply_text(provider, model, data, duration_ms, attempts_so_far)
                if ok:
                    _log_ai_event("info", provider, model, 200, "OK", duration_ms, attempts_so_far, "success")
                return ok, reply, code, meta

            error_type, detail, retry_after = _parse_provider_error(resp)
            quota_exhausted = _is_quota_exhausted(resp.status_code, error_type, detail)
            is_transient = (not quota_exhausted) and (
                resp.status_code in _TRANSIENT_HTTP_STATUSES or resp.status_code == 429
            )

            if is_transient and attempt < _AI_MAX_RETRIES:
                delay = _compute_backoff_delay(attempt, retry_after)
                if delay is not None:
                    _log_ai_event(
                        "warning",
                        provider,
                        model,
                        resp.status_code,
                        error_type,
                        duration_ms,
                        attempts_so_far,
                        f"retrying in {delay:.2f}s ({detail})",
                    )
                    _sleep_backoff(delay)
                    continue

            return _map_provider_error(
                resp.status_code,
                provider,
                model,
                error_type,
                detail,
                retry_after,
                duration_ms,
                attempts_so_far,
            )

        except requests.Timeout as exc:
            duration_ms = int((time.monotonic() - started) * 1000)
            if attempt < 1:
                delay = _compute_backoff_delay(attempt, None) or 0.5
                _log_ai_event(
                    "warning",
                    provider,
                    model,
                    "TIMEOUT",
                    type(exc).__name__,
                    duration_ms,
                    attempts_so_far,
                    f"retrying timeout in {delay:.2f}s",
                )
                _sleep_backoff(delay)
                continue
            _log_ai_event(
                "error",
                provider,
                model,
                "TIMEOUT",
                type(exc).__name__,
                duration_ms,
                attempts_so_far,
                "request timed out",
            )
            return (
                False,
                "Orbit AI timed out waiting for a response from Gemini. Please try again.",
                504,
                {"retryable": True, "error_type": "TIMEOUT"},
            )

        except requests.RequestException as exc:
            duration_ms = int((time.monotonic() - started) * 1000)
            if attempt < _AI_MAX_RETRIES:
                delay = _compute_backoff_delay(attempt, None) or 0.5
                _log_ai_event(
                    "warning",
                    provider,
                    model,
                    "NETWORK_ERROR",
                    type(exc).__name__,
                    duration_ms,
                    attempts_so_far,
                    f"retrying connection error in {delay:.2f}s",
                )
                _sleep_backoff(delay)
                continue
            _log_ai_event(
                "error",
                provider,
                model,
                "NETWORK_ERROR",
                type(exc).__name__,
                duration_ms,
                attempts_so_far,
                "network connection failure",
            )
            return (
                False,
                "Unable to connect to the Gemini AI service due to a network error. Please check your connection and try again.",
                503,
                {"retryable": True, "error_type": "NETWORK_ERROR"},
            )

    duration_ms = int((time.monotonic() - started) * 1000)
    return (
        False,
        "The Gemini AI service is temporarily unavailable. Please try again shortly.",
        503,
        {"retryable": True, "error_type": "UNAVAILABLE"},
    )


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

    ok, reply_or_error, status, meta = _call_external_ai(system_prompt, recent_history)
    if not ok:
        db.session.rollback()
        err_payload = {"error": reply_or_error, "retryable": bool(meta.get("retryable", False))}
        if meta.get("retry_after") is not None:
            err_payload["retry_after"] = meta["retry_after"]
        if meta.get("error_type"):
            err_payload["error_type"] = meta["error_type"]
        return False, err_payload, status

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
