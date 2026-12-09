"""ORM models for users, profiles, OTP verifications, and interest questionnaires."""

from __future__ import annotations

from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


def utcnow() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Normalize naive datetimes (e.g., from SQLite) to UTC-aware."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class User(UserMixin, db.Model):
    """Registered student account."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), nullable=False, index=True)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_verified = db.Column(db.Boolean, nullable=False, default=True)
    session_version = db.Column(db.Integer, nullable=False, default=1, server_default="1")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    profile = db.relationship(
        "UserProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    questionnaires = db.relationship(
        "InterestQuestionnaire",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="InterestQuestionnaire.updated_at.desc()",
    )
    saved_careers = db.relationship(
        "SavedCareer",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="SavedCareer.created_at.desc()",
    )
    saved_colleges = db.relationship(
        "SavedCollege",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="SavedCollege.created_at.desc()",
    )
    saved_scholarships = db.relationship(
        "SavedScholarship",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="SavedScholarship.created_at.desc()",
    )
    orbit_conversations = db.relationship(
        "OrbitConversation",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="OrbitConversation.updated_at.desc()",
    )
    password_reset_tokens = db.relationship(
        "PasswordResetToken",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def get_id(self) -> str:
        """Encode user ID with session_version so resets invalidate old sessions."""
        return f"{self.id}:{self.session_version or 1}"

    def set_password(self, raw_password: str) -> None:
        """Hash and store password securely."""
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Verify plaintext password against stored hash."""
        return check_password_hash(self.password_hash, raw_password)

    @property
    def avatar_letter(self) -> str:
        """First letter of the user's username for profile avatar."""
        cleaned = (self.username or "").strip()
        return cleaned[0].upper() if cleaned else "P"


class UserProfile(db.Model):
    """Student academic profile & preferences."""

    __tablename__ = "user_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    education_level = db.Column(db.String(100), nullable=True)
    current_course = db.Column(db.String(150), nullable=True)
    state = db.Column(db.String(100), nullable=True)
    city = db.Column(db.String(100), nullable=True)
    interests_json = db.Column(db.JSON, nullable=False, default=list)
    bio = db.Column(db.Text, nullable=True)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    user = db.relationship("User", back_populates="profile")


class OTPVerification(db.Model):
    """Hashed OTP records for registration and email-change verification."""

    __tablename__ = "otp_verifications"
    __table_args__ = (
        db.Index("ix_otp_verifications_email_purpose", "email", "purpose", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), nullable=False, index=True)
    purpose = db.Column(db.String(32), nullable=False, default="register")
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
    )
    otp_hash = db.Column(db.String(255), nullable=False)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    resend_available_at = db.Column(db.DateTime(timezone=True), nullable=False)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    verified = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


class InterestQuestionnaire(db.Model):
    """Stored interest questionnaire responses and deterministic matching results."""

    __tablename__ = "interest_questionnaires"
    __table_args__ = (
        db.Index("ix_interest_questionnaires_user_updated", "user_id", "updated_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    responses_json = db.Column(db.JSON, nullable=False, default=dict)
    results_json = db.Column(db.JSON, nullable=False, default=list)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    user = db.relationship("User", back_populates="questionnaires")


class PasswordResetToken(db.Model):
    """Single-use, time-limited, SHA-256 hashed password reset tokens."""

    __tablename__ = "password_reset_tokens"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash = db.Column(db.String(128), nullable=False, unique=True, index=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    used_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="password_reset_tokens")
