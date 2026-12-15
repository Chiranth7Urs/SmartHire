"""Student / Job Seeker module routes."""

from datetime import datetime, timezone
from pathlib import Path
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user, login_required, logout_user

from app.extensions import db
from app.forms import (
    ApplicationForm,
    ChangePasswordForm,
    ResumeUploadForm,
    StudentProfileForm,
)
from app.models import Application, Job, Notification, StudentProfile
from app.services.job_queries import filter_jobs_query
from app.services.matching import calculate_skill_match, get_recommended_jobs_for_student
from app.services.security import (
    create_notification,
    remove_stored_resume,
    role_required,
    validate_and_save_resume,
)

student_bp = Blueprint("student", __name__, url_prefix="/student")


def _ensure_student_profile() -> StudentProfile:
    profile = current_user.student_profile
    if not profile:
        profile = StudentProfile(user_id=current_user.id)
        db.session.add(profile)
        db.session.commit()
    return profile


def _extract_entries(field_names: list[str], required_key: str) -> list[dict]:
    """Extract repeatable dynamic form rows from POST form data."""
    columns = {name: request.form.getlist(f"{name}[]") for name in field_names}
    max_len = max((len(v) for v in columns.values()), default=0)
    entries = []
    for idx in range(max_len):
        item = {}
        for name in field_names:
            vals = columns[name]
            item[name] = vals[idx].strip() if idx < len(vals) else ""
        if item.get(required_key):
            entries.append(item)
    return entries


@student_bp.route("/dashboard")
@login_required
@role_required("student")
def dashboard():
    profile = _ensure_student_profile()
    applications = (
        Application.query.filter_by(student_id=current_user.id)
        .order_by(Application.applied_at.desc())
        .all()
    )

    total_apps = len(applications)
    pending_apps = sum(1 for a in applications if a.status in ("pending", "under_review"))
    shortlisted_apps = sum(1 for a in applications if a.status in ("shortlisted", "hired"))

    status_counts = {
        "Pending": sum(1 for a in applications if a.status == "pending"),
        "Under Review": sum(1 for a in applications if a.status == "under_review"),
        "Shortlisted": sum(1 for a in applications if a.status == "shortlisted"),
        "Hired": sum(1 for a in applications if a.status == "hired"),
        "Rejected": sum(1 for a in applications if a.status == "rejected"),
    }

    open_jobs = filter_jobs_query(only_open=True).all()
    recommended = get_recommended_jobs_for_student(profile, open_jobs, limit=4)
    recent_jobs = open_jobs[:5]

    recent_notifications = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(5)
        .all()
    )

    return render_template(
        "student/dashboard.html",
        profile=profile,
        stats={
            "completion": profile.completion_percentage,
            "total_applications": total_apps,
            "pending_applications": pending_apps,
            "shortlisted_applications": shortlisted_apps,
        },
        status_counts=status_counts,
        recommended_jobs=recommended,
        recent_jobs=recent_jobs,
        recent_applications=applications[:5],
        recent_notifications=recent_notifications,
    )


@student_bp.route("/profile")
@login_required
@role_required("student")
def profile():
    profile_obj = _ensure_student_profile()
    return render_template("student/profile.html", profile=profile_obj)


@student_bp.route("/profile/edit", methods=["GET", "POST"])
@login_required
@role_required("student")
def edit_profile():
    profile_obj = _ensure_student_profile()
    form = StudentProfileForm(obj=profile_obj)

    if request.method == "GET":
        form.full_name.data = current_user.full_name

    if form.validate_on_submit():
        current_user.full_name = form.full_name.data.strip()
        profile_obj.headline = (form.headline.data or "").strip()
        profile_obj.phone = (form.phone.data or "").strip()
        profile_obj.location = (form.location.data or "").strip()
        profile_obj.bio = (form.bio.data or "").strip()
        profile_obj.skills = (form.skills.data or "").strip()
        profile_obj.linkedin_url = (form.linkedin_url.data or "").strip()
        profile_obj.github_url = (form.github_url.data or "").strip()
        profile_obj.portfolio_url = (form.portfolio_url.data or "").strip()

        profile_obj.education = _extract_entries(["degree", "institution", "year", "grade"], "degree")
        profile_obj.experience = _extract_entries(["title", "company", "duration", "description"], "title")
        profile_obj.projects = _extract_entries(["name", "tech_stack", "url", "description"], "name")
        profile_obj.certifications = _extract_entries(["name", "issuer", "year"], "name")

        db.session.commit()
        flash("Your profile has been updated.", "success")
        return redirect(url_for("student.profile"))

    return render_template("student/edit_profile.html", form=form, profile=profile_obj)


