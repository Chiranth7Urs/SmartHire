"""Shared query helpers for searching and filtering job postings."""

from __future__ import annotations

from sqlalchemy import or_
from app.models.job import Job
from app.models.user import User, RecruiterProfile


def filter_jobs_query(
    *,
    keyword: str = "",
    company: str = "",
    location: str = "",
    job_type: str = "",
    skill: str = "",
    only_open: bool = True,
):
    """Build a SQLAlchemy query for Job listings with optional search filters."""
    query = (
        Job.query.join(User, Job.recruiter_id == User.id)
        .outerjoin(RecruiterProfile, RecruiterProfile.user_id == User.id)
        .filter(User.is_active.is_(True))
    )

    if only_open:
        query = query.filter(Job.status == "open")

    kw = (keyword or "").strip()
    if kw:
        like_kw = f"%{kw}%"
        query = query.filter(
            or_(
                Job.title.ilike(like_kw),
                Job.description.ilike(like_kw),
                Job.required_skills.ilike(like_kw),
                RecruiterProfile.company_name.ilike(like_kw),
            )
        )

    comp = (company or "").strip()
    if comp:
        query = query.filter(RecruiterProfile.company_name.ilike(f"%{comp}%"))

    loc = (location or "").strip()
    if loc:
        query = query.filter(Job.location.ilike(f"%{loc}%"))

    jt = (job_type or "").strip()
    if jt and jt in Job.JOB_TYPES:
        query = query.filter(Job.job_type == jt)

    sk = (skill or "").strip()
    if sk:
        query = query.filter(Job.required_skills.ilike(f"%{sk}%"))

    return query.order_by(Job.created_at.desc())
