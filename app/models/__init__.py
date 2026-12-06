"""Export all SQLAlchemy ORM models for Alembic/Flask-Migrate discovery."""

from app.models.career import Career
from app.models.college import College
from app.models.orbit import OrbitConversation, OrbitMessage
from app.models.saved_items import SavedCareer, SavedCollege, SavedScholarship
from app.models.scholarship import Scholarship
from app.models.sector import Sector
from app.models.user import (
    InterestQuestionnaire,
    OTPVerification,
    PasswordResetToken,
    User,
    UserProfile,
)

__all__ = [
    "User",
    "UserProfile",
    "OTPVerification",
    "PasswordResetToken",
    "InterestQuestionnaire",
    "Sector",
    "Career",
    "College",
    "Scholarship",
    "SavedCareer",
    "SavedCollege",
    "SavedScholarship",
    "OrbitConversation",
    "OrbitMessage",
]