@student_bp.route("/resume", methods=["GET", "POST"])
@login_required
@role_required("student")
def resume():
    profile_obj = _ensure_student_profile()
    form = ResumeUploadForm()

    if form.validate_on_submit():
        try:
            stored_name, original_name = validate_and_save_resume(form.resume.data)
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("student/resume.html", form=form, profile=profile_obj), 400

        if profile_obj.resume_filename:
            remove_stored_resume(profile_obj.resume_filename)

        profile_obj.resume_filename = stored_name
        profile_obj.resume_original_name = original_name
        profile_obj.resume_uploaded_at = datetime.now(timezone.utc)
        db.session.commit()
        flash("Resume uploaded and validated successfully.", "success")
        return redirect(url_for("student.resume"))

    return render_template("student/resume.html", form=form, profile=profile_obj)


@student_bp.route("/resume/download")
@login_required
@role_required("student")
def download_resume():
    profile_obj = _ensure_student_profile()
    if not profile_obj.resume_filename:
        flash("You have not uploaded a resume yet.", "warning")
        return redirect(url_for("student.resume"))

    upload_dir = Path(current_app.config["RESUME_UPLOAD_FOLDER"])
    filename = Path(profile_obj.resume_filename).name
    if not (upload_dir / filename).exists():
        flash("Resume file was not found on the server.", "danger")
        return redirect(url_for("student.resume"))

    return send_from_directory(
        str(upload_dir),
        filename,
        as_attachment=True,
        download_name=profile_obj.resume_original_name or "resume.pdf",
    )


@student_bp.route("/resume/delete", methods=["POST"])
@login_required
@role_required("student")
def delete_resume():
    profile_obj = _ensure_student_profile()
    if profile_obj.resume_filename:
        remove_stored_resume(profile_obj.resume_filename)
        profile_obj.resume_filename = None
        profile_obj.resume_original_name = None
        profile_obj.resume_uploaded_at = None
        db.session.commit()
        flash("Your resume has been removed.", "info")
    return redirect(url_for("student.resume"))


@student_bp.route("/jobs")
@login_required
@role_required("student")
def browse_jobs():
    profile_obj = _ensure_student_profile()
    keyword = request.args.get("q", "").strip()
    company = request.args.get("company", "").strip()
    location = request.args.get("location", "").strip()
    job_type = request.args.get("job_type", "").strip()
    skill = request.args.get("skill", "").strip()

    jobs = filter_jobs_query(
        keyword=keyword,
        company=company,
        location=location,
        job_type=job_type,
        skill=skill,
        only_open=True,
    ).all()

    match_map = {
        job.id: calculate_skill_match(profile_obj.skills_list, job.required_skills_list)
        for job in jobs
    }
    applied_job_ids = {
        app.job_id for app in Application.query.filter_by(student_id=current_user.id).all()
    }

    return render_template(
        "student/jobs.html",
        jobs=jobs,
        job_types=Job.JOB_TYPES,
        filters={
            "q": keyword,
            "company": company,
            "location": location,
            "job_type": job_type,
            "skill": skill,
        },
        match_map=match_map,
        applied_job_ids=applied_job_ids,
    )


@student_bp.route("/recommended-jobs")
@login_required
@role_required("student")
def recommended_jobs():
    profile_obj = _ensure_student_profile()
    open_jobs = filter_jobs_query(only_open=True).all()
    ranked = get_recommended_jobs_for_student(profile_obj, open_jobs)
    applied_job_ids = {
        app.job_id for app in Application.query.filter_by(student_id=current_user.id).all()
    }
    return render_template(
        "student/recommended_jobs.html",
        profile=profile_obj,
        ranked_jobs=ranked,
        applied_job_ids=applied_job_ids,
    )


