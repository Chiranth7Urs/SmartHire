"""Authentication routes: login, student/recruiter registration, logout."""

from datetime import datetime, timezone
from urllib.parse import urlparse
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db
from app.forms import LoginForm, RecruiterRegisterForm, StudentRegisterForm
from app.models import RecruiterProfile, StudentProfile, User
from app.services.security import create_notification

auth_bp = Blueprint("auth", __name__)


def redirect_to_role_dashboard(user: User):
    if user.role == "admin":
        return redirect(url_for("admin.dashboard"))
    if user.role == "recruiter":
        return redirect(url_for("recruiter.dashboard"))
    return redirect(url_for("student.dashboard"))


def _is_safe_next_url(target: str | None) -> bool:
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.netloc and not parsed.scheme and target.startswith("/")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect_to_role_dashboard(current_user)

    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()

        if not user or not user.check_password(form.password.data):
            flash("Invalid email address or password.", "danger")
            return render_template("auth/login.html", form=form), 401

        if not user.is_active:
            flash("This account has been deactivated. Please contact an administrator.", "danger")
            return render_template("auth/login.html", form=form), 403

        user.last_login_at = datetime.now(timezone.utc)
        db.session.commit()
        login_user(user, remember=form.remember_me.data)
        flash(f"Welcome back, {user.full_name}!", "success")

        next_page = request.args.get("next")
        if _is_safe_next_url(next_page):
            return redirect(next_page)
        return redirect_to_role_dashboard(user)

    return render_template("auth/login.html", form=form)


@auth_bp.route("/register/student", methods=["GET", "POST"])
def register_student():
    if current_user.is_authenticated:
        return redirect_to_role_dashboard(current_user)

    form = StudentRegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if User.query.filter_by(email=email).first():
            flash("An account with this email address already exists.", "warning")
            return render_template("auth/register_student.html", form=form), 409

        user = User(
            email=email,
            full_name=form.full_name.data.strip(),
            role="student",
            is_active=True,
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.flush()

        profile = StudentProfile(
            user_id=user.id,
            location=(form.location.data or "").strip(),
            skills=(form.skills.data or "").strip(),
        )
        db.session.add(profile)
        create_notification(
            user_id=user.id,
            title="Welcome to SmartHire!",
            message="Complete your profile and upload a PDF resume to unlock tailored skill-based job recommendations.",
            category="system",
            link_url="/student/profile/edit",
        )
        db.session.commit()

        login_user(user)
        flash("Student account created successfully! Complete your profile to boost job matches.", "success")
        return redirect(url_for("student.dashboard"))

    return render_template("auth/register_student.html", form=form)


@auth_bp.route("/register/recruiter", methods=["GET", "POST"])
def register_recruiter():
    if current_user.is_authenticated:
        return redirect_to_role_dashboard(current_user)

    form = RecruiterRegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if User.query.filter_by(email=email).first():
            flash("An account with this email address already exists.", "warning")
            return render_template("auth/register_recruiter.html", form=form), 409

        user = User(
            email=email,
            full_name=form.full_name.data.strip(),
            role="recruiter",
            is_active=True,
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.flush()

        profile = RecruiterProfile(
            user_id=user.id,
            company_name=form.company_name.data.strip(),
            company_location=form.company_location.data.strip(),
            company_website=(form.company_website.data or "").strip(),
        )
        db.session.add(profile)
        create_notification(
            user_id=user.id,
            title="Welcome to SmartHire Recruiter Portal",
            message="Your recruiter workspace is ready. Complete your company profile and publish your first job opening.",
            category="system",
            link_url="/recruiter/jobs/create",
        )
        db.session.commit()

        login_user(user)
        flash("Recruiter account created successfully!", "success")
        return redirect(url_for("recruiter.dashboard"))

    return render_template("auth/register_recruiter.html", form=form)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("public.home"))
