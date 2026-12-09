"""Career ORM model."""

from __future__ import annotations

from app.extensions import db


class Career(db.Model):
    """Individual career path belonging to a Sector."""

    __tablename__ = "careers"
    __table_args__ = (
        db.Index("ix_careers_featured_rating", "is_featured", "overall_rating"),
    )

    id = db.Column(db.Integer, primary_key=True)
    sector_id = db.Column(
        db.Integer,
        db.ForeignKey("sectors.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(150), nullable=False, index=True)
    slug = db.Column(db.String(150), nullable=False, unique=True, index=True)
    is_featured = db.Column(db.Boolean, nullable=False, default=False, index=True)
    description = db.Column(db.Text, nullable=False)
    entry_salary_min = db.Column(db.Integer, nullable=False)
    entry_salary_max = db.Column(db.Integer, nullable=False)
    mid_salary_min = db.Column(db.Integer, nullable=False)
    mid_salary_max = db.Column(db.Integer, nullable=False)
    education_requirements = db.Column(db.Text, nullable=False)
    skills_json = db.Column(db.JSON, nullable=False, default=list)
    certifications_json = db.Column(db.JSON, nullable=False, default=list)
    roadmap_json = db.Column(db.JSON, nullable=False, default=list)
    stress_level = db.Column(db.String(32), nullable=False)
    work_timings = db.Column(db.String(120), nullable=False)
    work_environment = db.Column(db.String(120), nullable=False)
    future_demand_rating = db.Column(db.Float, nullable=False)
    automation_exposure_rating = db.Column(db.Float, nullable=False)
    overall_rating = db.Column(db.Float, nullable=False, index=True)
    source = db.Column(db.String(255), nullable=False)
    verification_status = db.Column(
        db.String(64), nullable=False, default="pathmate_estimate"
    )
    last_verified_at = db.Column(db.String(32), nullable=False)

    sector = db.relationship("Sector", back_populates="careers")
    saved_by = db.relationship(
        "SavedCareer",
        back_populates="career",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def to_dict(self, is_saved: bool = False) -> dict:
        return {
            "id": self.id,
            "sector_id": self.sector_id,
            "sector_name": self.sector.name if self.sector else "",
            "sector_slug": self.sector.slug if self.sector else "",
            "title": self.title,
            "slug": self.slug,
            "is_featured": self.is_featured,
            "description": self.description,
            "entry_salary_min": self.entry_salary_min,
            "entry_salary_max": self.entry_salary_max,
            "mid_salary_min": self.mid_salary_min,
            "mid_salary_max": self.mid_salary_max,
            "education_requirements": self.education_requirements,
            "skills": self.skills_json or [],
            "certifications": self.certifications_json or [],
            "roadmap": self.roadmap_json or [],
            "stress_level": self.stress_level,
            "work_timings": self.work_timings,
            "work_environment": self.work_environment,
            "future_demand_rating": self.future_demand_rating,
            "automation_exposure_rating": self.automation_exposure_rating,
            "overall_rating": self.overall_rating,
            "source": self.source,
            "verification_status": self.verification_status,
            "last_verified_at": self.last_verified_at,
            "is_saved": is_saved,
        }