@student_bp.route("/jobs/<int:job_id>/apply", methods=["POST"])
@login_required
@role_required("student")
def apply_job(job_id: int):
    job = db.session.get(Job, job_id)
    if not job:
        abort(404)

    if not job.is_accepting_applications:
        flash("This job is closed or past its application deadline.", "warning")
        return redirect(url_for("public.job_detail", job_id=job.id))

    existing = Application.query.filter_by(job_id=job.id, student_id=current_user.id).first()
    if existing:
        flash("You have already applied for this position.", "info")
        return redirect(url_for("student.application_detail", app_id=existing.id))

    form = ApplicationForm()
    if not form.validate_on_submit():
        flash("Please review your application details and try again.", "danger")
        return redirect(url_for("public.job_detail", job_id=job.id))

    profile_obj = _ensure_student_profile()
    match = calculate_skill_match(profile_obj.skills_list, job.required_skills_list)

    application = Application(
        job_id=job.id,
        student_id=current_user.id,
        cover_letter=(form.cover_letter.data or "").strip(),
        status="pending",
        match_score=match["match_percentage"],
    )
    db.session.add(application)
    db.session.flush()

    create_notification(
        user_id=job.recruiter_id,
        title="New Job Application",
        message=f"{current_user.full_name} applied for {job.title}.",
        category="application",
        link_url=url_for("recruiter.applicant_detail", app_id=application.id),
    )
    create_notification(
        user_id=current_user.id,
        title="Application Submitted",
        message=f"Your application for {job.title} at {job.company_name} has been submitted.",
        category="application",
        link_url=url_for("student.application_detail", app_id=application.id),
    )
    db.session.commit()

    flash(f"Application submitted for {job.title}!", "success")
    return redirect(url_for("student.application_detail", app_id=application.id))


@student_bp.route("/applications")
@login_required
@role_required("student")
def applications():
    status_filter = request.args.get("status", "").strip()
    query = Application.query.filter_by(student_id=current_user.id)
    if status_filter and status_filter in Application.ALLOWED_STATUSES:
        query = query.filter_by(status=status_filter)

    apps = query.order_by(Application.applied_at.desc()).all()
    return render_template(
        "student/applications.html",
        applications=apps,
        status_filter=status_filter,
        allowed_statuses=Application.ALLOWED_STATUSES,
        status_labels=Application.STATUS_LABELS,
    )


@student_bp.route("/applications/<int:app_id>")
@login_required
@role_required("student")
def application_detail(app_id: int):
    application = db.session.get(Application, app_id)
    if not application:
        abort(404)
    if application.student_id != current_user.id:
        abort(403)

    profile_obj = _ensure_student_profile()
    match_info = calculate_skill_match(profile_obj.skills_list, application.job.required_skills_list)
    return render_template(
        "student/application_detail.html",
        application=application,
        match_info=match_info,
    )


@student_bp.route("/notifications")
@login_required
@role_required("student")
def notifications():
    items = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    return render_template("student/notifications.html", notifications=items)


@student_bp.route("/notifications/<int:notif_id>/read", methods=["POST"])
@login_required
@role_required("student")
def mark_notification_read(notif_id: int):
    notif = db.session.get(Notification, notif_id)
    if not notif:
        abort(404)
    if notif.user_id != current_user.id:
        abort(403)
    notif.is_read = True
    db.session.commit()
    return redirect(url_for("student.notifications"))


@student_bp.route("/notifications/read-all", methods=["POST"])
@login_required
@role_required("student")
def mark_all_notifications_read():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    flash("All notifications marked as read.", "info")
    return redirect(url_for("student.notifications"))


@student_bp.route("/settings", methods=["GET", "POST"])
@login_required
@role_required("student")
def settings():
    password_form = ChangePasswordForm()
    if password_form.validate_on_submit():
        if not current_user.check_password(password_form.current_password.data):
            flash("Current password is incorrect.", "danger")
            return render_template("student/settings.html", password_form=password_form), 400
        current_user.set_password(password_form.new_password.data)
        db.session.commit()
        flash("Password updated successfully.", "success")
        return redirect(url_for("student.settings"))

    return render_template("student/settings.html", password_form=password_form)


@student_bp.route("/settings/deactivate", methods=["POST"])
@login_required
@role_required("student")
def deactivate_account():
    current_user.is_active = False
    db.session.commit()
    logout_user()
    flash("Your account has been deactivated.", "info")
    return redirect(url_for("public.home"))
