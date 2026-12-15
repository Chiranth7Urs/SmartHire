"""REST API endpoints under /api/v1/."""

from datetime import date, datetime, timezone
from functools import wraps
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import csrf, db
from app.models import Application, Job, RecruiterProfile, StudentProfile, User
from app.services.job_queries import filter_jobs_query
from app.services.matching import calculate_skill_match
from app.services.security import create_notification

api_bp = Blueprint("api", __name__, url_prefix="/api/v1")
csrf.exempt(api_bp)


def api_role_required(*roles: str):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return jsonify({"success": False, "error": "Authentication required."}), 401
            if not current_user.is_active:
                return jsonify({"success": False, "error": "Account is deactivated."}), 403
            if current_user.role not in roles:
                return jsonify({"success": False, "error": "Forbidden: insufficient role permissions."}), 403
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def _get_json_body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


# ---------------------------------------------------------------------------
# Authentication Endpoints
# ---------------------------------------------------------------------------
@api_bp.route("/auth/register", methods=["POST"])
def api_register():
    data = _get_json_body()
    role = (data.get("role") or "student").strip().lower()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    full_name = (data.get("full_name") or "").strip()

    if role not in ("student", "recruiter"):
        return jsonify({"success": False, "error": "Role must be 'student' or 'recruiter'."}), 400
    if not email or "@" not in email:
        return jsonify({"success": False, "error": "A valid email address is required."}), 400
    if len(full_name) < 2:
        return jsonify({"success": False, "error": "Full name must be at least 2 characters."}), 400
    if len(password) < 8:
        return jsonify({"success": False, "error": "Password must be at least 8 characters."}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"success": False, "error": "Email address is already registered."}), 409

    user = User(email=email, full_name=full_name, role=role, is_active=True)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()

    if role == "student":
        profile = StudentProfile(
            user_id=user.id,
            location=(data.get("location") or "").strip(),
            skills=(data.get("skills") or "").strip(),
        )
        db.session.add(profile)
    else:
        company_name = (data.get("company_name") or "").strip()
        if len(company_name) < 2:
            db.session.rollback()
            return jsonify({"success": False, "error": "company_name is required for recruiters."}), 400
        profile = RecruiterProfile(
            user_id=user.id,
            company_name=company_name,
            company_location=(data.get("company_location") or "").strip(),
            company_website=(data.get("company_website") or "").strip(),
        )
        db.session.add(profile)

    db.session.commit()
    login_user(user)
    return jsonify({"success": True, "user": user.to_dict()}), 201


@api_bp.route("/auth/login", methods=["POST"])
def api_login():
    data = _get_json_body()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not email or not password:
        return jsonify({"success": False, "error": "Email and password are required."}), 400

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({"success": False, "error": "Invalid email or password."}), 401
    if not user.is_active:
        return jsonify({"success": False, "error": "Account is deactivated."}), 403

    user.last_login_at = datetime.now(timezone.utc)
    db.session.commit()
    login_user(user)
    return jsonify({"success": True, "user": user.to_dict()}), 200


@api_bp.route("/auth/logout", methods=["POST"])
@login_required
def api_logout():
    logout_user()
    return jsonify({"success": True, "message": "Logged out successfully."}), 200


@api_bp.route("/auth/me", methods=["GET"])
def api_me():
    if not current_user.is_authenticated:
        return jsonify({"success": False, "error": "Not authenticated."}), 401
    return jsonify({"success": True, "user": current_user.to_dict()}), 200


# ---------------------------------------------------------------------------
# Jobs Endpoints
# ---------------------------------------------------------------------------
@api_bp.route("/jobs", methods=["GET"])
def api_list_jobs():
    only_open = request.args.get("status", "open") != "all"
    jobs = filter_jobs_query(
        keyword=request.args.get("q", ""),
        company=request.args.get("company", ""),
        location=request.args.get("location", ""),
        job_type=request.args.get("job_type", ""),
        skill=request.args.get("skill", ""),
        only_open=only_open,
    ).all()

    student_skills = None
    if current_user.is_authenticated and current_user.role == "student" and current_user.student_profile:
        student_skills = current_user.student_profile.skills_list

    items = []
    for job in jobs:
        payload = job.to_dict()
        if student_skills is not None:
            payload["skill_match"] = calculate_skill_match(student_skills, job.required_skills_list)
        items.append(payload)

    return jsonify({"success": True, "count": len(items), "jobs": items}), 200


@api_bp.route("/jobs/<int:job_id>", methods=["GET"])
def api_get_job(job_id: int):
    job = db.session.get(Job, job_id)
    if not job:
        return jsonify({"success": False, "error": "Job not found."}), 404

    payload = job.to_dict()
    if current_user.is_authenticated and current_user.role == "student" and current_user.student_profile:
        payload["skill_match"] = calculate_skill_match(
            current_user.student_profile.skills_list, job.required_skills_list
        )
    return jsonify({"success": True, "job": payload}), 200


