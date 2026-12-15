"""Administrator module routes."""

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from app.extensions import db
from app.models import Application, ContactMessage, Job, RecruiterProfile, User
from app.services.security import create_notification, role_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@login_required
@role_required("admin")
def dashboard():
    stats = {
        "total_users": User.query.count(),
        "total_students": User.query.filter_by(role="student").count(),
        "total_recruiters": User.query.filter_by(role="recruiter").count(),
        "active_users": User.query.filter_by(is_active=True).count(),
        "total_jobs": Job.query.count(),
        "open_jobs": Job.query.filter_by(status="open").count(),
        "total_applications": Application.query.count(),
        "shortlisted_applications": Application.query.filter(
            Application.status.in_(["shortlisted", "hired"])
        ).count(),
    }

    recent_users = User.query.order_by(User.created_at.desc()).limit(6).all()
    recent_jobs = Job.query.order_by(Job.created_at.desc()).limit(6).all()
    recent_applications = Application.query.order_by(Application.applied_at.desc()).limit(6).all()

    app_status_counts = {
        Application.STATUS_LABELS[s]: Application.query.filter_by(status=s).count()
        for s in Application.ALLOWED_STATUSES
    }
    job_type_counts = {
        jt: Job.query.filter_by(job_type=jt).count()
        for jt in Job.JOB_TYPES
    }

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        recent_users=recent_users,
        recent_jobs=recent_jobs,
        recent_applications=recent_applications,
        app_status_counts=app_status_counts,
        job_type_counts=job_type_counts,
    )


@admin_bp.route("/students")
@login_required
@role_required("admin")
def manage_students():
    search = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()

    query = User.query.filter_by(role="student")
    if search:
        like_q = f"%{search}%"
        query = query.filter(or_(User.full_name.ilike(like_q), User.email.ilike(like_q)))
    if status == "active":
        query = query.filter_by(is_active=True)
    elif status == "inactive":
        query = query.filter_by(is_active=False)

    students = query.order_by(User.created_at.desc()).all()
    return render_template("admin/students.html", students=students, search=search, status=status)


@admin_bp.route("/recruiters")
@login_required
@role_required("admin")
def manage_recruiters():
    search = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()

    query = User.query.filter_by(role="recruiter").outerjoin(
        RecruiterProfile, RecruiterProfile.user_id == User.id
    )
    if search:
        like_q = f"%{search}%"
        query = query.filter(
            or_(
                User.full_name.ilike(like_q),
                User.email.ilike(like_q),
                RecruiterProfile.company_name.ilike(like_q),
            )
        )
    if status == "active":
        query = query.filter(User.is_active.is_(True))
    elif status == "inactive":
        query = query.filter(User.is_active.is_(False))

    recruiters = query.order_by(User.created_at.desc()).all()
    return render_template("admin/recruiters.html", recruiters=recruiters, search=search, status=status)


@admin_bp.route("/users/<int:user_id>/toggle-active", methods=["POST"])
@login_required
@role_required("admin")
def toggle_user_active(user_id: int):
    user = db.session.get(User, user_id)
    if not user:
        abort(404)
    if user.id == current_user.id or user.role == "admin":
        flash("Administrator accounts cannot be deactivated here.", "warning")
        return redirect(request.referrer or url_for("admin.dashboard"))

    user.is_active = not user.is_active
    state_word = "activated" if user.is_active else "deactivated"
    create_notification(
        user_id=user.id,
        title=f"Account {state_word.title()}",
        message=f"Your SmartHire account has been {state_word} by an administrator.",
        category="account",
    )
    db.session.commit()
    flash(f"Account for {user.full_name} has been {state_word}.", "info")

    if user.role == "recruiter":
        return redirect(url_for("admin.manage_recruiters"))
    return redirect(url_for("admin.manage_students"))


@admin_bp.route("/jobs")
@login_required
@role_required("admin")
def manage_jobs():
    search = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()

    query = Job.query.join(User, Job.recruiter_id == User.id).outerjoin(
        RecruiterProfile, RecruiterProfile.user_id == User.id
    )
    if search:
        like_q = f"%{search}%"
        query = query.filter(
            or_(
                Job.title.ilike(like_q),
                Job.location.ilike(like_q),
                RecruiterProfile.company_name.ilike(like_q),
            )
        )
    if status in Job.STATUSES:
        query = query.filter(Job.status == status)

    jobs = query.order_by(Job.created_at.desc()).all()
    return render_template("admin/jobs.html", jobs=jobs, search=search, status=status)


@admin_bp.route("/jobs/<int:job_id>/toggle-status", methods=["POST"])
@login_required
@role_required("admin")
def toggle_job_status(job_id: int):
    job = db.session.get(Job, job_id)
    if not job:
        abort(404)
    job.status = "closed" if job.status == "open" else "open"
    create_notification(
        user_id=job.recruiter_id,
        title="Job Posting Status Updated",
        message=f"An administrator updated your job '{job.title}' to {job.status}.",
        category="job",
        link_url=url_for("recruiter.manage_jobs"),
    )
    db.session.commit()
    flash(f"Job '{job.title}' is now {job.status}.", "info")
    return redirect(url_for("admin.manage_jobs"))


@admin_bp.route("/jobs/<int:job_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_job(job_id: int):
    job = db.session.get(Job, job_id)
    if not job:
        abort(404)
    title = job.title
    db.session.delete(job)
    db.session.commit()
    flash(f"Job '{title}' was removed by administrator.", "info")
    return redirect(url_for("admin.manage_jobs"))


@admin_bp.route("/applications")
@login_required
@role_required("admin")
def manage_applications():
    status = request.args.get("status", "").strip()
    query = Application.query
    if status and status in Application.ALLOWED_STATUSES:
        query = query.filter_by(status=status)
    applications = query.order_by(Application.applied_at.desc()).all()
    return render_template(
        "admin/applications.html",
        applications=applications,
        status=status,
        allowed_statuses=Application.ALLOWED_STATUSES,
        status_labels=Application.STATUS_LABELS,
    )


@admin_bp.route("/analytics")
@login_required
@role_required("admin")
def analytics():
    role_counts = {
        "Students": User.query.filter_by(role="student").count(),
        "Recruiters": User.query.filter_by(role="recruiter").count(),
        "Admins": User.query.filter_by(role="admin").count(),
    }
    job_type_counts = {jt: Job.query.filter_by(job_type=jt).count() for jt in Job.JOB_TYPES}
    app_status_counts = {
        Application.STATUS_LABELS[s]: Application.query.filter_by(status=s).count()
        for s in Application.ALLOWED_STATUSES
    }
    contact_messages = ContactMessage.query.order_by(ContactMessage.created_at.desc()).limit(10).all()

    return render_template(
        "admin/analytics.html",
        role_counts=role_counts,
        job_type_counts=job_type_counts,
        app_status_counts=app_status_counts,
        contact_messages=contact_messages,
    )
