"""Recruiter module routes."""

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
from flask_login import current_user, login_required

from app.extensions import db
from app.forms import (
    ApplicationStatusForm,
    ChangePasswordForm,
    JobForm,
    RecruiterProfileForm,
)
from app.models import Application, Job, Notification, RecruiterProfile
from app.services.matching import calculate_skill_match
from app.services.security import (
    create_notification,
    remove_stored_logo,
    role_required,
    validate_and_save_logo,
)

recruiter_bp = Blueprint("recruiter", __name__, url_prefix="/recruiter")


def _ensure_recruiter_profile() -> RecruiterProfile:
    profile = current_user.recruiter_profile
    if not profile:
        profile = RecruiterProfile(user_id=current_user.id, company_name=f"{current_user.full_name} Company")
        db.session.add(profile)
        db.session.commit()
    return profile


def _get_owned_job_or_403(job_id: int) -> Job:
    job = db.session.get(Job, job_id)
    if not job:
        abort(404)
    if job.recruiter_id != current_user.id:
        abort(403)
    return job


def _get_owned_application_or_403(app_id: int) -> Application:
    application = db.session.get(Application, app_id)
    if not application:
        abort(404)
    if not application.job or application.job.recruiter_id != current_user.id:
        abort(403)
    return application


@recruiter_bp.route("/dashboard")
@login_required
@role_required("recruiter")
def dashboard():
    profile = _ensure_recruiter_profile()
    my_jobs = Job.query.filter_by(recruiter_id=current_user.id).order_by(Job.created_at.desc()).all()
    my_job_ids = [j.id for j in my_jobs]

    if my_job_ids:
        applications = (
            Application.query.filter(Application.job_id.in_(my_job_ids))
            .order_by(Application.applied_at.desc())
            .all()
        )
    else:
        applications = []

    active_jobs_count = sum(1 for j in my_jobs if j.status == "open")
    total_applicants = len(applications)
    pending_apps = sum(1 for a in applications if a.status in ("pending", "under_review"))
    shortlisted_apps = sum(1 for a in applications if a.status in ("shortlisted", "hired"))

    status_counts = {
        "Pending": sum(1 for a in applications if a.status == "pending"),
        "Under Review": sum(1 for a in applications if a.status == "under_review"),
        "Shortlisted": sum(1 for a in applications if a.status == "shortlisted"),
        "Hired": sum(1 for a in applications if a.status == "hired"),
        "Rejected": sum(1 for a in applications if a.status == "rejected"),
    }

    job_applicant_labels = [j.title[:28] for j in my_jobs[:6]]
    job_applicant_counts = [j.applicant_count for j in my_jobs[:6]]

    return render_template(
        "recruiter/dashboard.html",
        profile=profile,
        stats={
            "active_jobs": active_jobs_count,
            "total_jobs": len(my_jobs),
            "total_applicants": total_applicants,
            "pending_applications": pending_apps,
            "shortlisted_candidates": shortlisted_apps,
        },
        recent_jobs=my_jobs[:5],
        recent_applications=applications[:6],
        status_counts=status_counts,
        job_applicant_labels=job_applicant_labels,
        job_applicant_counts=job_applicant_counts,
    )


@recruiter_bp.route("/company")
@login_required
@role_required("recruiter")
def company_profile():
    profile = _ensure_recruiter_profile()
    jobs_count = Job.query.filter_by(recruiter_id=current_user.id, status="open").count()
    return render_template("recruiter/company_profile.html", profile=profile, open_jobs_count=jobs_count)


@recruiter_bp.route("/company/edit", methods=["GET", "POST"])
@login_required
@role_required("recruiter")
def edit_company_profile():
    profile = _ensure_recruiter_profile()
    form = RecruiterProfileForm(obj=profile)

    if request.method == "GET":
        form.full_name.data = current_user.full_name

    if form.validate_on_submit():
        current_user.full_name = form.full_name.data.strip()
        profile.company_name = form.company_name.data.strip()
        profile.company_tagline = (form.company_tagline.data or "").strip()
        profile.company_description = (form.company_description.data or "").strip()
        profile.industry = (form.industry.data or "").strip()
        profile.company_size = (form.company_size.data or "").strip()
        profile.company_website = (form.company_website.data or "").strip()
        profile.company_location = form.company_location.data.strip()
        profile.phone = (form.phone.data or "").strip()

        if form.logo.data and form.logo.data.filename:
            try:
                new_logo = validate_and_save_logo(form.logo.data)
            except ValueError as exc:
                flash(str(exc), "danger")
                return render_template("recruiter/edit_company_profile.html", form=form, profile=profile), 400
            if profile.logo_filename:
                remove_stored_logo(profile.logo_filename)
            profile.logo_filename = new_logo

        db.session.commit()
        flash("Company profile updated successfully.", "success")
        return redirect(url_for("recruiter.company_profile"))

    return render_template("recruiter/edit_company_profile.html", form=form, profile=profile)


