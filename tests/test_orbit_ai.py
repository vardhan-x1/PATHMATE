"""Tests for Orbit AI scope enforcement, mocked API calls, DB context, and rate limiting."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.extensions import db, limiter
from app.models.orbit import OrbitConversation, OrbitMessage
from app.services.orbit_ai import render_markdown_safe
from tests.conftest import create_user, login_user_client


def test_orbit_ai_refuses_off_topic_without_external_call(app, client, monkeypatch):
    def should_not_be_called(*args, **kwargs):
        raise AssertionError("External AI API should not be called for off-topic prompts")

    monkeypatch.setattr("app.services.orbit_ai.requests.post", should_not_be_called)

    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    resp = client.post(
        "/api/orbit-ai/message",
        json={"prompt": "Where can I find the best food in Hyderabad?"},
        headers={"X-CSRFToken": csrf},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["refused"] is True
    assert "Orbit AI" in data["reply"]
    assert "career- or education-related" in data["reply"]


def test_orbit_ai_grounded_career_response_and_missing_key(app, client, monkeypatch):
    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    # Missing key fails cleanly with 503
    app.config["ORBIT_AI_API_KEY"] = ""
    no_key = client.post(
        "/api/orbit-ai/message",
        json={"prompt": "What skills do I need to become a Cloud Security Engineer?"},
        headers={"X-CSRFToken": csrf},
    )
    assert no_key.status_code == 503

    # Mocked Gemini response with DB grounding
    app.config["ORBIT_AI_PROVIDER"] = "gemini"
    app.config["ORBIT_AI_API_KEY"] = "test-orbit-key"
    captured = []

    def fake_post(url, headers=None, json=None, timeout=20):
        captured.append(json)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "Focus on Linux, IAM, networking, and Kubernetes security."}
                        ]
                    }
                }
            ]
        }
        return mock_resp

    monkeypatch.setattr("app.services.orbit_ai.requests.post", fake_post)

    ok_resp = client.post(
        "/api/orbit-ai/message",
        json={"prompt": "What skills do I need to become a Cloud Security Engineer?"},
        headers={"X-CSRFToken": csrf},
    )
    assert ok_resp.status_code == 200
    data = ok_resp.get_json()
    assert data["refused"] is False
    assert "IAM" in data["reply"]
    assert len(captured[0]["contents"]) == 1
    sys_text = captured[0]["system_instruction"]["parts"][0]["text"]
    assert "Cloud Security Engineer" in sys_text


def test_orbit_ai_handles_gemini_error_statuses_without_logging_key(app, client, monkeypatch, caplog):
    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    secret_key = "SUPER-SECRET-GEMINI-KEY-DO-NOT-LOG"
    app.config["ORBIT_AI_PROVIDER"] = "gemini"
    app.config["ORBIT_AI_API_KEY"] = secret_key
    app.config["ORBIT_AI_MODEL"] = "gemini-3.5-flash-lite"

    sleep_delays = []
    monkeypatch.setattr("app.services.orbit_ai._sleep_backoff", lambda s: sleep_delays.append(s))

    cases = [
        (400, 400, "INVALID_ARGUMENT", "Bad payload", "rephrase", False, 1),
        (401, 502, "UNAUTHENTICATED", "API key invalid", "authorization", False, 1),
        (403, 502, "PERMISSION_DENIED", "Access denied", "permission", False, 1),
        (404, 502, "NOT_FOUND", "Model not found", "unavailable", False, 1),
        (429, 429, "RESOURCE_EXHAUSTED", "Rate limit exceeded", "rate limits", True, 3),
        (429, 429, "RESOURCE_EXHAUSTED", "You exceeded your current quota, check billing", "quota limit", False, 1),
        (500, 502, "INTERNAL", "Internal backend fault", "internal error", True, 3),
        (503, 503, "UNAVAILABLE", "Service overloaded", "overloaded", True, 3),
    ]

    for provider_code, expected_http, err_status, err_msg, expected_hint, expected_retryable, expected_calls in cases:
        calls = []
        sleep_delays.clear()

        def fake_err_post(
            url, headers=None, json=None, timeout=18,
            _code=provider_code, _st=err_status, _msg=err_msg, _calls=calls,
        ):
            _calls.append(1)
            mock_resp = MagicMock()
            mock_resp.status_code = _code
            mock_resp.headers = {}
            mock_resp.json.return_value = {"error": {"code": _code, "status": _st, "message": _msg}}
            return mock_resp

        monkeypatch.setattr("app.services.orbit_ai.requests.post", fake_err_post)
        caplog.clear()
        user_prompt = "What career skills should I learn?"
        with caplog.at_level("ERROR"):
            resp = client.post(
                "/api/orbit-ai/message",
                json={"prompt": user_prompt},
                headers={"X-CSRFToken": csrf},
            )
        assert resp.status_code == expected_http
        assert len(calls) == expected_calls
        payload = resp.get_json()
        assert payload["ok"] is False
        assert payload["retryable"] is expected_retryable
        assert expected_hint in payload["error"].lower()
        assert secret_key not in caplog.text
        assert secret_key not in payload["error"]
        assert user_prompt not in caplog.text
        assert err_msg in caplog.text
        assert "timestamp=" in caplog.text
        assert "duration_ms=" in caplog.text
        assert "error_type=" in caplog.text


def test_orbit_ai_transient_backoff_recovery_retry_after_timeout_and_network(app, client, monkeypatch, caplog):
    import requests as req_lib

    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    app.config["ORBIT_AI_PROVIDER"] = "gemini"
    app.config["ORBIT_AI_API_KEY"] = "test-orbit-key"
    app.config["ORBIT_AI_MODEL"] = "gemini-3.5-flash-lite"

    sleep_delays = []
    monkeypatch.setattr("app.services.orbit_ai._sleep_backoff", lambda s: sleep_delays.append(s))

    # 1. Transient 503 followed by 200 succeeds after backoff without duplicate conversation messages
    attempts = []

    def fake_recovering_post(url, headers=None, json=None, timeout=18):
        attempts.append(1)
        mock_resp = MagicMock()
        mock_resp.headers = {}
        if len(attempts) == 1:
            mock_resp.status_code = 503
            mock_resp.json.return_value = {"error": {"code": 503, "status": "UNAVAILABLE", "message": "Overloaded"}}
            return mock_resp
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "Recovered successfully with Python advice."}]}}]
        }
        return mock_resp

    monkeypatch.setattr("app.services.orbit_ai.requests.post", fake_recovering_post)
    ok = client.post(
        "/api/orbit-ai/message",
        json={"prompt": "What Python skills matter for AI engineering?"},
        headers={"X-CSRFToken": csrf},
    )
    assert ok.status_code == 200
    assert len(attempts) == 2
    assert len(sleep_delays) == 1
    assert sleep_delays[0] == 0.5
    conv_id = ok.get_json()["conversation_id"]
    with app.app_context():
        assert OrbitMessage.query.filter_by(conversation_id=conv_id).count() == 2

    # 2. Large Retry-After header (>= 5s) does not block worker sleeping; returns Retry-After cleanly
    sleep_delays.clear()

    def fake_retry_after_post(url, headers=None, json=None, timeout=18):
        mock_resp = MagicMock()
        mock_resp.status_code = 429
        mock_resp.headers = {"Retry-After": "12"}
        mock_resp.json.return_value = {
            "error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "Too many requests per minute"}
        }
        return mock_resp

    monkeypatch.setattr("app.services.orbit_ai.requests.post", fake_retry_after_post)
    ra_resp = client.post(
        "/api/orbit-ai/message",
        json={"prompt": "What Python projects should I build?", "conversation_id": conv_id},
        headers={"X-CSRFToken": csrf},
    )
    assert ra_resp.status_code == 429
    assert sleep_delays == []
    assert ra_resp.headers.get("Retry-After") == "12"
    assert ra_resp.get_json()["retry_after"] == 12
    assert ra_resp.get_json()["retryable"] is True
    assert "12 seconds" in ra_resp.get_json()["error"]

    # 3. Timeout returns HTTP 504 with accurate timeout message and bounded retries
    sleep_delays.clear()
    timeout_calls = []

    def fake_timeout_post(url, headers=None, json=None, timeout=18):
        timeout_calls.append(1)
        raise req_lib.Timeout("Read timed out")

    monkeypatch.setattr("app.services.orbit_ai.requests.post", fake_timeout_post)
    caplog.clear()
    with caplog.at_level("ERROR"):
        to_resp = client.post(
            "/api/orbit-ai/message",
            json={"prompt": "Suggest data engineering certifications.", "conversation_id": conv_id},
            headers={"X-CSRFToken": csrf},
        )
    assert to_resp.status_code == 504
    assert len(timeout_calls) == 2
    assert "timed out" in to_resp.get_json()["error"].lower()
    assert to_resp.get_json()["retryable"] is True
    assert "status=TIMEOUT" in caplog.text

    # 4. Network ConnectionError returns HTTP 503 with connection message and preserves existing history
    net_calls = []

    def fake_net_post(url, headers=None, json=None, timeout=18):
        net_calls.append(1)
        raise req_lib.ConnectionError("Connection reset")

    monkeypatch.setattr("app.services.orbit_ai.requests.post", fake_net_post)
    caplog.clear()
    with caplog.at_level("ERROR"):
        net_resp = client.post(
            "/api/orbit-ai/message",
            json={"prompt": "Suggest cybersecurity certifications.", "conversation_id": conv_id},
            headers={"X-CSRFToken": csrf},
        )
    assert net_resp.status_code == 503
    assert len(net_calls) == 3
    assert "network" in net_resp.get_json()["error"].lower()
    assert net_resp.get_json()["retryable"] is True
    assert "status=NETWORK_ERROR" in caplog.text
    with app.app_context():
        assert OrbitMessage.query.filter_by(conversation_id=conv_id).count() == 2


def test_orbit_ai_rate_limiting(app, client, monkeypatch):
    app.config["RATELIMIT_ENABLED"] = True
    limiter.reset()
    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    for _ in range(15):
        r = client.post(
            "/api/orbit-ai/message",
            json={"prompt": "Best food in Hyderabad?"},
            headers={"X-CSRFToken": csrf},
        )
        assert r.status_code == 200

    blocked = client.post(
        "/api/orbit-ai/message",
        json={"prompt": "Best food in Hyderabad?"},
        headers={"X-CSRFToken": csrf},
    )
    assert blocked.status_code == 429
    limiter.reset()


def test_orbit_ai_markdown_rendering_and_xss_sanitization():
    md = (
        "# Heading One\n"
        "### BTech Overview\n"
        "Learn **Python**, *Linux*, and ~~old habits~~.\n\n"
        "- Item 1\n"
        "  - Nested Item\n\n"
        "1. First Step\n\n"
        "> Career quote\n\n"
        "---\n\n"
        "| Track | Focus |\n| --- | --- |\n| Cloud | AWS |\n\n"
        "```python\nprint('hello')\n```\n\n"
        "[NSP](https://scholarships.gov.in/) "
        "[XSS](javascript:alert(1)) "
        "<script>alert('xss')</script><img src=x onerror=alert(1)>"
    )
    rendered = str(render_markdown_safe(md))
    assert "<h1>Heading One</h1>" in rendered
    assert "<h3>BTech Overview</h3>" in rendered
    assert "<strong>Python</strong>" in rendered
    assert "<em>Linux</em>" in rendered
    assert "<del>old habits</del>" in rendered
    assert "<ul>" in rendered and "<ol>" in rendered
    assert "<blockquote>" in rendered
    assert "<hr>" in rendered or "<hr />" in rendered
    assert '<div class="md-table-wrap"><table>' in rendered
    assert "<pre><code" in rendered
    assert 'rel="noopener noreferrer"' in rendered
    assert "<script" not in rendered
    assert "javascript:" not in rendered
    assert "onerror" not in rendered


def test_orbit_ai_delete_individual_and_all_conversations(app, client):
    with app.app_context():
        user_a = create_user("UserA", "usera@example.com", "Password123!")
        user_b = create_user("UserB", "userb@example.com", "Password123!")
        c1 = OrbitConversation(user_id=user_a.id, title="Conv 1")
        c2 = OrbitConversation(user_id=user_a.id, title="Conv 2")
        cb = OrbitConversation(user_id=user_b.id, title="User B Conv")
        db.session.add_all([c1, c2, cb])
        db.session.flush()
        db.session.add_all([
            OrbitMessage(conversation_id=c1.id, role="user", content="Q1"),
            OrbitMessage(conversation_id=c1.id, role="assistant", content="### A1"),
            OrbitMessage(conversation_id=c2.id, role="user", content="Q2"),
            OrbitMessage(conversation_id=cb.id, role="user", content="QB"),
        ])
        db.session.commit()
        c1_id, c2_id, cb_id = c1.id, c2.id, cb.id

    csrf_a = login_user_client(client, "usera@example.com", "Password123!")

    # Delete Conv 1
    del_one = client.delete(
        f"/api/orbit-ai/conversations/{c1_id}",
        headers={"X-CSRFToken": csrf_a},
    )
    assert del_one.status_code == 200
    assert del_one.get_json()["next_conversation"]["id"] == c2_id

    with app.app_context():
        assert db.session.get(OrbitConversation, c1_id) is None
        assert OrbitMessage.query.filter_by(conversation_id=c1_id).count() == 0

    # User A cannot delete User B's conversation
    forbidden = client.delete(
        f"/api/orbit-ai/conversations/{cb_id}",
        headers={"X-CSRFToken": csrf_a},
    )
    assert forbidden.status_code == 404

    # Delete all User A conversations; User B's remains intact
    del_all = client.delete(
        "/api/orbit-ai/conversations",
        headers={"X-CSRFToken": csrf_a},
    )
    assert del_all.status_code == 200
    assert del_all.get_json()["deleted_count"] == 1

    with app.app_context():
        assert OrbitConversation.query.filter_by(user_id=cb_id).count() == 0 or OrbitConversation.query.count() == 1
        assert db.session.get(OrbitConversation, cb_id) is not None


def test_gemini_endpoint_builds_correctly_with_base_url(app, client, monkeypatch):
    from app.services.orbit_ai import _build_gemini_endpoint

    assert (
        _build_gemini_endpoint("", "gemini-3.5-flash-lite")
        == "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
    )
    assert (
        _build_gemini_endpoint("https://generativelanguage.googleapis.com/v1beta", "gemini-3.5-flash-lite")
        == "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
    )
    assert (
        _build_gemini_endpoint("https://generativelanguage.googleapis.com/v1beta/models/", "gemini-3.5-flash-lite")
        == "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
    )

    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    app.config["ORBIT_AI_PROVIDER"] = "gemini"
    app.config["ORBIT_AI_API_KEY"] = "test-orbit-key"
    app.config["ORBIT_AI_MODEL"] = "gemini-3.5-flash-lite"
    app.config["ORBIT_AI_BASE_URL"] = "https://generativelanguage.googleapis.com/v1beta"
    seen_urls = []

    def fake_post(url, headers=None, json=None, timeout=20):
        seen_urls.append(url)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "Focus on Python and Linux."}]}}]
        }
        return mock_resp

    monkeypatch.setattr("app.services.orbit_ai.requests.post", fake_post)
    resp = client.post(
        "/api/orbit-ai/message",
        json={"prompt": "What skills help for cloud engineering?"},
        headers={"X-CSRFToken": csrf},
    )
    assert resp.status_code == 200
    assert (
        seen_urls[0]
        == "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
    )


def test_orbit_ai_frontend_markdown_and_history_markup(app, client):
    from pathlib import Path

    with app.app_context():
        u = create_user()
        conv = OrbitConversation(user_id=u.id, title="Saved Headings Thread")
        db.session.add(conv)
        db.session.flush()
        db.session.add(
            OrbitMessage(
                conversation_id=conv.id,
                role="assistant",
                content="# Main Title\n## Section Two\n### Subsection Three\n- **Bold** and *italic*\n> Quote\n`inline()`",
            )
        )
        db.session.commit()

    login_user_client(client)
    page = client.get("/orbit-ai")
    assert page.status_code == 200
    html = page.data.decode("utf-8")
    assert "<h1>Main Title</h1>" in html
    assert "<h2>Section Two</h2>" in html
    assert "<h3>Subsection Three</h3>" in html
    assert "<blockquote>" in html
    assert "<code>inline()</code>" in html
    assert "data-raw-markdown=" in html
    assert "orbit_ai.js?v=20261209p" in html

    js_path = Path(__file__).resolve().parent.parent / "app" / "static" / "js" / "orbit_ai.js"
    js_src = js_path.read_text(encoding="utf-8")
    assert "function renderSafeMarkdown" in js_src
    assert "function setAssistantBubbleContent" in js_src
    assert "https?:\\/\\/|mailto:" in js_src


def test_orbit_ai_followup_subject_reply_in_scope_not_refused(app, client, monkeypatch):
    """Regression test for the Orbit AI video bug: follow-up answers like 'i love biology subject' stay in scope."""
    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    app.config["ORBIT_AI_PROVIDER"] = "gemini"
    app.config["ORBIT_AI_API_KEY"] = "test-orbit-key"
    captured_payloads = []

    def fake_post(url, headers=None, json=None, timeout=20):
        captured_payloads.append(json)
        idx = len(captured_payloads)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        reply = (
            "1. What subjects do you enjoy?"
            if idx == 1
            else "## Great Biology Pathways\n- Medicine & Healthcare\n- Biotechnology & Genetics"
        )
        mock_resp.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": reply}]}}]
        }
        return mock_resp

    monkeypatch.setattr("app.services.orbit_ai.requests.post", fake_post)

    first = client.post(
        "/api/orbit-ai/message",
        json={"prompt": "help me to find my career"},
        headers={"X-CSRFToken": csrf},
    )
    assert first.status_code == 200
    conv_id = first.get_json()["conversation_id"]
    assert first.get_json()["refused"] is False

    second = client.post(
        "/api/orbit-ai/message",
        json={"prompt": "i love biology subject", "conversation_id": conv_id},
        headers={"X-CSRFToken": csrf},
    )
    assert second.status_code == 200
    second_data = second.get_json()
    assert second_data["refused"] is False
    assert "Biology" in second_data["reply"]
    assert "15 sectors:" in captured_payloads[1]["system_instruction"]["parts"][0]["text"]
    assert len(captured_payloads[1]["contents"]) == 3


def test_orbit_ai_conversational_modes_token_limits_and_followup_context(app, client, monkeypatch):
    """Verify casual, standard, and detailed prompt tuning plus follow-up context grounding."""
    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    app.config["ORBIT_AI_PROVIDER"] = "gemini"
    app.config["ORBIT_AI_API_KEY"] = "test-orbit-key"
    captured_payloads = []
    canned_replies = {
        "hey": "Hey! 👋 What's up?",
        "hello": "Hello! How can I help?",
        "what are you?": "I'm Orbit AI, your career and education buddy at PATHMATE.",
        "what is cloud computing?": "Cloud computing lets you run apps, storage, and databases over the internet instead of local servers.",
        "give me a detailed cloud security roadmap": "## Cloud Security Roadmap\n1. Linux & Networking\n2. IAM & Cloud Foundations",
        "what about certifications?": "Start with AWS Cloud Practitioner or Azure Fundamentals, then target AWS Security Specialty.",
        "thanks": "You're welcome! 😊",
    }

    def fake_post(url, headers=None, json=None, timeout=12):
        captured_payloads.append(json)
        user_text = json["contents"][-1]["parts"][0]["text"]
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": canned_replies[user_text]}]}}]
        }
        return mock_resp

    monkeypatch.setattr("app.services.orbit_ai.requests.post", fake_post)

    conv_id = None
    sequence = [
        ("hey", 160),
        ("hello", 160),
        ("what are you?", 160),
        ("what is cloud computing?", 1024),
        ("give me a detailed cloud security roadmap", 2400),
        ("what about certifications?", 1024),
        ("thanks", 160),
    ]

    for prompt_text, expected_max_tokens in sequence:
        body = {"prompt": prompt_text}
        if conv_id is not None:
            body["conversation_id"] = conv_id
        resp = client.post("/api/orbit-ai/message", json=body, headers={"X-CSRFToken": csrf})
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["refused"] is False
        assert data["reply"] == canned_replies[prompt_text]
        conv_id = data["conversation_id"]

        payload = captured_payloads[-1]
        assert payload["generationConfig"]["maxOutputTokens"] == expected_max_tokens

    # Casual greeting must NOT include bulky sector list or markdown heading instructions
    hey_sys = captured_payloads[0]["system_instruction"]["parts"][0]["text"]
    assert "15 sectors:" not in hey_sys
    assert "Never list capabilities" in hey_sys

    # Follow-up "what about certifications?" keeps Cloud Security DB context from prior turn
    cert_sys = captured_payloads[5]["system_instruction"]["parts"][0]["text"]
    assert "Cloud Security" in cert_sys
    assert "Ongoing chat" in cert_sys
    # History is bounded (<= 6 prior + 1 current = 7)
    assert len(captured_payloads[6]["contents"]) == 7


def test_orbit_ai_sse_streaming_endpoint(app, client, monkeypatch):
    """Verify /api/orbit-ai/stream emits SSE chunk/done events, persists messages, and refuses off-topic."""
    with app.app_context():
        create_user()
    csrf = login_user_client(client)

    app.config["ORBIT_AI_PROVIDER"] = "gemini"
    app.config["ORBIT_AI_API_KEY"] = "test-orbit-key"

    sse_lines = [
        'data: {"candidates":[{"content":{"parts":[{"text":"Hey! "}]}}]}',
        'data: {"candidates":[{"content":{"parts":[{"text":"What\'s up?"}]}}]}',
    ]
    seen_urls = []

    def fake_stream_post(url, headers=None, json=None, timeout=12, stream=False):
        seen_urls.append((url, stream))
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.iter_lines.return_value = iter(sse_lines)
        return mock_resp

    monkeypatch.setattr("app.services.orbit_ai.requests.post", fake_stream_post)

    resp = client.post(
        "/api/orbit-ai/stream",
        json={"prompt": "hey"},
        headers={"X-CSRFToken": csrf},
    )
    assert resp.status_code == 200
    assert "text/event-stream" in resp.content_type
    raw_body = resp.data.decode("utf-8")
    assert "event: chunk" in raw_body
    assert "event: done" in raw_body
    assert "Hey! What's up?" in raw_body
    assert seen_urls[0][1] is True
    assert ":streamGenerateContent?alt=sse" in seen_urls[0][0]

    with app.app_context():
        msgs = OrbitMessage.query.order_by(OrbitMessage.id.asc()).all()
        assert len(msgs) == 2
        assert msgs[0].content == "hey"
        assert msgs[1].content == "Hey! What's up?"

    # Off-topic on stream endpoint must refuse without calling Gemini
    def fail_if_called(*args, **kwargs):
        raise AssertionError("Stream should not call Gemini for off-topic prompt")

    monkeypatch.setattr("app.services.orbit_ai.requests.post", fail_if_called)
    off_resp = client.post(
        "/api/orbit-ai/stream",
        json={"prompt": "Where can I find the best food in Hyderabad?"},
        headers={"X-CSRFToken": csrf},
    )
    assert off_resp.status_code == 200
    off_body = off_resp.data.decode("utf-8")
    assert '"refused": true' in off_body


def test_orbit_ai_comparison_classification_continuation_and_zero_query_cache(app, client, monkeypatch):
    """Verify long comparison answers get full budget, auto-continue on MAX_TOKENS without duplicates, and warm cache avoids repeated SQL."""
    from sqlalchemy import event
    from app.services.orbit_ai import _gather_database_context

    with app.app_context():
        create_user("CompareUser", "compare@example.com", "Password123!")
        _gather_database_context("warm catalog")
        queries = []
        event.listen(db.engine, "before_cursor_execute", lambda c, cu, s, p, ctx, ex: queries.append(s))
        ctx = _gather_database_context(
            "Between Intermediate MPC and Diploma in Computer Science, which is better for a CSE career?"
        )
        assert len(queries) == 0
        assert "15 sectors:" in ctx

    csrf = login_user_client(client, "compare@example.com", "Password123!")
    app.config["ORBIT_AI_PROVIDER"] = "gemini"
    app.config["ORBIT_AI_API_KEY"] = "test-orbit-key"

    # 1. Non-streaming MAX_TOKENS automatically continues and removes overlap
    captured = []

    def fake_post_continue(url, headers=None, json=None, timeout=25):
        captured.append(json)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        if len(captured) == 1:
            mock_resp.json.return_value = {
                "candidates": [
                    {
                        "finishReason": "MAX_TOKENS",
                        "content": {
                            "parts": [
                                {
                                    "text": (
                                        "## Direct Verdict\nIntermediate MPC suits JEE/traditional B.Tech; Diploma CSE suits hands-on coding early.\n\n"
                                        "## Comparison\n- Path 1: Diploma CSE (3 years) -> ECET lateral entry into 2nd year B.Tech.\n"
                                        "- Path 2: Intermediate (1"
                                    )
                                }
                            ]
                        },
                    }
                ]
            }
        else:
            mock_resp.json.return_value = {
                "candidates": [
                    {
                        "finishReason": "STOP",
                        "content": {
                            "parts": [
                                {
                                    "text": (
                                        "- Path 2: Intermediate (11th-12th MPC) -> EAPCET/JEE into 1st year B.Tech.\n\n"
                                        "## Conclusion\nChoose based on math vs early practical focus."
                                    )
                                }
                            ]
                        },
                    }
                ]
            }
        return mock_resp

    monkeypatch.setattr("app.services.orbit_ai.requests.post", fake_post_continue)
    comp_prompt = "Between Intermediate MPC and Diploma in Computer Science, which is better for a CSE career?"
    resp = client.post(
        "/api/orbit-ai/message",
        json={"prompt": comp_prompt},
        headers={"X-CSRFToken": csrf},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(captured) == 2
    assert captured[0]["generationConfig"]["maxOutputTokens"] == 2400
    sys_inst = captured[0]["system_instruction"]["parts"][0]["text"]
    assert "Comparison question:" in sys_inst
    assert "lateral-entry B.Tech" in sys_inst
    assert data["incomplete"] is False
    assert "Intermediate (11th-12th MPC)" in data["reply"]
    assert data["reply"].count("- Path 2: Intermediate (1") == 1
    assert "## Conclusion" in data["reply"]

    # 2. Persistent MAX_TOKENS after max continuations reports incomplete=True honestly
    def fake_always_max_tokens(url, headers=None, json=None, timeout=25):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [
                {
                    "finishReason": "MAX_TOKENS",
                    "content": {"parts": [{"text": "Partial chunk segment."}]},
                }
            ]
        }
        return mock_resp

    monkeypatch.setattr("app.services.orbit_ai.requests.post", fake_always_max_tokens)
    trunc_resp = client.post(
        "/api/orbit-ai/message",
        json={"prompt": "Compare JEE and EAPCET preparation strategies in detail."},
        headers={"X-CSRFToken": csrf},
    )
    assert trunc_resp.status_code == 200
    assert trunc_resp.get_json()["incomplete"] is True

    # 3. Streaming continuation on MAX_TOKENS joins seamlessly across SSE passes
    stream_calls = []

    def fake_stream_continue(url, headers=None, json=None, timeout=25, stream=False):
        stream_calls.append(json)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        if len(stream_calls) == 1:
            mock_resp.iter_lines.return_value = iter(
                [
                    'data: {"candidates":[{"content":{"parts":[{"text":"## Comparison\\nPath 2: Intermediate (1"}]}}]}',
                    'data: {"candidates":[{"content":{"parts":[{"text":""}]},"finishReason":"MAX_TOKENS"}]}',
                ]
            )
        else:
            mock_resp.iter_lines.return_value = iter(
                [
                    'data: {"candidates":[{"content":{"parts":[{"text":"1th-12th MPC) leads cleanly to 4-year B.Tech."}]},"finishReason":"STOP"}]}'
                ]
            )
        return mock_resp

    monkeypatch.setattr("app.services.orbit_ai.requests.post", fake_stream_continue)
    stream_resp = client.post(
        "/api/orbit-ai/stream",
        json={"prompt": comp_prompt},
        headers={"X-CSRFToken": csrf},
    )
    assert stream_resp.status_code == 200
    stream_body = stream_resp.data.decode("utf-8")
    assert len(stream_calls) == 2
    assert "Intermediate (11th-12th MPC) leads cleanly to 4-year B.Tech." in stream_body
    assert '"incomplete": false' in stream_body