@api_bp.route("/jobs", methods=["POST"])
@api_role_required("recruiter")
def api_create_job():
    data = _get_json_body()
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    location = (data.get("location") or "").strip()
    job_type = (data.get("job_type") or "Full-Time").strip()
    experience_level = (data.get("experience_level") or "Fresher / Entry Level").strip()

    if len(title) < 3:
        return jsonify({"success": False, "error": "Title must be at least 3 characters."}), 400
    if len(description) < 20:
        return jsonify({"success": False, "error": "Description must be at least 20 characters."}), 400
    if not location:
        return jsonify({"success": False, "error": "Location is required."}), 400
    if job_type not in Job.JOB_TYPES:
        return jsonify({"success": False, "error": f"job_type must be one of {Job.JOB_TYPES}."}), 400
    if experience_level not in Job.EXPERIENCE_LEVELS:
        return jsonify(
            {"success": False, "error": f"experience_level must be one of {Job.EXPERIENCE_LEVELS}."}
        ), 400

    deadline_val = None
    if data.get("deadline"):
        try:
            deadline_val = date.fromisoformat(data["deadline"])
        except ValueError:
            return jsonify({"success": False, "error": "deadline must be YYYY-MM-DD."}), 400

    skills_raw = data.get("required_skills", "")
    if isinstance(skills_raw, list):
        skills_raw = ", ".join(str(s).strip() for s in skills_raw if str(s).strip())

    job = Job(
        recruiter_id=current_user.id,
        title=title,
        description=description,
        requirements=(data.get("requirements") or "").strip(),
        required_skills=str(skills_raw).strip(),
        location=location,
        salary_range=(data.get("salary_range") or "").strip(),
        job_type=job_type,
        experience_level=experience_level,
        deadline=deadline_val,
        status=data.get("status", "open") if data.get("status") in Job.STATUSES else "open",
    )
    db.session.add(job)
    db.session.commit()
    return jsonify({"success": True, "job": job.to_dict()}), 201


@api_bp.route("/jobs/<int:job_id>", methods=["PUT", "PATCH"])
@api_role_required("recruiter")
def api_update_job(job_id: int):
    job = db.session.get(Job, job_id)
    if not job:
        return jsonify({"success": False, "error": "Job not found."}), 404
    if job.recruiter_id != current_user.id:
        return jsonify({"success": False, "error": "Forbidden: you do not own this job."}), 403

    data = _get_json_body()
    if "title" in data:
        title = str(data["title"]).strip()
        if len(title) < 3:
            return jsonify({"success": False, "error": "Title must be at least 3 characters."}), 400
        job.title = title
    if "description" in data:
        desc = str(data["description"]).strip()
        if len(desc) < 20:
            return jsonify({"success": False, "error": "Description must be at least 20 characters."}), 400
        job.description = desc
    if "requirements" in data:
        job.requirements = str(data["requirements"]).strip()
    if "location" in data:
        loc = str(data["location"]).strip()
        if not loc:
            return jsonify({"success": False, "error": "Location cannot be empty."}), 400
        job.location = loc
    if "salary_range" in data:
        job.salary_range = str(data["salary_range"]).strip()
    if "job_type" in data:
        if data["job_type"] not in Job.JOB_TYPES:
            return jsonify({"success": False, "error": "Invalid job_type."}), 400
        job.job_type = data["job_type"]
    if "experience_level" in data:
        if data["experience_level"] not in Job.EXPERIENCE_LEVELS:
            return jsonify({"success": False, "error": "Invalid experience_level."}), 400
        job.experience_level = data["experience_level"]
    if "status" in data:
        if data["status"] not in Job.STATUSES:
            return jsonify({"success": False, "error": "Status must be 'open' or 'closed'."}), 400
        job.status = data["status"]
    if "required_skills" in data:
        skills_val = data["required_skills"]
        if isinstance(skills_val, list):
            skills_val = ", ".join(str(s).strip() for s in skills_val if str(s).strip())
        job.required_skills = str(skills_val).strip()
    if "deadline" in data:
        if data["deadline"] is None or data["deadline"] == "":
            job.deadline = None
        else:
            try:
                job.deadline = date.fromisoformat(data["deadline"])
            except ValueError:
                return jsonify({"success": False, "error": "deadline must be YYYY-MM-DD."}), 400

    db.session.commit()
    return jsonify({"success": True, "job": job.to_dict()}), 200


