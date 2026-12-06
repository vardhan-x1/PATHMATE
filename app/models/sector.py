"""Sector ORM model."""

from __future__ import annotations

from app.extensions import db


class Sector(db.Model):
    """Career sector with PATHMATE estimated assessment ratings and matching profile."""

    __tablename__ = "sectors"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False, unique=True)
    slug = db.Column(db.String(150), nullable=False, unique=True, index=True)
    icon = db.Column(db.String(64), nullable=False, default="compass")
    short_description = db.Column(db.String(320), nullable=False)
    description = db.Column(db.Text, nullable=False)
    future_opportunities = db.Column(db.Text, nullable=False)
    skills_overview_json = db.Column(db.JSON, nullable=False, default=list)
    matching_profile_json = db.Column(db.JSON, nullable=False, default=dict)
    future_demand_rating = db.Column(db.Float, nullable=False)
    automation_exposure_rating = db.Column(db.Float, nullable=False)
    opportunities_rating = db.Column(db.Float, nullable=False)
    stability_rating = db.Column(db.Float, nullable=False)
    overall_rating = db.Column(db.Float, nullable=False)
    source = db.Column(db.String(255), nullable=False)
    verification_status = db.Column(
        db.String(64), nullable=False, default="pathmate_estimate"
    )
    last_verified_at = db.Column(db.String(32), nullable=False)

    careers = db.relationship(
        "Career",
        back_populates="sector",
        cascade="all, delete-orphan",
        order_by="Career.title",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "icon": self.icon,
            "short_description": self.short_description,
            "description": self.description,
            "future_opportunities": self.future_opportunities,
            "skills_overview": self.skills_overview_json or [],
            "future_demand_rating": self.future_demand_rating,
            "automation_exposure_rating": self.automation_exposure_rating,
            "opportunities_rating": self.opportunities_rating,
            "stability_rating": self.stability_rating,
            "overall_rating": self.overall_rating,
            "source": self.source,
            "verification_status": self.verification_status,
            "last_verified_at": self.last_verified_at,
        }
