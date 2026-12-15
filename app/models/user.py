import json
from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    """Core user account supporting student, recruiter, and admin roles."""

    __tablename__ = "users"

    VALID_ROLES = ("student", "recruiter", "admin")

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False, index=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)

    # Relationships
    student_profile = db.relationship(
        "StudentProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    recruiter_profile = db.relationship(
        "RecruiterProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    posted_jobs = db.relationship(
        "Job",
        back_populates="recruiter",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    applications = db.relationship(
        "Application",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    notifications = db.relationship(
        "Notification",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def has_role(self, *roles: str) -> bool:
        return self.role in roles

    @property
    def unread_notifications_count(self) -> int:
        return self.notifications.filter_by(is_read=False).count()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
        }

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


class StudentProfile(db.Model):
    """Extended profile for students and job seekers."""

    __tablename__ = "student_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    headline = db.Column(db.String(180), default="")
    phone = db.Column(db.String(30), default="")
    location = db.Column(db.String(120), default="")
    bio = db.Column(db.Text, default="")
    skills = db.Column(db.Text, default="")
    education_json = db.Column(db.Text, default="[]")
    experience_json = db.Column(db.Text, default="[]")
    projects_json = db.Column(db.Text, default="[]")
    certifications_json = db.Column(db.Text, default="[]")
    resume_filename = db.Column(db.String(255), nullable=True)
    resume_original_name = db.Column(db.String(255), nullable=True)
    resume_uploaded_at = db.Column(db.DateTime(timezone=True), nullable=True)
    linkedin_url = db.Column(db.String(255), default="")
    github_url = db.Column(db.String(255), default="")
    portfolio_url = db.Column(db.String(255), default="")
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = db.relationship("User", back_populates="student_profile")

    @staticmethod
    def _safe_json_list(raw: str | None) -> list:
        if not raw:
            return []
        try:
            data = json.loads(raw)
            return data if isinstance(data, list) else []
        except (ValueError, TypeError):
            return []

    @property
    def education(self) -> list:
        return self._safe_json_list(self.education_json)

    @education.setter
    def education(self, items: list) -> None:
        self.education_json = json.dumps(items or [])

    @property
    def experience(self) -> list:
        return self._safe_json_list(self.experience_json)

    @experience.setter
    def experience(self, items: list) -> None:
        self.experience_json = json.dumps(items or [])

    @property
    def projects(self) -> list:
        return self._safe_json_list(self.projects_json)

    @projects.setter
    def projects(self, items: list) -> None:
        self.projects_json = json.dumps(items or [])

    @property
    def certifications(self) -> list:
        return self._safe_json_list(self.certifications_json)

    @certifications.setter
    def certifications(self, items: list) -> None:
        self.certifications_json = json.dumps(items or [])

    @property
    def skills_list(self) -> list[str]:
        if not self.skills:
            return []
        seen = set()
        result = []
        for item in self.skills.split(","):
            cleaned = " ".join(item.strip().split())
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                result.append(cleaned)
        return result

    @property
    def completion_percentage(self) -> int:
        checks = [
            bool((self.headline or "").strip()),
            bool((self.phone or "").strip()),
            bool((self.location or "").strip()),
            bool((self.bio or "").strip()),
            bool(self.skills_list),
            bool(self.education),
            bool(self.experience or self.projects),
            bool(self.certifications),
            bool(self.resume_filename),
            bool((self.linkedin_url or "").strip() or (self.github_url or "").strip() or (self.portfolio_url or "").strip()),
        ]
        return int(round((sum(checks) / len(checks)) * 100))

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "full_name": self.user.full_name if self.user else None,
            "email": self.user.email if self.user else None,
            "headline": self.headline or "",
            "phone": self.phone or "",
            "location": self.location or "",
            "bio": self.bio or "",
            "skills": self.skills_list,
            "education": self.education,
            "experience": self.experience,
            "projects": self.projects,
            "certifications": self.certifications,
            "has_resume": bool(self.resume_filename),
            "resume_original_name": self.resume_original_name,
            "linkedin_url": self.linkedin_url or "",
            "github_url": self.github_url or "",
            "portfolio_url": self.portfolio_url or "",
            "completion_percentage": self.completion_percentage,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class RecruiterProfile(db.Model):
    """Company profile for recruiters."""

    __tablename__ = "recruiter_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    company_name = db.Column(db.String(150), nullable=False)
    company_tagline = db.Column(db.String(200), default="")
    company_description = db.Column(db.Text, default="")
    industry = db.Column(db.String(100), default="")
    company_size = db.Column(db.String(50), default="")
    company_website = db.Column(db.String(255), default="")
    company_location = db.Column(db.String(120), default="")
    logo_filename = db.Column(db.String(255), nullable=True)
    phone = db.Column(db.String(30), default="")
    is_verified = db.Column(db.Boolean, default=True, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = db.relationship("User", back_populates="recruiter_profile")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "recruiter_name": self.user.full_name if self.user else None,
            "company_name": self.company_name,
            "company_tagline": self.company_tagline or "",
            "company_description": self.company_description or "",
            "industry": self.industry or "",
            "company_size": self.company_size or "",
            "company_website": self.company_website or "",
            "company_location": self.company_location or "",
            "logo_url": f"/static/uploads/logos/{self.logo_filename}" if self.logo_filename else None,
            "phone": self.phone or "",
            "is_verified": self.is_verified,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
