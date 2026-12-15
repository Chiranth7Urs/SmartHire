"""Authorization decorators, secure upload helpers, and notification utilities."""

from __future__ import annotations

import os
import uuid
from functools import wraps
from pathlib import Path
from flask import abort, current_app, flash, redirect, url_for
from flask_login import current_user, logout_user
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models.notification import Notification


def role_required(*roles: str):
    """Ensure the authenticated user is active and holds one of the allowed roles."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                return current_app.login_manager.unauthorized()
            if not current_user.is_active:
                logout_user()
                flash("Your account has been deactivated. Please contact an administrator.", "danger")
                return redirect(url_for("auth.login"))
            if current_user.role not in roles:
                abort(403)
            return view_func(*args, **kwargs)

        return wrapped

    return decorator


def create_notification(
    user_id: int,
    title: str,
    message: str,
    category: str = "system",
    link_url: str = "",
) -> Notification:
    """Create and stage an in-app notification for a user."""
    notif = Notification(
        user_id=user_id,
        title=title[:150],
        message=message,
        category=category,
        link_url=link_url[:255] if link_url else "",
    )
    db.session.add(notif)
    return notif


def _has_allowed_extension(filename: str, allowed: set[str]) -> tuple[bool, str]:
    if not filename or "." not in filename:
        return False, ""
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in allowed, ext


def validate_and_save_resume(file_storage) -> tuple[str, str]:
    """Validate PDF resume upload (extension, header magic bytes, size) and save safely.

    Returns (stored_uuid_filename, sanitized_original_filename).
    Raises ValueError on invalid files.
    """
    if not file_storage or not file_storage.filename:
        raise ValueError("Please select a PDF file to upload.")

    original_name = secure_filename(file_storage.filename) or "resume.pdf"
    allowed_exts = current_app.config.get("ALLOWED_RESUME_EXTENSIONS", {"pdf"})
    ok, ext = _has_allowed_extension(original_name, allowed_exts)
    if not ok:
        raise ValueError("Only PDF (.pdf) resume files are permitted.")

    # Verify PDF magic header and non-empty payload
    stream = file_storage.stream
    stream.seek(0)
    header = stream.read(5)
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(0)

    max_size = current_app.config.get("MAX_CONTENT_LENGTH", 5 * 1024 * 1024)
    if size <= 0:
        raise ValueError("The uploaded file is empty.")
    if size > max_size:
        raise ValueError("Resume file exceeds the maximum allowed size of 5 MB.")
    if header != b"%PDF-":
        raise ValueError("Invalid PDF file signature. Please upload a genuine PDF document.")

    upload_dir = Path(current_app.config["RESUME_UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"resume_{uuid.uuid4().hex}.{ext}"
    file_storage.save(str(upload_dir / stored_name))
    return stored_name, original_name


def remove_stored_resume(filename: str | None) -> None:
    """Safely delete an existing resume file from the private resume folder."""
    if not filename:
        return
    upload_dir = Path(current_app.config["RESUME_UPLOAD_FOLDER"])
    target = (upload_dir / Path(filename).name).resolve()
    if upload_dir.resolve() in target.parents and target.exists():
        target.unlink()


def validate_and_save_logo(file_storage) -> str:
    """Validate and save a company logo image into static/uploads/logos."""
    if not file_storage or not file_storage.filename:
        raise ValueError("Please select an image file to upload.")

    original_name = secure_filename(file_storage.filename)
    allowed_exts = current_app.config.get("ALLOWED_LOGO_EXTENSIONS", {"png", "jpg", "jpeg", "webp"})
    ok, ext = _has_allowed_extension(original_name, allowed_exts)
    if not ok:
        raise ValueError("Only PNG, JPG, JPEG, or WEBP logo images are allowed.")

    stream = file_storage.stream
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(0)
    if size <= 0:
        raise ValueError("The uploaded image is empty.")
    if size > 2 * 1024 * 1024:
        raise ValueError("Company logo must be smaller than 2 MB.")

    upload_dir = Path(current_app.config["LOGO_UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"logo_{uuid.uuid4().hex}.{ext}"
    file_storage.save(str(upload_dir / stored_name))
    return stored_name


def remove_stored_logo(filename: str | None) -> None:
    """Safely delete an old logo file from static/uploads/logos."""
    if not filename:
        return
    upload_dir = Path(current_app.config["LOGO_UPLOAD_FOLDER"])
    target = (upload_dir / Path(filename).name).resolve()
    if upload_dir.resolve() in target.parents and target.exists():
        target.unlink()