@api_bp.route("/jobs/<int:job_id>", methods=["DELETE"])
@api_role_required("recruiter", "admin")
def api_delete_job(job_id: int):
    job = db.session.get(Job, job_id)
    if not job:
        return jsonify({"success": False, "error": "Job not found."}), 404
    if current_user.role == "recruiter" and job.recruiter_id != current_user.id:
        return jsonify({"success": False, "error": "Forbidden: you do not own this job."}), 403

    db.session.delete(job)
    db.session.commit()
    return jsonify({"success": True, "message": "Job deleted."}), 200


# ---------------------------------------------------------------------------
# Applications Endpoints
# ---------------------------------------------------------------------------
@api_bp.route("/jobs/<int:job_id>/apply", methods=["POST"])
@api_role_required("student")
def api_apply_job(job_id: int):
    job = db.session.get(Job, job_id)
    if not job:
        return jsonify({"success": False, "error": "Job not found."}), 404
    if not job.is_accepting_applications:
        return jsonify({"success": False, "error": "This job is not accepting applications."}), 400

    existing = Application.query.filter_by(job_id=job.id, student_id=current_user.id).first()
    if existing:
        return jsonify({"success": False, "error": "You have already applied for this job."}), 409

    data = _get_json_body()
    student_skills = current_user.student_profile.skills_list if current_user.student_profile else []
    match = calculate_skill_match(student_skills, job.required_skills_list)

    application = Application(
        job_id=job.id,
        student_id=current_user.id,
        cover_letter=str(data.get("cover_letter") or "").strip(),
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
        link_url=f"/recruiter/applications/{application.id}",
    )
    db.session.commit()
    return jsonify({"success": True, "application": application.to_dict()}), 201


@api_bp.route("/applications/my", methods=["GET"])
@api_role_required("student")
def api_my_applications():
    apps = (
        Application.query.filter_by(student_id=current_user.id)
        .order_by(Application.applied_at.desc())
        .all()
    )
    return jsonify({"success": True, "applications": [a.to_dict() for a in apps]}), 200


@api_bp.route("/applications/recruiter", methods=["GET"])
@api_role_required("recruiter")
def api_recruiter_applications():
    job_ids = [j.id for j in Job.query.filter_by(recruiter_id=current_user.id).all()]
    if not job_ids:
        return jsonify({"success": True, "applications": []}), 200
    apps = (
        Application.query.filter(Application.job_id.in_(job_ids))
        .order_by(Application.applied_at.desc())
        .all()
    )
    return jsonify({"success": True, "applications": [a.to_dict() for a in apps]}), 200


@api_bp.route("/applications/<int:app_id>", methods=["GET"])
@api_role_required("student", "recruiter", "admin")
def api_application_detail(app_id: int):
    application = db.session.get(Application, app_id)
    if not application:
        return jsonify({"success": False, "error": "Application not found."}), 404

    if current_user.role == "student" and application.student_id != current_user.id:
        return jsonify({"success": False, "error": "Forbidden."}), 403
    if current_user.role == "recruiter" and application.job.recruiter_id != current_user.id:
        return jsonify({"success": False, "error": "Forbidden."}), 403

    return jsonify({"success": True, "application": application.to_dict()}), 200


@api_bp.route("/applications/<int:app_id>/status", methods=["PATCH"])
@api_role_required("recruiter")
def api_update_application_status(app_id: int):
    application = db.session.get(Application, app_id)
    if not application:
        return jsonify({"success": False, "error": "Application not found."}), 404
    if application.job.recruiter_id != current_user.id:
        return jsonify({"success": False, "error": "Forbidden: you do not own this job."}), 403

    data = _get_json_body()
    new_status = (data.get("status") or "").strip()
    if new_status not in Application.ALLOWED_STATUSES:
        return jsonify(
            {"success": False, "error": f"status must be one of {Application.ALLOWED_STATUSES}."}
        ), 400

    old_status = application.status
    application.status = new_status
    if "recruiter_notes" in data:
        application.recruiter_notes = str(data["recruiter_notes"]).strip()

    if old_status != new_status:
        label = Application.STATUS_LABELS.get(new_status, new_status)
        create_notification(
            user_id=application.student_id,
            title=f"Application Update: {label}",
            message=f"Your application for {application.job.title} is now '{label}'.",
            category="application",
            link_url=f"/student/applications/{application.id}",
        )

    db.session.commit()
    return jsonify({"success": True, "application": application.to_dict()}), 200


# ---------------------------------------------------------------------------
# Profile Endpoints
# ---------------------------------------------------------------------------
@api_bp.route("/profile", methods=["GET"])
@api_role_required("student", "recruiter", "admin")
def api_get_profile():
    if current_user.role == "student" and current_user.student_profile:
        return jsonify({"success": True, "profile": current_user.student_profile.to_dict()}), 200
    if current_user.role == "recruiter" and current_user.recruiter_profile:
        return jsonify({"success": True, "profile": current_user.recruiter_profile.to_dict()}), 200
    return jsonify({"success": True, "profile": current_user.to_dict()}), 200


