"""Scholarship ORM model."""

from __future__ import annotations

from app.extensions import db


class Scholarship(db.Model):
    """Structured scholarship scheme for deterministic eligibility matching."""

    __tablename__ = "scholarships"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(220), nullable=False, unique=True)
    slug = db.Column(db.String(220), nullable=False, unique=True, index=True)
    provider = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=False)
    education_levels_json = db.Column(db.JSON, nullable=False, default=list)
    courses_json = db.Column(db.JSON, nullable=False, default=list)
    eligibility_json = db.Column(db.JSON, nullable=False, default=dict)
    family_income_limit = db.Column(db.Integer, nullable=True)
    award_amount_min = db.Column(db.Integer, nullable=True)
    award_amount_max = db.Column(db.Integer, nullable=True)
    award_summary = db.Column(db.String(255), nullable=False)
    required_documents_json = db.Column(db.JSON, nullable=False, default=list)
    deadline = db.Column(db.String(120), nullable=False)
    official_application_url = db.Column(db.String(255), nullable=False)
    source = db.Column(db.String(255), nullable=False)
    verification_status = db.Column(
        db.String(64), nullable=False, default="portal_reference"
    )
    last_verified_at = db.Column(db.String(32), nullable=False)

    saved_by = db.relationship(
        "SavedScholarship",
        back_populates="scholarship",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def to_dict(self, is_saved: bool = False) -> dict:
        elig = self.eligibility_json or {}
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "provider": self.provider,
            "description": self.description,
            "education_levels": self.education_levels_json or [],
            "courses": self.courses_json or [],
            "eligibility": elig,
            "family_income_limit": self.family_income_limit,
            "award_amount_min": self.award_amount_min,
            "award_amount_max": self.award_amount_max,
            "award_summary": self.award_summary,
            "required_documents": self.required_documents_json or [],
            "application_frequency": elig.get("application_frequency", "Annual (Recurring)"),
            "deadline": self.deadline,
            "official_application_url": self.official_application_url,
            "source": self.source,
            "source_url": elig.get("source_url", self.official_application_url),
            "verification_status": self.verification_status,
            "last_verified_at": self.last_verified_at,
            "is_saved": is_saved,
        }
