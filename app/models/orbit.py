"""Orbit AI conversation and message models."""

from __future__ import annotations

from app.extensions import db
from app.models.user import utcnow


class OrbitConversation(db.Model):
    """Per-user Orbit AI chat thread."""

    __tablename__ = "orbit_conversations"
    __table_args__ = (
        db.Index("ix_orbit_conversations_user_updated", "user_id", "updated_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(160), nullable=False, default="New Career Session")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    user = db.relationship("User", back_populates="orbit_conversations")
    messages = db.relationship(
        "OrbitMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="OrbitMessage.created_at.asc(), OrbitMessage.id.asc()",
    )


class OrbitMessage(db.Model):
    """Individual user or assistant turn in an OrbitConversation."""

    __tablename__ = "orbit_messages"
    __table_args__ = (
        db.Index("ix_orbit_messages_conv_created", "conversation_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(
        db.Integer,
        db.ForeignKey("orbit_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role = db.Column(db.String(16), nullable=False)  # "user" | "assistant"
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    conversation = db.relationship("OrbitConversation", back_populates="messages")
