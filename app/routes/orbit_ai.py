"""Orbit AI routes."""

from __future__ import annotations

import json

from flask import Blueprint, Response, current_app, jsonify, render_template, request, stream_with_context
from flask_login import current_user, login_required
from sqlalchemy.orm import load_only

from app.extensions import db, get_json_dict, limiter
from app.models.orbit import OrbitConversation, OrbitMessage
from app.services.orbit_ai import process_orbit_message, render_markdown_safe, stream_orbit_message

orbit_ai_bp = Blueprint("orbit_ai", __name__)


@orbit_ai_bp.route("/orbit-ai")
@login_required
def index():
    """Render the Orbit AI chat interface."""
    conversations = (
        OrbitConversation.query.options(
            load_only(OrbitConversation.id, OrbitConversation.title, OrbitConversation.updated_at)
        )
        .filter_by(user_id=current_user.id)
        .order_by(OrbitConversation.updated_at.desc())
        .all()
    )
    conv_id = request.args.get("conv", type=int)
    active_conv = None
    if conv_id:
        active_conv = OrbitConversation.query.filter_by(
            id=conv_id, user_id=current_user.id
        ).first()
    if active_conv is None and conversations:
        active_conv = conversations[0]

    messages = active_conv.messages if active_conv else []
    return render_template(
        "orbit_ai/chat.html",
        conversations=conversations,
        active_conversation=active_conv,
        messages=messages,
    )


@orbit_ai_bp.route("/api/orbit-ai/message", methods=["POST"])
@login_required
@limiter.limit(max_requests=15, window_seconds=60, key_prefix="orbit_ai_msg")
def send_message():
    """Send a career/education prompt to Orbit AI."""
    payload = get_json_dict()
    prompt = payload.get("prompt", "")
    if not isinstance(prompt, str):
        return jsonify({"ok": False, "error": "Please enter a valid text question for Orbit AI.", "retryable": False}), 400
    conv_id = payload.get("conversation_id")
    if conv_id is not None:
        try:
            conv_id = int(conv_id)
        except (TypeError, ValueError):
            conv_id = None

    ok, data, status = process_orbit_message(current_user, prompt, conv_id)
    if not ok:
        err_body = {
            "ok": False,
            "error": data.get("error", "Orbit AI error."),
            "retryable": bool(data.get("retryable", False)),
        }
        if data.get("retry_after") is not None:
            err_body["retry_after"] = data["retry_after"]
        resp = jsonify(err_body)
        resp.status_code = status
        if data.get("retry_after") is not None:
            resp.headers["Retry-After"] = str(data["retry_after"])
        return resp
    return jsonify({"ok": True, **data}), status


@orbit_ai_bp.route("/api/orbit-ai/stream", methods=["POST"])
@login_required
@limiter.limit(max_requests=15, window_seconds=60, key_prefix="orbit_ai_msg")
def stream_message():
    """Stream an Orbit AI reply progressively over Server-Sent Events."""
    payload = get_json_dict()
    prompt = payload.get("prompt", "")
    if not isinstance(prompt, str):
        return jsonify({"ok": False, "error": "Please enter a valid text question for Orbit AI.", "retryable": False}), 400
    conv_id = payload.get("conversation_id")
    if conv_id is not None:
        try:
            conv_id = int(conv_id)
        except (TypeError, ValueError):
            conv_id = None

    def event_stream():
        try:
            for event_name, event_payload in stream_orbit_message(current_user, prompt, conv_id):
                yield f"event: {event_name}\ndata: {json.dumps(event_payload)}\n\n"
        except Exception as exc:
            db.session.rollback()
            current_app.logger.error("Orbit AI stream unexpected failure: %s", type(exc).__name__)
            err_payload = {
                "ok": False,
                "status": 500,
                "error": "Orbit AI encountered an unexpected error. Please try again.",
                "retryable": True,
            }
            yield f"event: error\ndata: {json.dumps(err_payload)}\n\n"

    return Response(
        stream_with_context(event_stream()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@orbit_ai_bp.route("/api/orbit-ai/new", methods=["POST"])
@login_required
def new_conversation():
    """Create a fresh Orbit AI conversation for the current user."""
    conv = OrbitConversation(user_id=current_user.id, title="New Career Session")
    db.session.add(conv)
    db.session.commit()
    return jsonify({"ok": True, "conversation": {"id": conv.id, "title": conv.title}})


@orbit_ai_bp.route("/api/orbit-ai/conversations/<int:conv_id>", methods=["GET"])
@login_required
def get_conversation(conv_id: int):
    """Fetch messages for a user-owned conversation."""
    conv = OrbitConversation.query.filter_by(
        id=conv_id, user_id=current_user.id
    ).first()
    if conv is None:
        return jsonify({"ok": False, "error": "Conversation not found."}), 404

    return jsonify(
        {
            "ok": True,
            "conversation": {"id": conv.id, "title": conv.title},
            "messages": [
                {
                    "id": m.id,
                    "role": m.role,
                    "content": m.content,
                    "content_html": str(render_markdown_safe(m.content)) if m.role == "assistant" else None,
                }
                for m in conv.messages
            ],
        }
    )


@orbit_ai_bp.route("/api/orbit-ai/conversations/<int:conv_id>", methods=["DELETE"])
@login_required
def delete_conversation(conv_id: int):
    """Delete a single conversation owned by the current user (cascades messages)."""
    conv = OrbitConversation.query.filter_by(
        id=conv_id, user_id=current_user.id
    ).first()
    if conv is None:
        return jsonify({"ok": False, "error": "Conversation not found."}), 404

    db.session.delete(conv)
    db.session.commit()

    next_conv = (
        OrbitConversation.query.filter_by(user_id=current_user.id)
        .order_by(OrbitConversation.updated_at.desc())
        .first()
    )
    return jsonify(
        {
            "ok": True,
            "deleted_id": conv_id,
            "next_conversation": (
                {"id": next_conv.id, "title": next_conv.title} if next_conv else None
            ),
        }
    )


@orbit_ai_bp.route("/api/orbit-ai/conversations", methods=["DELETE"])
@login_required
def delete_all_conversations():
    """Delete all Orbit AI conversations owned by the current user."""
    convs = OrbitConversation.query.filter_by(user_id=current_user.id).all()
    count = len(convs)
    for conv in convs:
        db.session.delete(conv)
    db.session.commit()
    return jsonify({"ok": True, "deleted_count": count})


@orbit_ai_bp.route("/api/orbit-ai/clear", methods=["POST"])
@login_required
def clear_conversation():
    """Clear messages from the active conversation owned by the current user."""
    payload = get_json_dict()
    raw_conv_id = payload.get("conversation_id")
    try:
        conv_id = int(raw_conv_id) if raw_conv_id not in (None, "") else None
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "Invalid conversation ID."}), 400

    if conv_id:
        conv = OrbitConversation.query.filter_by(
            id=conv_id, user_id=current_user.id
        ).first()
        if conv:
            OrbitMessage.query.filter_by(conversation_id=conv.id).delete()
            conv.title = "New Career Session"
            db.session.commit()
            return jsonify({"ok": True, "conversation_id": conv.id})

    return jsonify({"ok": True, "conversation_id": None})
