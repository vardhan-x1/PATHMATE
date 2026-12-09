"""College ORM model."""

from __future__ import annotations

import re

from app.extensions import db

_URL_RE = re.compile(r"(https?://[^\s)]+)")


def infer_education_levels(courses: list[str]) -> list[str]:
    """Derive normalized education levels offered from structured course strings."""
    levels: list[str] = []
    joined = " | ".join(c.lower() for c in (courses or []))
    if any(k in joined for k in ("intermediate", "mpc", "bipc", "mec", "cec", "hec")):
        levels.append("Intermediate (10+2)")
    if any(k in joined for k in ("diploma", "polytechnic", "gnm", "d.pharm", "dmlt", "cpl")):
        levels.append("Diploma / Polytechnic")
    if any(
        k in joined
        for k in (
            "b.tech", "b.e.", "mbbs", "bds", "bpt", "b.sc", "b.com", "bba", "bms",
            "bca", "b.des", "b.ftech", "b.f.tech", "b.arch", "b.plan", "b.pharm",
            "ba llb", "bba llb", "llb", "b.a.", "b.a ", "bfa", "b.v.sc", "b.f.sc",
            "b.optom", "bhm", "bhmct", "bs ", "bs-ms", "bsw", "b.el.ed", "ipm",
            "ipl (", "b.chem", "integrated", "b.p.ed", "b.p.e.s", "pharm.d",
        )
    ):
        levels.append("Undergraduate")
    if any(
        k in joined
        for k in (
            "m.tech", "m.sc", "m.s.", "mba", "pgdm", "pgp", "md/ms", "dm/mch", "llm",
            "m.des", "m.pharm", "ms (pharm)", "m.s. (pharm)", "mpp", "mha", "mhm",
            "m.com", "m.a.", "dual degree", "m.arch", "m.plan", "mfa", "m.p.ed",
            "m.p.e.s", "pg diploma", "apppa",
        )
    ):
        levels.append("Postgraduate")
    return levels or ["Undergraduate"]


def extract_source_url(source: str, fallback_url: str) -> str:
    match = _URL_RE.search(source or "")
    return match.group(1) if match else fallback_url


class College(db.Model):
    """College / institution directory entry with provenance & verification metadata."""

    __tablename__ = "colleges"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, index=True)
    slug = db.Column(db.String(200), nullable=False, unique=True, index=True)
    state = db.Column(db.String(100), nullable=False, index=True)
    city = db.Column(db.String(100), nullable=False, index=True)
    location = db.Column(db.String(220), nullable=False)
    courses_json = db.Column(db.JSON, nullable=False, default=list)
    career_paths_json = db.Column(db.JSON, nullable=False, default=list)
    annual_fee_min = db.Column(db.Integer, nullable=False)
    annual_fee_max = db.Column(db.Integer, nullable=False)
    college_type = db.Column(db.String(64), nullable=False, index=True)
    admission_requirements = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text, nullable=False)
    rating = db.Column(db.Float, nullable=False, index=True)
    official_website = db.Column(db.String(255), nullable=False)
    source = db.Column(db.String(255), nullable=False)
    verification_status = db.Column(
        db.String(64), nullable=False, default="sample_development"
    )
    last_verified_at = db.Column(db.String(32), nullable=False)

    saved_by = db.relationship(
        "SavedCollege",
        back_populates="college",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def to_dict(self, is_saved: bool = False) -> dict:
        courses = self.courses_json or []
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "state": self.state,
            "city": self.city,
            "location": self.location,
            "courses": courses,
            "education_levels": infer_education_levels(courses),
            "career_paths": self.career_paths_json or [],
            "annual_fee_min": self.annual_fee_min,
            "annual_fee_max": self.annual_fee_max,
            "college_type": self.college_type,
            "admission_requirements": self.admission_requirements,
            "description": self.description,
            "rating": self.rating,
            "official_website": self.official_website,
            "source": self.source,
            "source_url": extract_source_url(self.source, self.official_website),
            "verification_status": self.verification_status,
            "last_verified_at": self.last_verified_at,
            "is_saved": is_saved,
        }
