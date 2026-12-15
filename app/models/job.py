from datetime import date, datetime, timezone
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class Job(db.Model):
    """Job posting created by a recruiter."""

    __tablename__ = "jobs"

    JOB_TYPES = ("Full-Time", "Part-Time", "Internship", "Contract", "Remote")
    EXPERIENCE_LEVELS = (
        "Fresher / Entry Level",
        "0-1 Years",
        "1-3 Years",
        "3-5 Years",
        "5+ Years",
    )
    STATUSES = ("open", "closed")

    id = db.Column(db.Integer, primary_key=True)
    recruiter_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(150), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    requirements = db.Column(db.Text, default="")
    required_skills = db.Column(db.Text, default="")
    location = db.Column(db.String(120), nullable=False, index=True)
    salary_range = db.Column(db.String(80), default="")
    job_type = db.Column(db.String(40), nullable=False, default="Full-Time", index=True)
    experience_level = db.Column(db.String(60), nullable=False, default="Fresher / Entry Level")
    deadline = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="open", index=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    recruiter = db.relationship("User", back_populates="posted_jobs")
    applications = db.relationship(
        "Application",
        back_populates="job",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    @property
    def required_skills_list(self) -> list[str]:
        if not self.required_skills:
            return []
        seen = set()
        result = []
        for item in self.required_skills.split(","):
            cleaned = " ".join(item.strip().split())
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                result.append(cleaned)
        return result

    @property
    def company_name(self) -> str:
        if self.recruiter and self.recruiter.recruiter_profile:
            return self.recruiter.recruiter_profile.company_name
        return self.recruiter.full_name if self.recruiter else "Company"

    @property
    def company_logo(self) -> str | None:
        if self.recruiter and self.recruiter.recruiter_profile and self.recruiter.recruiter_profile.logo_filename:
            return self.recruiter.recruiter_profile.logo_filename
        return None

    @property
    def is_expired(self) -> bool:
        return bool(self.deadline and self.deadline < date.today())

    @property
    def is_accepting_applications(self) -> bool:
        return self.status == "open" and not self.is_expired and (self.recruiter.is_active if self.recruiter else False)

    @property
    def applicant_count(self) -> int:
        return self.applications.count()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "recruiter_id": self.recruiter_id,
            "company_name": self.company_name,
            "title": self.title,
            "description": self.description,
            "requirements": self.requirements or "",
            "required_skills": self.required_skills_list,
            "location": self.location,
            "salary_range": self.salary_range or "Not disclosed",
            "job_type": self.job_type,
            "experience_level": self.experience_level,
            "deadline": self.deadline.isoformat() if self.deadline else None,
            "status": self.status,
            "is_accepting_applications": self.is_accepting_applications,
            "applicant_count": self.applicant_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:
        return f"<Job {self.id}: {self.title}>"


class Application(db.Model):
    """Job application submitted by a student for a job posting."""

    __tablename__ = "applications"

    ALLOWED_STATUSES = (
        "pending",
        "under_review",
        "shortlisted",
        "rejected",
        "hired",
    )

    STATUS_LABELS = {
        "pending": "Pending",
        "under_review": "Under Review",
        "shortlisted": "Shortlisted",
        "rejected": "Rejected",
        "hired": "Hired",
    }

    STATUS_BADGES = {
        "pending": "secondary",
        "under_review": "info",
        "shortlisted": "primary",
        "rejected": "danger",
        "hired": "success",
    }

    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    cover_letter = db.Column(db.Text, default="")
    status = db.Column(db.String(30), nullable=False, default="pending", index=True)
    match_score = db.Column(db.Float, nullable=True)
    recruiter_notes = db.Column(db.Text, default="")
    applied_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("job_id", "student_id", name="uq_application_job_student"),
    )

    job = db.relationship("Job", back_populates="applications")
    student = db.relationship("User", back_populates="applications")

    @property
    def status_label(self) -> str:
        return self.STATUS_LABELS.get(self.status, self.status.replace("_", " ").title())

    @property
    def status_badge(self) -> str:
        return self.STATUS_BADGES.get(self.status, "secondary")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "job_id": self.job_id,
            "job_title": self.job.title if self.job else None,
            "company_name": self.job.company_name if self.job else None,
            "student_id": self.student_id,
            "student_name": self.student.full_name if self.student else None,
            "student_email": self.student.email if self.student else None,
            "cover_letter": self.cover_letter or "",
            "status": self.status,
            "status_label": self.status_label,
            "match_score": self.match_score,
            "recruiter_notes": self.recruiter_notes or "",
            "applied_at": self.applied_at.isoformat() if self.applied_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:
        return f"<Application {self.id}: job={self.job_id} student={self.student_id} ({self.status})>"