@recruiter_bp.route("/jobs")
@login_required
@role_required("recruiter")
def manage_jobs():
    status_filter = request.args.get("status", "").strip()
    query = Job.query.filter_by(recruiter_id=current_user.id)
    if status_filter in Job.STATUSES:
        query = query.filter_by(status=status_filter)
    jobs = query.order_by(Job.created_at.desc()).all()
    return render_template("recruiter/manage_jobs.html", jobs=jobs, status_filter=status_filter)


@recruiter_bp.route("/jobs/create", methods=["GET", "POST"])
@login_required
@role_required("recruiter")
def create_job():
    _ensure_recruiter_profile()
    form = JobForm()
    if form.validate_on_submit():
        job = Job(
            recruiter_id=current_user.id,
            title=form.title.data.strip(),
            job_type=form.job_type.data,
            experience_level=form.experience_level.data,
            location=form.location.data.strip(),
            salary_range=(form.salary_range.data or "").strip(),
            deadline=form.deadline.data,
            required_skills=(form.required_skills.data or "").strip(),
            description=form.description.data.strip(),
            requirements=(form.requirements.data or "").strip(),
            status=form.status.data,
        )
        db.session.add(job)
        db.session.commit()
        flash(f"Job posting '{job.title}' created successfully.", "success")
        return redirect(url_for("recruiter.manage_jobs"))
    return render_template("recruiter/job_form.html", form=form, mode="create")


