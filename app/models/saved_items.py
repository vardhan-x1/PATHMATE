"""Saved bookmark models for careers, colleges, and scholarships."""

from __future__ import annotations

from app.extensions import db
from app.models.user import utcnow


class SavedCareer(db.Model):
    __tablename__ = "saved_careers"
    __table_args__ = (
        db.UniqueConstraint("user_id", "career_id", name="uq_saved_careers_user_career"),
        db.Index("ix_saved_careers_user_created", "user_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    career_id = db.Column(
        db.Integer, db.ForeignKey("careers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="saved_careers")
    career = db.relationship("Career", back_populates="saved_by")


class SavedCollege(db.Model):
    __tablename__ = "saved_colleges"
    __table_args__ = (
        db.UniqueConstraint("user_id", "college_id", name="uq_saved_colleges_user_college"),
        db.Index("ix_saved_colleges_user_created", "user_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    college_id = db.Column(
        db.Integer, db.ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="saved_colleges")
    college = db.relationship("College", back_populates="saved_by")


class SavedScholarship(db.Model):
    __tablename__ = "saved_scholarships"
    __table_args__ = (
        db.UniqueConstraint(
            "user_id", "scholarship_id", name="uq_saved_scholarships_user_scholarship"
        ),
        db.Index("ix_saved_scholarships_user_created", "user_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scholarship_id = db.Column(
        db.Integer,
        db.ForeignKey("scholarships.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="saved_scholarships")
    scholarship = db.relationship("Scholarship", back_populates="saved_by")
