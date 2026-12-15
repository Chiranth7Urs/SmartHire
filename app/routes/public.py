"""Public routes accessible without authentication."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.extensions import db
from app.forms import ApplicationForm, ContactForm
from app.models import ContactMessage, Job, User, Application
from app.services.job_queries import filter_jobs_query
from app.services.matching import calculate_skill_match

public_bp = Blueprint("public", __name__)


@public_bp.route("/")
def home():
    featured_jobs = (
        Job.query.join(User, Job.recruiter_id == User.id)
        .filter(Job.status == "open", User.is_active.is_(True))
        .order_by(Job.created_at.desc())
        .limit(6)
        .all()
    )
    stats = {
        "open_jobs": Job.query.filter_by(status="open").count(),
        "companies": User.query.filter_by(role="recruiter", is_active=True).count(),
        "students": User.query.filter_by(role="student", is_active=True).count(),
        "applications": Application.query.count(),
    }
    return render_template("public/home.html", featured_jobs=featured_jobs, stats=stats)


@public_bp.route("/about")
def about():
    return render_template("public/about.html")


@public_bp.route("/jobs")
def browse_jobs():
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

    match_map = {}
    applied_job_ids = set()
    if current_user.is_authenticated and current_user.role == "student":
        student_skills = current_user.student_profile.skills_list if current_user.student_profile else []
        for job in jobs:
            match_map[job.id] = calculate_skill_match(student_skills, job.required_skills_list)
        applied_job_ids = {
            app.job_id for app in Application.query.filter_by(student_id=current_user.id).all()
        }

    return render_template(
        "public/jobs.html",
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


@public_bp.route("/jobs/<int:job_id>")
def job_detail(job_id: int):
    job = db.session.get(Job, job_id)
    if not job:
        return render_template("errors/404.html"), 404

    match_info = None
    existing_application = None
    apply_form = ApplicationForm()

    if current_user.is_authenticated and current_user.role == "student":
        student_skills = current_user.student_profile.skills_list if current_user.student_profile else []
        match_info = calculate_skill_match(student_skills, job.required_skills_list)
        existing_application = Application.query.filter_by(
            job_id=job.id, student_id=current_user.id
        ).first()

    return render_template(
        "public/job_detail.html",
        job=job,
        match_info=match_info,
        existing_application=existing_application,
        apply_form=apply_form,
    )


@public_bp.route("/contact", methods=["GET", "POST"])
def contact():
    form = ContactForm()
    if form.validate_on_submit():
        msg = ContactMessage(
            name=form.name.data.strip(),
            email=form.email.data.strip().lower(),
            subject=form.subject.data.strip(),
            message=form.message.data.strip(),
        )
        db.session.add(msg)
        db.session.commit()
        flash("Thank you for contacting SmartHire. Your message has been received.", "success")
        return redirect(url_for("public.contact"))
    return render_template("public/contact.html", form=form)