@recruiter_bp.route("/jobs/<int:job_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("recruiter")
def edit_job(job_id: int):
    job = _get_owned_job_or_403(job_id)
    form = JobForm(obj=job)
    if form.validate_on_submit():
        job.title = form.title.data.strip()
        job.job_type = form.job_type.data
        job.experience_level = form.experience_level.data
        job.location = form.location.data.strip()
        job.salary_range = (form.salary_range.data or "").strip()
        job.deadline = form.deadline.data
        job.required_skills = (form.required_skills.data or "").strip()
        job.description = form.description.data.strip()
        job.requirements = (form.requirements.data or "").strip()
        job.status = form.status.data
        db.session.commit()
        flash(f"Job posting '{job.title}' updated.", "success")
        return redirect(url_for("recruiter.manage_jobs"))
    return render_template("recruiter/job_form.html", form=form, mode="edit", job=job)


@recruiter_bp.route("/jobs/<int:job_id>/toggle-status", methods=["POST"])
@login_required
@role_required("recruiter")
def toggle_job_status(job_id: int):
    job = _get_owned_job_or_403(job_id)
    job.status = "closed" if job.status == "open" else "open"
    db.session.commit()
    flash(f"Job '{job.title}' is now {job.status}.", "info")
    return redirect(url_for("recruiter.manage_jobs"))


@recruiter_bp.route("/jobs/<int:job_id>/delete", methods=["POST"])
@login_required
@role_required("recruiter")
def delete_job(job_id: int):
    job = _get_owned_job_or_403(job_id)
    title = job.title
    db.session.delete(job)
    db.session.commit()
    flash(f"Job posting '{title}' has been deleted.", "info")
    return redirect(url_for("recruiter.manage_jobs"))


@recruiter_bp.route("/applicants")
@login_required
@role_required("recruiter")
def applicants():
    job_id = request.args.get("job_id", type=int)
    status_filter = request.args.get("status", "").strip()

    my_jobs = Job.query.filter_by(recruiter_id=current_user.id).order_by(Job.created_at.desc()).all()
    my_job_ids = [j.id for j in my_jobs]

    selected_job = None
    if job_id:
        selected_job = _get_owned_job_or_403(job_id)
        query = Application.query.filter_by(job_id=selected_job.id)
    elif my_job_ids:
        query = Application.query.filter(Application.job_id.in_(my_job_ids))
    else:
        query = Application.query.filter(False)

    if status_filter and status_filter in Application.ALLOWED_STATUSES:
        query = query.filter_by(status=status_filter)

    apps = query.order_by(Application.applied_at.desc()).all()

    return render_template(
        "recruiter/applicants.html",
        applications=apps,
        jobs=my_jobs,
        selected_job=selected_job,
        status_filter=status_filter,
        allowed_statuses=Application.ALLOWED_STATUSES,
        status_labels=Application.STATUS_LABELS,
    )


@recruiter_bp.route("/jobs/<int:job_id>/applicants")
@login_required
@role_required("recruiter")
def job_applicants(job_id: int):
    _get_owned_job_or_403(job_id)
    return redirect(url_for("recruiter.applicants", job_id=job_id))


@recruiter_bp.route("/applications/<int:app_id>", methods=["GET", "POST"])
@login_required
@role_required("recruiter")
def applicant_detail(app_id: int):
    application = _get_owned_application_or_403(app_id)
    student_profile = application.student.student_profile
    match_info = calculate_skill_match(
        student_profile.skills_list if student_profile else [],
        application.job.required_skills_list,
    )

    form = ApplicationStatusForm(obj=application)
    if form.validate_on_submit():
        old_status = application.status
        new_status = form.status.data
        application.status = new_status
        application.recruiter_notes = (form.recruiter_notes.data or "").strip()

        if old_status != new_status:
            label = Application.STATUS_LABELS.get(new_status, new_status.title())
            create_notification(
                user_id=application.student_id,
                title=f"Application Update: {label}",
                message=(
                    f"Your application for {application.job.title} at {application.job.company_name} "
                    f"was updated to '{label}'."
                ),
                category="application",
                link_url=url_for("student.application_detail", app_id=application.id),
            )

        db.session.commit()
        flash("Application status updated successfully.", "success")
        return redirect(url_for("recruiter.applicant_detail", app_id=application.id))

    return render_template(
        "recruiter/applicant_detail.html",
        application=application,
        student_profile=student_profile,
        match_info=match_info,
        form=form,
    )


@recruiter_bp.route("/applications/<int:app_id>/resume")
@login_required
@role_required("recruiter")
def download_applicant_resume(app_id: int):
    application = _get_owned_application_or_403(app_id)
    student_profile = application.student.student_profile
    if not student_profile or not student_profile.resume_filename:
        flash("This applicant has not uploaded a resume.", "warning")
        return redirect(url_for("recruiter.applicant_detail", app_id=application.id))

    upload_dir = Path(current_app.config["RESUME_UPLOAD_FOLDER"])
    filename = Path(student_profile.resume_filename).name
    if not (upload_dir / filename).exists():
        flash("Resume file was not found on the server.", "danger")
        return redirect(url_for("recruiter.applicant_detail", app_id=application.id))

    return send_from_directory(
        str(upload_dir),
        filename,
        as_attachment=True,
        download_name=student_profile.resume_original_name or f"applicant_{application.student_id}_resume.pdf",
    )


@recruiter_bp.route("/analytics")
@login_required
@role_required("recruiter")
def analytics():
    my_jobs = Job.query.filter_by(recruiter_id=current_user.id).order_by(Job.created_at.desc()).all()
    my_job_ids = [j.id for j in my_jobs]
    apps = Application.query.filter(Application.job_id.in_(my_job_ids)).all() if my_job_ids else []

    status_counts = {
        Application.STATUS_LABELS[s]: sum(1 for a in apps if a.status == s)
        for s in Application.ALLOWED_STATUSES
    }
    job_labels = [j.title[:30] for j in my_jobs]
    job_counts = [j.applicant_count for j in my_jobs]

    scored = [a.match_score for a in apps if a.match_score is not None]
    avg_match = round(sum(scored) / len(scored), 1) if scored else 0

    return render_template(
        "recruiter/analytics.html",
        stats={
            "total_jobs": len(my_jobs),
            "open_jobs": sum(1 for j in my_jobs if j.status == "open"),
            "total_applicants": len(apps),
            "shortlisted": sum(1 for a in apps if a.status in ("shortlisted", "hired")),
            "hired": sum(1 for a in apps if a.status == "hired"),
            "avg_match_score": avg_match,
        },
        status_counts=status_counts,
        job_labels=job_labels,
        job_counts=job_counts,
    )


@recruiter_bp.route("/notifications")
@login_required
@role_required("recruiter")
def notifications():
    items = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    return render_template("recruiter/notifications.html", notifications=items)


@recruiter_bp.route("/notifications/<int:notif_id>/read", methods=["POST"])
@login_required
@role_required("recruiter")
def mark_notification_read(notif_id: int):
    notif = db.session.get(Notification, notif_id)
    if not notif:
        abort(404)
    if notif.user_id != current_user.id:
        abort(403)
    notif.is_read = True
    db.session.commit()
    return redirect(url_for("recruiter.notifications"))


@recruiter_bp.route("/notifications/read-all", methods=["POST"])
@login_required
@role_required("recruiter")
def mark_all_notifications_read():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    flash("All notifications marked as read.", "info")
    return redirect(url_for("recruiter.notifications"))


@recruiter_bp.route("/settings", methods=["GET", "POST"])
@login_required
@role_required("recruiter")
def settings():
    password_form = ChangePasswordForm()
    if password_form.validate_on_submit():
        if not current_user.check_password(password_form.current_password.data):
            flash("Current password is incorrect.", "danger")
            return render_template("recruiter/settings.html", password_form=password_form), 400
        current_user.set_password(password_form.new_password.data)
        db.session.commit()
        flash("Password updated successfully.", "success")
        return redirect(url_for("recruiter.settings"))
    return render_template("recruiter/settings.html", password_form=password_form)