@api_bp.route("/profile", methods=["PUT", "PATCH"])
@api_role_required("student", "recruiter")
def api_update_profile():
    data = _get_json_body()
    if "full_name" in data:
        name = str(data["full_name"]).strip()
        if len(name) < 2:
            return jsonify({"success": False, "error": "full_name must be at least 2 characters."}), 400
        current_user.full_name = name

    if current_user.role == "student":
        profile = current_user.student_profile
        if not profile:
            profile = StudentProfile(user_id=current_user.id)
            db.session.add(profile)
        for field in ("headline", "phone", "location", "bio", "linkedin_url", "github_url", "portfolio_url"):
            if field in data:
                setattr(profile, field, str(data[field]).strip())
        if "skills" in data:
            skills_val = data["skills"]
            if isinstance(skills_val, list):
                skills_val = ", ".join(str(s).strip() for s in skills_val if str(s).strip())
            profile.skills = str(skills_val).strip()
        for list_field in ("education", "experience", "projects", "certifications"):
            if list_field in data and isinstance(data[list_field], list):
                setattr(profile, list_field, data[list_field])
        db.session.commit()
        return jsonify({"success": True, "profile": profile.to_dict()}), 200

    profile = current_user.recruiter_profile
    if not profile:
        profile = RecruiterProfile(user_id=current_user.id, company_name="My Company")
        db.session.add(profile)
    for field in (
        "company_name",
        "company_tagline",
        "company_description",
        "industry",
        "company_size",
        "company_website",
        "company_location",
        "phone",
    ):
        if field in data:
            val = str(data[field]).strip()
            if field == "company_name" and len(val) < 2:
                return jsonify({"success": False, "error": "company_name must be at least 2 characters."}), 400
            setattr(profile, field, val)
    db.session.commit()
    return jsonify({"success": True, "profile": profile.to_dict()}), 200


# ---------------------------------------------------------------------------
# Administration Endpoints
# ---------------------------------------------------------------------------
@api_bp.route("/admin/stats", methods=["GET"])
@api_role_required("admin")
def api_admin_stats():
    return jsonify(
        {
            "success": True,
            "stats": {
                "total_users": User.query.count(),
                "total_students": User.query.filter_by(role="student").count(),
                "total_recruiters": User.query.filter_by(role="recruiter").count(),
                "total_jobs": Job.query.count(),
                "open_jobs": Job.query.filter_by(status="open").count(),
                "total_applications": Application.query.count(),
            },
        }
    ), 200


@api_bp.route("/admin/users", methods=["GET"])
@api_role_required("admin")
def api_admin_users():
    role = request.args.get("role", "").strip()
    query = User.query
    if role in User.VALID_ROLES:
        query = query.filter_by(role=role)
    users = query.order_by(User.created_at.desc()).all()
    return jsonify({"success": True, "users": [u.to_dict() for u in users]}), 200


@api_bp.route("/admin/users/<int:user_id>/status", methods=["PATCH"])
@api_role_required("admin")
def api_admin_toggle_user(user_id: int):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"success": False, "error": "User not found."}), 404
    if user.role == "admin":
        return jsonify({"success": False, "error": "Cannot modify admin status."}), 403

    data = _get_json_body()
    if "is_active" not in data or not isinstance(data["is_active"], bool):
        return jsonify({"success": False, "error": "Boolean field 'is_active' is required."}), 400

    user.is_active = data["is_active"]
    db.session.commit()
    return jsonify({"success": True, "user": user.to_dict()}), 200


@api_bp.route("/admin/jobs", methods=["GET"])
@api_role_required("admin")
def api_admin_jobs():
    jobs = Job.query.order_by(Job.created_at.desc()).all()
    return jsonify({"success": True, "jobs": [j.to_dict() for j in jobs]}), 200


@api_bp.route("/admin/jobs/<int:job_id>/status", methods=["PATCH"])
@api_role_required("admin")
def api_admin_job_status(job_id: int):
    job = db.session.get(Job, job_id)
    if not job:
        return jsonify({"success": False, "error": "Job not found."}), 404
    data = _get_json_body()
    status = (data.get("status") or "").strip()
    if status not in Job.STATUSES:
        return jsonify({"success": False, "error": "Status must be 'open' or 'closed'."}), 400
    job.status = status
    db.session.commit()
    return jsonify({"success": True, "job": job.to_dict()}), 200


@api_bp.route("/admin/applications", methods=["GET"])
@api_role_required("admin")
def api_admin_applications():
    apps = Application.query.order_by(Application.applied_at.desc()).all()
    return jsonify({"success": True, "applications": [a.to_dict() for a in apps]}), 200
